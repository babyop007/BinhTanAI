"""Kho dữ liệu của Bình Tân AI trên MongoDB (một DB duy nhất: binhtan_ai).

Toàn bộ bảng cũ của app Codex (users, memberships, records, history, events, audit,
preferences) được lưu thành collection MongoDB có lược đồ cố định. Lần đầu chạy, dữ liệu
trong SQLite local.sqlite3 (nếu có) được chuyển nguyên trạng sang MongoDB.
"""
from access import protect, reveal, unpack
import os, secrets, hashlib, time, json, sqlite3, re, unicodedata
from datetime import datetime, date, timedelta
from pathlib import Path
from catalog import GUIDES, DEPTS, place
import claude_store as store
from chat_reference import invalidate, reference

DATA = Path(os.environ.get('BINHTAN_DATA', Path(os.getenv('LOCALAPPDATA', Path.home())) / 'BinhTanAI'))
DATA.mkdir(exist_ok=True, parents=True)
DB = DATA / 'local.sqlite3'  # chỉ dùng để chuyển dữ liệu cũ sang MongoDB một lần
SQLITE_LEGACY = DB


def stamp():
    return datetime.now().isoformat(timespec='seconds')


def fold(s):
    return ' '.join(re.findall('[a-z0-9]+', unicodedata.normalize('NFD', s.lower().replace('đ', 'd')).encode('ascii', 'ignore').decode()))


def db():
    return store.db()


def rows(sql, *args):
    raise RuntimeError('Đã chuyển sang MongoDB: dùng các hàm knowledge.* thay cho SQL.')


def digest(pw, salt):
    return hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 400000).hex()


def _clean(doc, keys):
    return {k: doc[k] for k in keys if k in doc}


# ------------------------------------------------------------------ khởi tạo + di trú

def _migrate_sqlite(d):
    """Chuyển dữ liệu từ local.sqlite3 sang MongoDB nếu collection users còn rỗng."""
    if d['users'].count_documents({}) > 0 or not SQLITE_LEGACY.exists():
        return {'migrated': False, 'from': SQLITE_LEGACY.name}
    if d['meta'].find_one({'name': 'codex-migrated'}) is not None:
        return {'migrated': False, 'from': SQLITE_LEGACY.name}
    counts = {}
    try:
        old = sqlite3.connect(SQLITE_LEGACY)
        old.row_factory = sqlite3.Row
    except sqlite3.Error:
        return {'migrated': False, 'from': SQLITE_LEGACY.name}
    try:
        tables = {r[0] for r in old.execute("select name from sqlite_master where type='table'")}
        def insert_many(name, docs):
            docs = [x for x in docs if x]
            if docs:
                d[name].insert_many(docs)
            counts[name] = len(docs)
        if 'users' in tables:
            insert_many('users', [dict(name=r['name'], role=r['role'], salt=r['salt'], pw=r['pw']) for r in old.execute('select * from users')])
        if 'memberships' in tables:
            insert_many('memberships', [dict(name=r['name'], dept=r['dept'], active=int(r['active'] or 0)) for r in old.execute('select * from memberships')])
        else:
            insert_many('memberships', [dict(name=r['name'], dept='', active=1) for r in old.execute('select * from users')])
        if 'records' in tables:
            docs = []
            for r in old.execute('select * from records order by id'):
                body = r['body'] if isinstance(r['body'], bytes) else str(r['body'] or '')
                docs.append(dict(id=int(r['id']), title=str(r['title'] or ''), body=body, src=str(r['src'] or ''), level=str(r['level'] or 'staff'),
                                 state=str(r['state'] or 'draft'), kind=str(r['kind'] or 'Quy trình'), expires=str(r['expires'] or ''),
                                 version=int(r['version'] or 1), updated=str(r['updated'] or stamp()), owner=str(r['owner'] or 'system')))
            insert_many('records', docs)
        if 'history' in tables:
            docs = []
            for r in old.execute('select rowid,* from history'):
                rec = r['record'] if isinstance(r['record'], bytes) else str(r['record'] or '')
                docs.append(dict(rid=int(r['id']), version=int(r['version']), record=rec, leg=int(r['rowid'])))
            for x in docs:
                x.pop('leg', None)
            insert_many('history', docs)
        if 'events' in tables:
            insert_many('codex_events', [dict(ts=str(r['ts'] or ''), kind=str(r['kind'] or ''), dept=str(r['dept'] or ''), score=(int(r['score']) if r['score'] is not None else None)) for r in old.execute('select * from events')])
        if 'audit' in tables:
            insert_many('audit', [dict(ts=str(r['ts'] or ''), actor=str(r['actor'] or ''), action=str(r['action'] or ''), item=str(r['item'] or '')) for r in old.execute('select * from audit')])
        if 'preferences' in tables:
            insert_many('preferences', [dict(name=str(r['name']), value=str(r['value'] or '')) for r in old.execute('select * from preferences')])
    finally:
        old.close()
    d['meta'].update_one({'name': 'codex-migrated'}, {'$set': {'value': stamp()}}, upsert=True)
    return {'migrated': True, 'from': SQLITE_LEGACY.name, 'counts': counts}


