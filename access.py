"""Scope internal documents to an authenticated department, including search."""
from fastapi import HTTPException
import hashlib, os, re, secrets, time
from pathlib import Path
from catalog import DEPTS

try:
    import win32crypt
    _HAS_DPAPI = True
except ImportError:
    win32crypt = None
    _HAS_DPAPI = False

_MAGIC = b"BTGCM1"
_AAD = b"BinhTanAI"
_NONCE_LEN = 12

class Actor(str):
    def __new__(cls,role,name,dept=''):
        user=str.__new__(cls,role)
        user.name=name
        user.dept=dept
        return user

def _data_dir() -> Path:
    return Path(os.environ.get('BINHTAN_DATA', Path(os.getenv('LOCALAPPDATA', Path.home())) / 'BinhTanAI'))

def _data_key() -> bytes:
    env_key = os.getenv('BVBT_DATA_KEY', '').strip()
    if env_key:
        return hashlib.pbkdf2_hmac('sha256', env_key.encode('utf-8'), b'BinhTanAI-AESGCM-v1', 200_000)
    data_dir = _data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    key_file = data_dir / '.data-key'
    if key_file.is_file():
        hex_key = key_file.read_text(encoding='utf-8').strip()
        if len(hex_key) == 64:
            return bytes.fromhex(hex_key)
    raw = secrets.token_bytes(32)
    fd = os.open(str(key_file), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, raw.hex().encode('ascii'))
    finally:
        os.close(fd)
    return raw

def protect(body):
    # BLOB storage distinguishes ciphertext from imported strings, even if the string is base64.
    raw = body.encode('utf-8') if isinstance(body, str) else bytes(body)
    if _HAS_DPAPI and os.getenv('BVBT_FORCE_PORTABLE_CRYPTO') != '1':
        return win32crypt.CryptProtectData(raw,'BinhTanAI',None,None,None,1)
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = secrets.token_bytes(_NONCE_LEN)
    return _MAGIC + nonce + AESGCM(_data_key()).encrypt(nonce, raw, _AAD)

def reveal(value):
    if not isinstance(value,(bytes,bytearray)):return value
    raw = bytes(value)
    if raw.startswith(_MAGIC):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM(_data_key()).decrypt(raw[len(_MAGIC):len(_MAGIC)+_NONCE_LEN], raw[len(_MAGIC)+_NONCE_LEN:], _AAD).decode('utf-8')
    if _HAS_DPAPI:
        return win32crypt.CryptUnprotectData(raw,None,None,None,1)[1].decode('utf8')
    raise RuntimeError("Dữ liệu mã hóa Windows DPAPI không mở được trên Linux; hãy khôi phục từ bản sao lưu JSON.")

def unpack(row):
    row=dict(row)
    if 'body' in row:row['body']=reveal(row['body'])
    return row

def routes(app,k,sessions,admin,role):
    from fastapi import Depends
    @app.get('/api/members')
    def members(user=Depends(admin)):
        return k.members_list()
    @app.post('/api/members')
    def change(payload:dict,user=Depends(admin)):
        name=str(payload.get('name','')).strip().lower()
        dept=payload.get('dept','')
        if name in ['guest','admin','staff'] or not re.fullmatch(r'[a-z0-9_.-]{3,40}',name) or dept not in DEPTS:
            raise ValueError('Kiểm tra tên đăng nhập và khoa. Tên gồm 3–40 ký tự không dấu.')
        action=payload.get('action')
        secret=None
        old=k.membership_get(name)
        if action=='create' and old:raise ValueError("Tài khoản đã tồn tại.")
        if action!='create' and not old:raise ValueError("Tài khoản không tồn tại.")
        if action in ('create','reset'):
            secret=secrets.token_urlsafe(18)
            salt=secrets.token_hex(16)
            k.user_set(name,salt,k.digest(secret,salt))
            if not old:k.membership_set(name,dept,1)
        elif action=='move':k.membership_set(name,dept,old['active'])
        elif action in ('disable','enable'):k.membership_set(name,old['dept'],1 if action=='enable' else 0)
        else:raise ValueError("Thao tác không hợp lệ.")
        k.event(user.name,'member:'+action,name)
        for token,(actor,_) in list(sessions.items()):
            if actor.name==name:sessions.pop(token,None)
        return {'password':secret}
    @app.post('/api/password')
    def password(payload:dict,user=Depends(role)):
        if user=='guest':raise HTTPException(401,'Hãy đăng nhập trước.')
        value=payload.get('new','')
        if not isinstance(value,str) or not 12<=len(value)<=128:raise ValueError('Mật khẩu mới cần từ 12 đến 128 ký tự.')
        row=k.user_get(user.name)
        if not secrets.compare_digest(k.digest(str(payload.get('current',''))[:128],row['salt']),row['pw']):
            raise ValueError('Mật khẩu cũ không đúng.')
        salt=secrets.token_hex(16)
        k.user_set(user.name,salt,k.digest(value,salt),row['role'])
        k.event(user.name,'password changed')
        for token,(actor,_) in list(sessions.items()):
            if actor.name==user.name:sessions.pop(token,None)
        return {'ok':True}
