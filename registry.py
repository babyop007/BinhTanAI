"""Published reference material and administrative workflows. Never infer a booking from a roster."""
from catalog import *
from datetime import date
import re,json
PRICE="https://bvbinhtan.vn/danh-muc/15"
PUBLIC=[
('Trước khi đi khám BHYT','Bệnh viện hướng dẫn dùng căn cước gắn chip hoặc VNeID tại khu đăng ký BHYT. Khi chưa tra được thông tin, hỏi nhân viên về thẻ BHYT và giấy tờ có ảnh. Hướng dẫn công bố ngày 06/05/2024.',INS),
('Đặt lịch khám trên YouMed','Chọn Bệnh viện Đa khoa Bình Tân trên YouMed. Hãy kiểm tra dịch vụ, ngày và khung giờ trước khi hoàn tất trên kênh này. Chỉ coi là đã đặt khi hệ thống xác nhận.',APPT),
('Đặt lịch tiêm ngừa','Số liên hệ đặt lịch tiêm ngừa của bệnh viện là 028 3754 1785. Gọi xác nhận dịch vụ và thời gian còn nhận trước khi đi.',CONTACT),
('Liên hệ và phản ánh','Bệnh viện tại '+ADDR+'. Chăm sóc khách hàng 028 6679 6256. Đường dây nóng 096 659 1010.',CONTACT),
('Tra cứu bảng giá dịch vụ','Vào mục Công khai giá khám chữa bệnh - Tài chính trên website bệnh viện để tìm quyết định giá áp dụng. Hỏi quầy thu phí về dịch vụ cụ thể và quyền lợi trước khi thanh toán.',PRICE),
('Chuyên khoa ngoại trú','Theo bài giới thiệu ngày 03/05/2024, Khoa Khám bệnh có tiếp nhận khám Nội, Ngoại, Sản, Nhi, Da liễu, Y học cổ truyền, Tai Mũi Họng, Mắt và Răng Hàm Mặt. Xác nhận số phòng theo phiếu trong ngày.',OUT)]
def seed(k):
    if k.pref_get('public-init'):return
    for t,b,s in PUBLIC:
        k.upsert(dict(title=t,body=b,src=s,level='public',state='published',kind='Hướng dẫn tham khảo'),'system')
    k.pref_set('public-init','1')
def flows(k):
    result=dict(STEPS)
    for r in reversed(k.available('guest')):
        if r['kind'].startswith('flow:'):
            key=r['kind'][5:]
            if key in result:result[key]=(r['title'],[s.strip() for s in r['body'].splitlines() if s.strip()])
    return result
def validate(kind,body,level,expires):
    if kind.startswith('flow:'):
        if kind[5:] not in STEPS or level!='public' or not expires or not 2<=len([x for x in body.splitlines() if x.strip()])<=32:
            raise ValueError("Quy trình cần phạm vi công khai, hạn dùng và 2 đến 32 bước, mỗi dòng một bước.")
    if kind in ('Lịch khám','Bảng giá') and not expires:raise ValueError('Lịch và giá phải có ngày hết hiệu lực.')
def insights(k,days):
    if days not in (1,7,30,365):raise ValueError('Khoảng thời gian không hợp lệ.')
    return k.insights_by_kind(days)