def init():
    store.init()  # tạo collection + lược đồ + dữ liệu mẫu KB/quy trình/tuyến
    d = db()
    migrated = _migrate_sqlite(d)
    if d['users'].count_documents({}) == 0:
        keys = []
        for role in ('admin', 'staff'):
            env_pw = os.environ.get(f'BVBT_{role.upper()}_PASSWORD', '').strip()
            if len(env_pw) >= 12:
                pw = env_pw
            else:
                pw = secrets.token_urlsafe(15)
                keys.append(role + ' = ' + pw)
            salt = secrets.token_hex(16)
            d['users'].insert_one(dict(name=role, role=role, salt=salt, pw=digest(pw, salt)))
            d['memberships'].insert_one(dict(name=role, dept='', active=1))
        if keys:
            (DATA / 'first-login.txt').write_text('\n'.join(keys), encoding='utf8')
    if not any(r['state'] == 'published' for r in d['records'].find({}, {'state': 1})) and not pref_get('public-seeded'):
        for title, body, src in GUIDES:
            upsert(dict(title=title, body=body, src=src, level='staff', state='published', kind='Tham khảo công khai'), 'system')
        pref_set('public-seeded', '1')
    return migrated


# ------------------------------------------------------------------ tài khoản

def user_get(name):
    return d_find_user(name)


def d_find_user(name):
    r = db()['users'].find_one({'name': str(name)}, {'_id': 0})
    return r


def user_login(name):
    """Trả về {name, role, salt, pw, dept} của tài khoản đang bật, hoặc None."""
    d = db()
    u = d['users'].find_one({'name': str(name)}, {'_id': 0})
    if not u:
        return None
    m = d['memberships'].find_one({'name': u['name'], 'active': 1}, {'_id': 0})
    if not m:
        return None
    return {**u, 'dept': m['dept']}


def user_set(name, salt, pw, role='staff'):
    db()['users'].replace_one({'name': name}, dict(name=name, role=role, salt=salt, pw=pw), upsert=True)


def membership_get(name):
    return db()['memberships'].find_one({'name': str(name)}, {'_id': 0})


def membership_set(name, dept, active=1):
    db()['memberships'].replace_one({'name': name}, dict(name=name, dept=dept, active=int(active)), upsert=True)


def membership_active(name, dept):
    return db()['memberships'].find_one({'name': str(name), 'dept': str(dept), 'active': 1}) is not None


def members_list():
    d = db()
    mem = {m['name']: m for m in d['memberships'].find({}, {'_id': 0})}
    out = []
    for u in d['users'].find({}, {'_id': 0}).sort('name', 1):
        m = mem.get(u['name'], {})
        out.append(dict(name=u['name'], role=u['role'], dept=m.get('dept', ''), active=int(m.get('active', 0))))
    return out


# ------------------------------------------------------------------ nhật ký + sự kiện

def event(who, action, item=''):
    db()['audit'].insert_one(dict(ts=stamp(), actor=str(who), action=str(action), item=str(item)))


def audit_list(limit=40):
    return list(db()['audit'].find({}, {'_id': 0}).sort('ts', -1).limit(int(limit)))


