from catalog import *
from knowledge import fold, retrieve,locations
from router import route
from workflows import PATTERNS
from knowledge_evidence import record_template
import re

_PLACE_QUESTION = re.compile(
    r'\b(?:o dau|cho nao|lau may|tang may|phong may|phong nao|quay nao|vi tri|chi duong|den dau|di dau)\b'
)
_PLACE_REFERENCE = re.compile(
    r'\b(?:(?:khoa|phong(?: kham)?|quay|khu|cho)(?: do| nay| ay| vua nhac| vua noi)|'
    r'xin|chao|cho|hoi|minh|toi|em|ban|muon|biet|giup|voi|the|vay|con|thi|nam|o|la|a|nhe|ha)\b'
)

def _place_followup(s):
    # Chỉ nối với khoa cũ khi câu không còn tên đích khác hoặc số phòng.
    rest, count = _PLACE_QUESTION.subn(' ', s)
    return count > 0 and not _PLACE_REFERENCE.sub('', rest).strip()

def clinical_reply():
    return dict(title='Cần nhân viên y tế tư vấn',
                text='Trợ lý có thể giải nghĩa thuật ngữ và hướng dẫn thủ tục. Hãy nhờ nhân viên y tế đánh giá triệu chứng, kết quả hoặc cách dùng thuốc của bạn. Nếu khẩn cấp, liên hệ cấp cứu ngay.',
                source=CONTACT, actions=[CALL,['Cấp cứu BV','tel:02837541784']], chips=[],
                intent='clinical', ctx={'dept':'','insured':False}, resolved=False)

