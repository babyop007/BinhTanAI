"""Read-only bridge for public roster and fee exports. No patient rows or credentials."""
import csv, io, re, json
from datetime import date,time
from fastapi import Depends,UploadFile
from fastapi.responses import Response
from catalog import DEPTS
FIELDS=['loai','khoa','ten','tu_ngay','den_ngay','gio_bat_dau','gio_ket_thuc','vi_tri','gia_vnd','nguon']
TYPES={'lich':'Lịch khám','gia':'Bảng giá','tin':'Thông báo','lienhe':'Danh bạ'}
def parse(raw):
    if len(raw)>500000:raise ValueError('Giới hạn 500 KB.')
    try:
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        if reader.fieldnames!=FIELDS:raise ValueError('Sai cột. Hãy tải mẫu CSV và giữ nguyên tiêu đề.')
        data=list(reader)
    except (csv.Error,UnicodeError):raise ValueError('Cần tệp CSV UTF-8 hợp lệ.')
    if not 1<=len(data)<=300:raise ValueError('Cần 1 đến 300 dòng.')
    unique=set()
    for idx,row in enumerate(data,2):
        if None in row or any(v is None or len(v)>300 or v.strip().startswith(('=','+','@','-')) or '\n' in v or '\r' in v for v in row.values()):
            raise ValueError(f'Dòng {idx} chứa cột không hợp lệ.')
        row.update({k:v.strip() for k,v in row.items()})
        typ=row['loai']
        try:
            if typ not in TYPES or row['khoa'] not in DEPTS or not row['ten'] or not row['nguon']:raise ValueError()
            start,end=[date.fromisoformat(row[t]) for t in ['tu_ngay','den_ngay']]
            row.update(tu_ngay=start.isoformat(),den_ngay=end.isoformat())
            if start>end or end<date.today():raise ValueError()
            if typ=='lich':
                a,b=row['gio_bat_dau'],row['gio_ket_thuc']
                if any(not re.fullmatch(r'\d\d:\d\d',x) for x in [a,b]) or time.fromisoformat(a)>=time.fromisoformat(b) or start!=end:raise ValueError()
            if typ=='gia' and not re.fullmatch('[0-9]{1,11}',row['gia_vnd']):raise ValueError()
            key=tuple(row.values())
            if key in unique:raise ValueError('trùng')
            unique.add(key)
        except ValueError:raise ValueError(f'Dòng {idx} sai loại, khoa, nguồn, thời gian, giá hoặc bị trùng.')
    return data

def current(k,allrows=False):
    v=k.pref_get('bulletin')
    if not v:return []
    entries=json.loads(v)
    today=date.today().isoformat()
    if allrows:return entries
    return [e for e in entries if e['den_ngay']>=today and (e['loai']=='lich' or e['tu_ngay']<=today)]
def routes(app,k,admin):
    @app.get('/api/template')
    def template(u=Depends(admin)):
        text='\ufeff'+','.join(FIELDS)+'\r\n'
        return Response(text,media_type='text/csv',headers={'Content-Disposition':'attachment; filename="BinhTan-template.csv"'})
    @app.get('/api/feed')
    def feed(u=Depends(admin)):
        v=k.pref_get('pending-feed')
        return {'pending':json.loads(v) if v else [],'published':current(k,True)}
    @app.post('/api/feed-check')
    def check(file:UploadFile,u=Depends(admin)):
        data=parse(file.file.read(500001))
        k.pref_set('pending-feed',json.dumps(data))
        k.event(u.name,'import:draft',len(data))
        return data
    @app.post('/api/feed-publish')
    def publish(payload:dict,u=Depends(admin)):
        pending=k.pref_get('pending-feed')
        if not pending or json.loads(pending)!=payload.get('rows'):raise ValueError('Bản nháp đã thay đổi. Cần kiểm tra lại.')
        prev=k.pref_get('bulletin')
        if prev is not None:k.pref_set('previous-feed',prev)
        k.pref_set('bulletin',pending)
        k.pref_del('pending-feed')
        k.event(u.name,'feed:approved',len(payload['rows']))
        return {'ok':True}
    @app.post('/api/feed-withdraw')
    def withdraw(payload:dict,u=Depends(admin)):
        prev=k.pref_get('bulletin')
        if prev is not None:k.pref_set('previous-feed',prev)
        k.pref_del('bulletin')
        k.event(u.name,'feed:withdraw')
        return {'ok':True}
def match(query,answer,k):
    mode={'hours':'lich','cost':'gia','contact':'lienhe','book':'lich'}.get(answer['intent'])
    if not mode:return
    dept=answer['ctx'].get('dept')
    words=k.keywords(query)-set('bac si lich kham gia bao nhieu tien phi hom nay mai luc may gio dat ngay thu bay sang chieu chieu nao chu nhat chi bang lien he so dien thoai'.split())
    candidates=[]
    from datetime import timedelta
    q=k.fold(query)
    day=re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b',q)
    if day is None:day=re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b',query)
    wanted=None
    if day:
        try:wanted=date(*map(int,day.groups()[::-1])).isoformat()
        except ValueError:return
    elif 'hom nay' in q:wanted=date.today().isoformat()
    elif 'ngay mai' in q:wanted=(date.today()+timedelta(days=1)).isoformat()
    for row in current(k):
        if row['loai']!=mode or dept and dept!=row['khoa']:continue
        if mode=='lich' and wanted and row['tu_ngay']!=wanted:continue
        similarity=len(words & k.keywords(row['ten']+' '+DEPTS[row['khoa']]))
        if dept or similarity:candidates.append((-similarity,row['tu_ngay'],row['gio_bat_dau'],row))
    if candidates:answer['feed']=[x[-1] for x in sorted(candidates,key=lambda v:v[:3])[:4]]