def track(kind, dept='', score=None, ts=None):
    db()['codex_events'].insert_one(dict(ts=ts or stamp(), kind=str(kind), dept=str(dept or ''), score=(int(score) if score is not None else None)))


# ------------------------------------------------------------------ tuỳ chọn

def pref_get(name, default=None):
    d = db()
    def read():
        return d['preferences'].find_one({'name': str(name)})
    r = reference(d, 'bulletin', read) if name == 'bulletin' else read()
    return r['value'] if r else default


def pref_set(name, value):
    db()['preferences'].replace_one({'name': str(name)}, dict(name=str(name), value=str(value)), upsert=True)
    if name == 'bulletin':
        invalidate('bulletin')


def pref_del(name):
    db()['preferences'].delete_one({'name': str(name)})
    if name == 'bulletin':
        invalidate('bulletin')


# ------------------------------------------------------------------ tài liệu

def available(role):
    group = 'team:' + getattr(role, 'dept', '')
    today = date.today().isoformat()
    d = db()
    cond = {'state': 'published', '$or': [{'expires': ''}, {'expires': {'$gte': today}}]}
    if role == 'admin':
        q = cond
    elif role == 'staff':
        q = {'$and': [cond, {'$or': [{'level': 'public'}, {'level': 'staff'}, {'level': group}]}]}
    else:
        q = {'$and': [cond, {'$or': [{'level': 'public'}, {'level': group}]}]}
    def published():
        return [unpack(r) for r in d['records'].find(q, {'_id': 0}).sort([('updated', -1), ('id', -1)])]
    if role == 'guest' and group == 'team:':
        # Tạo bản riêng cho mỗi phản hồi trước khi thêm thông tin hiển thị.
        return [dict(row) for row in reference(d, 'public', published, today)]
    return published()


def locations():
    result = {k: place(k) for k in DEPTS}
    for doc in reversed(available('guest')):
        if doc['kind'].startswith('place:') and doc['kind'][6:] in result:
            dd = doc['kind'][6:]
            result[dd].update(where=doc['title'], description=doc['body'], source=doc['src'], updated=doc['updated'])
    return list(result.values())


def all_records():
    return [dict(r, id=int(r['id'])) for r in db()['records'].find({}, {'_id': 0}).sort([('updated', -1), ('id', -1)])]


def _next_id(d):
    last = d['records'].find_one({}, {'id': 1}, sort=[('id', -1)])
    return int(last['id']) + 1 if last else 1


def put(doc, user):
    d = db()
    return upsert(doc, user, d=d)


def upsert(doc, user, d=None):
    if d is None: d = db()
    i = doc.get('id')
    old = None
    if i:
        old = d['records'].find_one({'id': int(i)}, {'_id': 0})
    if i and (not old or doc.get('version') != old['version']):
        raise ValueError("Phiên bản đã thay đổi. Tải lại danh sách.")
    title, body, src = [str(doc.get(k, '')).strip() for k in ('title', 'body', 'src')]
    if not (0 < len(title) <= 240 and 0 < len(body) <= 6000 and 0 < len(src) <= 550):
        raise ValueError("Cần tên, nội dung và nguồn hợp lệ.")
    level = doc.get('level', 'staff')
    state = doc.get('state', 'draft')
    kind = doc.get('kind', 'Quy trình')
    exp = doc.get('expires', '')
    from registry import validate
    if exp:
        date.fromisoformat(exp)
    validate(kind, body, level, exp)
    if level not in ['public', 'staff'] + ['team:' + x for x in DEPTS] or state not in ['draft', 'published', 'archived']:
        raise ValueError("Trạng thái không hợp lệ.")
    if kind.startswith('place:') and (kind[6:] not in DEPTS or level != 'public' or not exp):
        raise ValueError("Điểm đến cần phạm vi công khai và ngày hết hạn.")
    if state == 'published' and exp and exp < date.today().isoformat():
        raise ValueError("Không thể công bố bản hết hạn.")
    ver = int(old['version']) + 1 if old else 1
    if old:
        d['history'].insert_one(dict(rid=int(old['id']), version=int(old['version']), record=protect(json.dumps(unpack(old), ensure_ascii=False).encode())))
    stored = protect(body.encode()) if level != 'public' else body
    rec_id = int(old['id']) if old else _next_id(d)
    d['records'].replace_one({'id': rec_id}, dict(id=rec_id, title=title, body=stored, src=src, level=level, state=state, kind=kind,
                                                    expires=exp, version=ver, updated=stamp(), owner=str(user)), upsert=True)
    invalidate('public')
    event(user, state, rec_id)
    return rec_id


