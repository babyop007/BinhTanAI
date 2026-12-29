"""Phục hồi dữ liệu MongoDB từ tệp backup-*.json do /api/backup tạo ra."""
import json,sys,time
from pathlib import Path
from bson import json_util
from knowledge import DATA
import claude_store as store

def restore():
    name=sys.argv[1] if len(sys.argv)>1 else ''
    backups={p.name:p for p in DATA.glob('backup-*.json')}
    if name not in backups:
        print("Dừng máy chủ. Chạy python backup_restore.py <tên tệp sao lưu>.\n",*backups,sep='\n')
        return
    payload=json_util.loads(backups[name].read_text(encoding='utf8'))
    d=store.db()
    for c,docs in payload.items():
        if not isinstance(docs,list):continue
        d[c].delete_many({})
        if docs:d[c].insert_many(docs)
    print('Đã phục hồi MongoDB. Khởi động lại ứng dụng.')
if __name__=='__main__':restore()
