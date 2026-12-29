"""Local semantic search. Score only approved, visible material.
No query text is sent over the network or saved."""
from pathlib import Path
from functools import lru_cache
from threading import Lock
from hashlib import sha256
import logging
from secrets import token_bytes
from time import monotonic
from hashlib import blake2b
from chat_reference import public_chat
ROOT=Path(__file__).resolve().parent/'models'
EXPECTED={'model.onnx':'98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f','tokenizer.json':'2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8'}
lock=Lock()
@lru_cache(maxsize=1)
def model():
    if not all((ROOT/p).is_file() for p in EXPECTED):return None
    try:
        from tokenizers import Tokenizer
        import onnxruntime as ort
        for p,digest in EXPECTED.items():
            with open(ROOT/p,'rb') as f:
                h=sha256()
                for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
                if h.hexdigest()!=digest:raise ValueError('Model checksum mismatch')
        tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
        tok.enable_truncation(max_length=128)
        tok.enable_padding(pad_id=1,pad_token='<pad>')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=3
        opts.inter_op_num_threads=1
        engine=ort.InferenceSession(str(ROOT/'model.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
        return tok,engine
    except Exception as e:
        logging.warning('Không mở được mô hình cục bộ: %s',type(e).__name__)
        return None
def encode(sentences):
    import numpy as np
    tok,engine=model()
    items=tok.encode_batch(sentences)
    tensors={key:np.array([getattr(v,field) for v in items],dtype=np.int64) for key,field in [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')]}
    data=engine.run(None,{i.name:tensors[i.name] for i in engine.get_inputs()})[0]
    mask=tensors['attention_mask'][:,:,None]
    out=(data*mask).sum(axis=1)/np.maximum(mask.sum(axis=1),1)
    return out/np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-8)
@lru_cache(maxsize=4)
def index(chunks):
    import numpy as np
    return np.vstack([encode(list(chunks[i:i+8])) for i in range(0,len(chunks),8)])
def _chunks(records):
    chunks, ids = [], []
    for r in records[:300]:
        body = r['body']
        for start in range(0, min(len(body), 1800), 300):
            chunks.append(r['title'] + ' · ' + body[start:start + 360])
            ids.append(r['id'])
    return tuple(chunks), ids


def prepare(records):
    # Chuẩn bị chỉ mục dữ liệu đã công bố, không giả lập câu hỏi của người dùng.
    with lock:
        if model() and records:
            chunks, _ = _chunks(records)
            if chunks:
                index(chunks)


_salt = token_bytes(16)
_recent = {}
_last_index = None


def rank(query, records):
    global _last_index
    if not records or len(query.strip()) < 5:
        return {}
    with lock:
        if not model():
            return {}
        chunks, ids = _chunks(records)
        if not chunks:
            return {}
        matrix = index(chunks)
        share = public_chat() and all(r.get('level') == 'public' for r in records)
        if share:
            # Chỉ giữ điểm số của cùng một chỉ mục công khai trong đợt hỏi.
            # Không lưu câu gốc hay vector của người dùng.
            if matrix is not _last_index:
                _recent.clear()
                _last_index = matrix
            tag = (tuple(ids), blake2b(query.encode(), key=_salt, digest_size=20).digest())
            hit = _recent.get(tag)
            if hit and hit[0] > monotonic():
                return hit[1].copy()
        scores = {}
        for key, value in zip(ids, matrix @ encode([query])[0]):
            scores[key] = max(scores.get(key, 0), float(value))
        if share:
            if len(_recent) >= 128:
                _recent.pop(next(iter(_recent)))
            _recent[tag] = (monotonic() + 3, scores.copy())
        return scores