def history_list(rid):
    return [json.loads(reveal(r['record'])) for r in db()['history'].find({'rid': int(rid)}).sort('version', -1)]


# ------------------------------------------------------------------ thống kê

def kind_stats():
    return list(db()['codex_events'].aggregate([
        {'$group': {'_id': '$kind', 'n': {'$sum': 1}, 'likes': {'$sum': {'$ifNull': ['$score', 0]}}}},
        {'$project': {'_id': 0, 'kind': '$_id', 'n': 1, 'likes': 1}}, {'$sort': {'n': -1}},
    ]))


def popular_depts(limit=5):
    return list(db()['codex_events'].aggregate([
        {'$match': {'dept': {'$ne': ''}}},
        {'$group': {'_id': '$dept', 'n': {'$sum': 1}}},
        {'$project': {'_id': 0, 'dept': '$_id', 'n': 1}}, {'$sort': {'n': -1}}, {'$limit': int(limit)},
    ]))


def report_rows():
    return list(db()['codex_events'].aggregate([
        {'$group': {'_id': {'d': {'$substrBytes': ['$ts', 0, 10]}, 'kind': '$kind', 'dept': '$dept'}, 'n': {'$sum': 1}, 'likes': {'$sum': {'$ifNull': ['$score', 0]}}}},
        {'$project': {'_id': 0, 'd': '$_id.d', 'kind': '$_id.kind', 'dept': '$_id.dept', 'n': 1, 'likes': 1}},
        {'$sort': {'d': -1}},
    ]))


def insights_by_kind(days):
    since = (date.today() - timedelta(days=int(days) - 1)).isoformat()
    return list(db()['codex_events'].aggregate([
        {'$match': {'kind': {'$ne': 'vote'}, 'ts': {'$gte': since}}},
        {'$group': {'_id': '$kind', 'n': {'$sum': 1}}}, {'$project': {'_id': 0, 'kind': '$_id', 'n': 1}}, {'$sort': {'n': -1}},
    ]))


# ------------------------------------------------------------------ sao lưu

def backup(user):
    """Xuất toàn bộ collection MongoDB ra tệp JSON trong thư mục dữ liệu."""
    from bson import json_util
    name = 'backup-' + time.strftime('%Y%m%d-%H%M%S') + '.json'
    d = db()
    payload = {c: list(d[c].find({})) for c in sorted(d.list_collection_names())}
    (DATA / name).write_text(json_util.dumps(payload, ensure_ascii=False), encoding='utf8')
    event(user, 'backup', name)
    return name


# ------------------------------------------------------------------ tìm kiếm

def keywords(s):
    s = fold(s).replace('bao hiem y te', 'bhyt').replace('bao hiem', 'bhyt').replace('chich ngua', 'tiem chung').replace('tiem ngua', 'tiem chung').replace('dat hen', 'dat lich')
    return set(s.split()) - set('toi cua minh xin cho hoi the nao o dau muon can duoc xem huong dan quy trinh noi bo gi va la co khong'.split())


def retrieve(query, role, semantic_search=True):
    import semantic
    q = keywords(query)
    hits = []
    records = available(role)
    scores = semantic.rank(query, records) if semantic_search else {}
    for r in records:
        t = keywords(r['title'])
        b = keywords(r['body'])
        num = len(q & t)
        score = (3 * num + len(q & b)) / max(1, len(q))
        similarity = scores.get(r['id'], 0)
        if num and score >= 1.4 or len(q & b) >= 3 and score >= .72 or similarity >= .69:
            hits.append((score + 2 * similarity, r))
    return [r for _, r in sorted(hits, key=lambda x: -x[0])[:3]]
