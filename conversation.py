"""Bounded follow-ups. Only pass intent, location and checklist state to later turns."""
import re
import knowledge as k
import registry,bulletin
from catalog import DEPTS
from assistant_local import respond
from workflows import PATTERNS
NORMAL=[
('dat lich','đặt lịch'),('dat lich kham','đặt lịch khám'),('dat lichkham','đặt lịch khám'),
('dat lic','đặt lịch'),('dat lichh','đặt lịch'),('dat lichk','đặt lịch'),('dat lichj','đặt lịch'),
('dak lich','đặt lịch'),('dat lihc','đặt lịch'),('dang ki','đăng ký'),('dky','đăng ký'),
('dk kham','đăng ký khám'),('lay so','đăng ký khám'),('boc so','đăng ký khám'),
('hen kham','đặt lịch khám'),('book lich','đặt lịch'),('book kham','đặt lịch khám'),
('bvbt','bệnh viện'),('benh vien binh tan','bệnh viện'),('bv','bệnh viện'),
('bao hiem y te','BHYT'),('bhyte','BHYT'),('bh yt','BHYT'),('byht','BHYT'),
('bao hiem','BHYT'),('khma','khám'),('phong kham nhi dong','khám nhi'),
('phog','phòng'),('bs','bác sĩ'),('pk','phòng khám'),('tui','tôi'),('ko','không'),('hok','không'),('dc','được'),
('xn','xét nghiệm'),('chich ngua','tiêm ngừa'),('tiem phong','tiêm ngừa'),('rut mau','xét nghiệm'),
('x quang','X quang'),('noi tong hop','nội khoa'),('khoa ngoai tong quat','ngoại tổng hợp'),
('yhct','y học cổ truyền'),('kham san','sản phụ khoa'),
('kham rang','răng hàm mặt'),('tmh','tai mũi họng'),('rhm','răng hàm mặt'),
('tien kham','chi phí khám'),('bao nhieu tien','chi phí'),('nhieu tien','chi phí'),
('so dt','số điện thoại'),('sdt','số điện thoại'),('tu van vien','liên hệ'),('cskh','chăm sóc khách hàng')]
def normalize(query):
    text=k.fold(query)
    for before,after in NORMAL:
        if before in text and before!=k.fold(after):text=re.sub(r'\b'+before+r'\b',k.fold(after),text)
    return text
def process(q,role,ctx,*,priority_only=False):
    from knowledge_evidence import record_template
    s=normalize(q)
    # Safety/permissions are checked on the entire original utterance first.
    if re.search(r'\b(?:kho tho|khong tho duoc|ngung tho|dau nguc|cap cuu|bat tinh|co giat|dot quy)\b',s):return respond('cấp cứu',role,{})
    if priority_only:
        first=respond(q,role,ctx,priority_only=True)
        if first or s==k.fold(q):
            return first
        return respond(s,role,ctx,priority_only=True)
    match=lambda x:bool(re.search(r'\b(?:'+x+r')\b',s))
    flow=ctx.get('flow','')
    follow=flow and match('tiep theo|buoc sau|gio lam gi|xong roi|buoc ke|con buoc nao|buoc [0-9]+') and not match('dat lich|cap cuu|trieu chung|o dau|giay to')
    if follow and flow in (flows:=registry.flows(k)):
        priority=process(q,role,ctx,priority_only=True)
        if priority:return priority
        title,steps=flows[flow]
        completed=ctx.get('done',[])
        n=next((j for j in range(len(steps)) if j not in completed),len(steps))
        explicit=re.search(r'\bbuoc (\d{1,2})\b',s)
        if explicit:n=int(explicit[1])-1
        text=f'Bước {n+1} · {steps[n]}' if 0<=n<len(steps) else 'Không có số bước đó trong danh sách.' if explicit else 'Bạn đã đánh dấu đủ các bước. Hãy kiểm tra lại giấy tờ và hướng dẫn tại viện.'
        return record_template(dict(title=title,text=text,flow=flow,actions=[],intent='steps',ctx=dict(dept=ctx['dept'],insured=ctx['insured'],flow=flow)))
    base=respond(q,role,ctx)
    if base['intent'] in ['denied','emergency','clinical']:return base
    if s!=k.fold(q):
        candidate=respond(s,role,ctx)
        if candidate['intent'] not in ('unknown','greet') or base['intent']=='unknown':base=candidate
    if base['intent'] in ['denied','emergency','clinical']:return base
    def decorate(r):
        bulletin.match(q,r,k)
        f=r.get('flow')
        if f:
            ref=next((x for x in k.available('guest') if x['kind']=='flow:'+f),None)
            if ref:
                r.update(title=ref['title'],text='Xem các bước đã cập nhật từ tài liệu bên dưới.',source=ref['src'])
                record_template(r)
        if f in registry.STEPS:r['ctx']['flow']=f
        return r
    decorate(base)
    if base['intent'] in ['unknown','staff','greet']:return base
    secondary=[]
    dep=base['ctx'].get('dept')
    if match('o dau|phong nao|den dau|cho nao|chi duong|tang may|lau may'):
        if dep:secondary.append('Ở đâu '+DEPTS[dep])
        elif match('bhyt|dang ky kham|lan dau'):
            if base['intent']=='place':
                base=decorate(respond('Khoa Khám bệnh ở đâu',role,ctx))
                base['ctx']['insured']=match('bhyt')
            else:secondary.append('Khoa Khám bệnh ở đâu')
        elif base['intent']!='contact':secondary.append('Tìm phòng khám')
    if match('dat lich|dat kham|book') and not match('da dat|huy lich|doi lich|kiem tra lich|dat lich roi'):secondary.append('Đặt lịch '+DEPTS.get(dep,''))
    if match('bhyt') and match('giay to|can mang|chuan bi|thu tuc|quy trinh|o dau|cho nao') and not match('khong bhyt|khong co bhyt'):secondary.append('Thủ tục BHYT')
    if match('may gio|gio lam viec|gio kham|lich kham hom nay') and not match('dat lich kham hom nay'):secondary.append('Giờ khám '+DEPTS.get(dep,''))
    if match('chi phi|bang gia|gia kham'):secondary.append('Bảng giá')
    seen={base['intent']}
    for other in secondary:
        if len(seen)>=3:break
        r=respond(other,role,base['ctx'])
        if r['intent'] not in seen and r['intent'] in ['place','book','insurance','hours','cost']:
            base.setdefault('related',[]).append(decorate(r))
            seen.add(r['intent'])
            if r.get('flow') and not base['ctx'].get('flow'):base['ctx']['flow']=r['flow']
    return base