def respond(q,role,c,*,priority_only=False):
    s=fold(q)
    r=route(q,role,c)
    i=r['intent']; d=r.get('dept','')
    has=lambda x:bool(re.search(r'\b(?:'+x+r')\b',s))
    if i=='emergency' or has('cap cuu|bat tinh|ngung tho|kho tho|dau nguc|co giat|ngat xiu|chay mau nhieu|khong tho duoc|dot quy|tu tu'):i='emergency'
    elif role=='guest' and has('noi bo|tai lieu nhan vien|quy trinh nhan vien'):i='denied'
    elif i=='clinical' and not has('chan doan hinh anh|khu dieu tri') or has('lieu dung|lieu thuoc|uong thuoc gi|u[o]?ng may vien|chan doan|ke don|benh gi|dau bung|trieu chung|kham khoa nao|nen kham gi|bi sot|bi dau'):i='clinical'
    elif has('da dat|co hen|huy lich|doi lich|kiem tra lich|tra cuu lich hen|dat roi|co lich hen|dat lich roi'):i='booked'
    elif has('dat lich|dat hen|dang ky online|dat kham|book|youmed|dang ky truc tuyen|lay so truoc'):i='book'
    elif has('gio lam viec|may gio|thu bay|thu 7|chu nhat|gio kham|gio mo cua|hom nay co kham|lich kham'):i='hours'
    elif has('gia kham|chi phi|bao nhieu tien|bang gia|vien phi'):i='cost'
    elif has('dia chi benh vien|so dien thoai|hotline|cham soc khach hang|lien he|phan anh|gop y'):i='contact'
    elif has('o dau|den dau|cho nao|di dau|chi duong|lau may|tang may|phong may|tim phong|den cho nao|phong nao|quay nao|vi tri|lam xong di dau'):i='place'
    elif has('bhyt|bao hiem') and not has('gia|chi phi'):i='insurance'
    elif has('quy trinh|thu tuc|lan dau|tai kham|kham the nao|cac buoc|huong dan kham|di kham|muon kham|dang ky kham') and not d and i!='staff':i='steps'
    if has('tiem chung|tiem ngua|chich ngua|vac xin|vaccine'):d='vaccine'
    elif has('nhi|em be|con toi|cho con|cho be|tre em|em be|noi tru nhi'):d='pediWard' if has('noi tru|tham benh|khu dieu tri') else 'pedi'
    elif has('tai mui hong|tmh'):d='ent'
    elif has('rang ham mat|rhm|kham rang'):d='dental'
    elif has('kham mat|nhan khoa|khoa mat'):d='eye'
    elif has('sieu am|x quang|xquang|chan doan hinh anh'):d='imaging'
    elif has('xet nghiem|lay mau'):d='lab'
    elif has('nhan thuoc|lay thuoc|nha thuoc'):d='pharmacy'
    elif has('khoa kham benh|kham ngoai tru|quay tiep nhan'):d='general'
    if d not in DEPTS:d=''
    if i=='place' and has('so phong|phong so|phong [0-9]+') and not d:c={}
    if not d and i=='place' and _place_followup(s):
        d=c.get('dept','')
    if i in ['hours','book'] and not d and has('o dau|cho nao|con|o do|dat lich|may gio|the nao|thu 7|phong may') and not has('khoa|xet nghiem|sieu am'):d=c.get('dept','')
    if d not in DEPTS:d=''
    if i=='clinical' and has('chan doan hinh anh') and not has('benh gi|trieu chung'):i='place'
    insured=bool((has('bhyt|bao hiem') or r.get('insured') or (c.get('insured') and i in ['steps','book','place','hours'])) and not has('khong co bhyt|khong bhyt|dich vu'))
    if i=='unknown' and d:i='place'
    if i in ('denied','emergency','clinical','greet','unknown'):d='';insured=False
    def answer(title,text,source='',actions=None,chips=None,**extra):
        return record_template(dict(title=title,text=text,source=source,actions=actions or [],chips=chips or [],intent=i,ctx={'dept':d,'insured':insured},**extra))
    if i=='emergency':
        return answer('Liên hệ cấp cứu ngay','Nếu đang ở bệnh viện, báo ngay cho nhân viên y tế gần nhất. Nếu ở ngoài, gọi cấp cứu tại địa phương. Đừng chờ phản hồi qua chat.',CONTACT,[['Cấp cứu BV · 028 3754 1784','tel:02837541784']])
    if i=='denied':return answer('Thông tin dành cho nhân viên','Đăng nhập ở mục Nhân viên để xem tài liệu được cấp quyền.')
    if i=='clinical':return clinical_reply()
    if priority_only:return None
    need_docs=role!='guest' or i in ('unknown','staff','hours','cost') or (
        not d and has('nhap vien|xuat vien|sao luc|chuyen tuyen|giay nghi|tham benh|noi soi|ho so benh an|kham suc khoe'))
    docs=retrieve(q,role,i in ('unknown','staff') or role!='guest' and has('tai lieu|tra cuu|quy trinh')) if need_docs else []
    if role!='guest' and (has('quy trinh|noi bo|tai lieu|bieu mau|tra cuu|nghiep vu') or i=='staff') or (docs and i in ['unknown','staff']):
        return answer('Tài liệu phù hợp' if docs else 'Chưa có quy trình phù hợp','Xem nguồn và ngày cập nhật trước khi áp dụng.' if docs else 'Hỏi khoa phụ trách để đối chiếu tài liệu đang có hiệu lực.',docs=docs)
    if i not in ('book','booked','hours','cost','insurance','contact') and not has('o dau|phong nao|vi tri|lau may|tang may'):
        for code,rx in PATTERNS.items():
            if has(rx) and not (code=='visit' and d):
                i='steps'
                return answer(STEPS[code][0],'Danh sách chuẩn bị tham khảo. Gọi CSKH để xác nhận thủ tục, điểm tiếp nhận và dịch vụ hiện có.',CONTACT,[CALL],['Tìm phòng khám'],flow=code)
    if i=='booked':
        return answer('Kiểm tra lịch đã đặt','Mở mục lịch hẹn trên kênh đã đặt và kiểm tra trạng thái, số thứ tự, nơi tiếp nhận. Để đổi hoặc hủy, thao tác tại kênh đó nếu có tùy chọn, hoặc gọi CSKH. Trợ lý chưa truy cập được phiếu hẹn.',APPT,[['Mở trang YouMed',APPT],CALL],['Tìm phòng khám','Hướng dẫn tái khám'])
    if i=='book':
        if d in ['pediWard','lab','pharmacy','imaging']:
            return answer('Xác nhận với nơi tiếp nhận','Chưa có kênh đặt trực tiếp đã xác minh cho điểm này. Gọi CSKH hoặc hỏi nhân viên đã cấp phiếu.',CONTACT,[CALL])
        if d=='vaccine':return answer('Đặt lịch tiêm chủng','Gọi số đặt tiêm riêng để hỏi lịch còn trống. Chưa có lịch hẹn nào được tạo trong chat.',CONTACT,[VCALL],['Tiêm chủng ở đâu?'],flow='vaccine')
        return answer('Đặt khám'+(' · '+DEPTS[d] if d else ''),'Mở YouMed, chọn dịch vụ'+(' phù hợp BHYT nếu có' if insured else '')+' và ngày giờ còn trống. Chỉ khi YouMed xác nhận thì bạn mới có lịch. Trợ lý không giữ chỗ và không gửi nội dung chat sang YouMed.',APPT,[BOOK,CALL],['Tôi đã đặt lịch','Khám BHYT cần gì?'],flow='book')
    if i=='insurance' and not has('khong co bhyt|khong bhyt'):
        return answer('Đăng ký khám BHYT','Đến khu đăng ký BHYT, chuẩn bị căn cước gắn chip hoặc VNeID. Nếu chưa tra được thông tin, mang theo thẻ BHYT và giấy tờ có ảnh để đối chiếu. Hướng dẫn công bố ngày 06/05/2024. Xác nhận điều kiện và mức hưởng với quầy tiếp nhận.',INS,[CALL],['Khoa Khám bệnh ở đâu?','Đặt khám BHYT'],flow='insurance')
    if i=='hours' and docs and docs[0]['kind']=='Lịch khám':return answer('Lịch tham khảo','Xác nhận tại viện trước khi đi.',docs=docs)
    if i=='hours':
        if d=='vaccine':return answer('Giờ tiêm chủng',place(d)['description'],VAX,[VCALL])
        return answer('Xác nhận giờ tiếp nhận'+(' · '+DEPTS[d] if d else ''),'Giờ đăng ký và lịch khám từng phòng có thể khác nhau. Trợ lý chưa nhận được lịch trực hôm nay. Vui lòng gọi trước hoặc xem khung giờ trên kênh đặt hẹn.',CONTACT,[CALL,BOOK])
    if i=='cost' and any(x['kind']=='Bảng giá' for x in docs):return answer('Tài liệu về chi phí','Đối chiếu khoản phí tại quầy trước khi thanh toán.',docs=docs)
    if i=='cost':return answer('Tra cứu chi phí','Chọn “Dành cho người dân” rồi “Chi phí khám, chữa bệnh” trên website bệnh viện. Gọi CSKH để đối chiếu dịch vụ và quyền lợi BHYT.','https://bvbinhtan.vn/danh-muc/15',[['Công khai giá của bệnh viện','https://bvbinhtan.vn/danh-muc/15'],CALL])
    if i=='contact' or has('dia chi|dia diem benh vien|duong den benh vien|benh vien o dau'):
        return answer('Bệnh viện Đa khoa Bình Tân',ADDR+'. Điện thoại 028 3754 2955. Đường dây nóng 096 659 1010.',CONTACT,[CALL,['Mở bản đồ',MAP],['Gọi bệnh viện','tel:02837542955']])
    if has('nhap vien|xuat vien|sao luc|chuyen tuyen|giay nghi|tham benh|noi soi|ho so benh an|kham suc khoe') and not d:
        return answer('Cần đối chiếu thủ tục','Kho hiện chưa có quy trình đã duyệt cho yêu cầu này. Hỏi nơi tiếp nhận hoặc gọi CSKH trước khi đến.',CONTACT,[CALL],docs=docs)
    if i=='place' or d and i=='steps':
        if d=='pedi' and has('khoa nhi') and not has('ngoai tru|dang ky|phong kham|dua con|cho be|cho con|kham nhi'):
            return answer('Bạn muốn đến đâu ở khoa Nhi?','Nơi đăng ký khám và khoa điều trị có thể khác nhau.',chips=['Khám Nhi ngoại trú','Khoa Nhi nội trú'])
        if not d:return answer('Bạn muốn đến khoa hoặc phòng nào?','Chọn một điểm trong danh mục. Nếu có phiếu khám, ưu tiên số phòng trên phiếu.',actions=[['Chọn khoa, phòng','@directory'],CALL],chips=['Khám Nhi ngoại trú','Tiêm chủng ở đâu?','Khoa Khám bệnh'])
        loc=next(x for x in locations() if x['id']==d)
        return answer(loc['title'],loc['description'],loc['source'],[VCALL if d=='vaccine' else CALL,['Danh mục khoa','@directory']],['Đặt lịch','Giờ khám?'] if d not in ['lab','pediWard','pharmacy','imaging'] else [],where=loc['where'],flow={'vaccine':'vaccine','lab':'lab','imaging':'lab','pharmacy':'med'}.get(d))
    if i=='steps':
        f='follow' if has('tai kham') else 'insurance' if insured else 'first'
        return answer(STEPS[f][0],'Dùng danh sách dưới đây để tự đánh dấu từng bước. Luôn ưu tiên hướng dẫn của nhân viên và phiếu khám tại viện.',INS if f=='insurance' else OUT,chips=['Đặt lịch','Tìm phòng khám'],flow=f)
    if docs and i=='unknown':return answer('Kết quả tra cứu','Xem tài liệu liên quan bên dưới.',docs=docs)
    return answer('Mình có thể giúp gì?' if i=='greet' else 'Mình chưa xác định được yêu cầu','Bạn có thể hỏi về thủ tục, đặt khám hoặc gõ tên khoa. Nếu cần hướng dẫn trực tiếp, liên hệ CSKH.',CONTACT,[CALL],['Đặt lịch khám','Tìm phòng khám','Quy trình khám'])
