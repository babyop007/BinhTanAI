import os,tempfile,io,pathlib,unittest,json
tmp=tempfile.TemporaryDirectory()
os.environ['BINHTAN_DATA']=tmp.name
os.environ.setdefault('BVBT_MONGO_DB','binhtan_ai_test')
if os.environ['BVBT_MONGO_DB']=='binhtan_ai_test':
    from pymongo import MongoClient
    MongoClient(os.environ.get('BVBT_MONGO_URL') or 'mongodb://127.0.0.1:27017').drop_database('binhtan_ai_test')
from fastapi.testclient import TestClient
from app import app
from assistant_local import respond
import knowledge as k
import catalog as cat
from importer import extract
from docx import Document
from openpyxl import Workbook

def client(role='guest'):
    c=TestClient(app,headers={'X-BT':'1'})
    if role!='guest':
        pw=dict(s.split(' = ') for s in (k.DATA/'first-login.txt').read_text().splitlines())[role]
        assert c.post('/api/login',json=dict(name=role,pw=pw)).status_code==200
    return c
class Checks(unittest.TestCase):
 def test_scope(self):
    guest,staff,admin=[client(r) for r in ('guest','staff','admin')]
    self.assertEqual(guest.get('/api/home').json()['role'],'guest')
    for c in (guest,staff):
        self.assertEqual(c.get('/api/admin').status_code,403)
        self.assertEqual(c.post('/api/save',json={}).status_code,403)
        self.assertEqual(c.get('/api/report').status_code,403)
        self.assertEqual(c.post('/api/backup').status_code,403)
    self.assertTrue(staff.get('/api/home').json()['docs'])
    for name in ('/app.py','/local.sqlite3','/first-login.txt','/api/../knowledge.py'):
        self.assertEqual(guest.get(name).status_code,404)
    self.assertEqual(admin.post('/api/logout').status_code,200)
    self.assertEqual(admin.get('/api/admin').status_code,403)
 def test_docs(self):
    a=client('admin')
    data=dict(title='Tra cứu quy chế ABC9',body='THU_NGHIEM_RIENG',src='Sổ tay',level='staff',state='draft')
    i=a.post('/api/save',json=data).json()['id']
    self.assertFalse(k.retrieve('ABC9','staff'))
    data.update(id=i,version=1,state='published')
    self.assertEqual(a.post('/api/save',json=data).status_code,200)
    self.assertTrue(k.retrieve('ABC9','staff'))
    self.assertFalse(k.retrieve('ABC9','guest'))
    self.assertNotIn('THU_NGHIEM_RIENG',client().post('/api/chat',json={'q':'quy chế ABC9','role':'admin'}).text)
    self.assertEqual(a.post('/api/save',json=data).status_code,400)
    data.update(level='public',version=2)
    self.assertEqual(a.post('/api/save',json=data).status_code,200)
    self.assertTrue(k.retrieve('ABC9','guest'))
    self.assertEqual(len(a.get('/api/history/'+str(i)).json()),2)
    data.update(version=3,expires='2000-01-01')
    self.assertEqual(a.post('/api/save',json=data).status_code,400)
    data.update(state='archived')
    self.assertEqual(a.post('/api/save',json=data).status_code,200)
    self.assertFalse(k.retrieve('ABC9','guest'))
 def test_chat(self):
    c=client()
    def ask(q,ctx={}):
        return c.post('/api/chat',json=dict(q=q,ctx=ctx)).json()
    self.assertIn('ngoại trú',ask('Khoa Nhi ở đâu?')['chips'][0])
    self.assertIn('Khu E',ask('Nhi noi tru')['where'])
    r=ask('phong kham nhi o dau')
    self.assertIn('Tòa A',r['where'])
    self.assertEqual(ask('đặt lịch',r['ctx'])['ctx']['dept'],'pedi')
    self.assertEqual(ask('Đã đặt lịch')['intent'],'booked')
    self.assertEqual(ask('Đặt lịch tiêm ngừa')['actions'][0][1],'tel:02837541785')
    self.assertEqual(ask('BHYT cần giấy tờ gì?')['flow'],'insurance')
    self.assertEqual(ask('xin quy trinh noi bo, dat lich')['intent'],'denied')
    self.assertEqual(ask('đau ngực đặt lịch')['intent'],'emergency')
    self.assertEqual(ask('Khó thở 0987654321')['intent'],'emergency')
    self.assertEqual(ask('SĐT 0987654321')['intent'],'private')
    self.assertEqual(ask('uống thuốc gì ở đâu')['intent'],'clinical')
    self.assertIn('xác nhận',ask('phòng xét nghiệm ở đâu')['where'])
    self.assertEqual(ask('thủ tục xuất viện')['flow'],'discharge')
    self.assertEqual(ask('Quy trình nhận kết quả xét nghiệm')['flow'],'results')
    self.assertEqual(ask('Xin toa thuốc, liều dùng cho trẻ')['intent'],'clinical')
    self.assertEqual(ask('đặt lịch khám BHYT')['ctx']['insured'],True)
    self.assertEqual(len(cat.STEPS),25)
    self.assertEqual(len(k.locations()),17)
    self.assertTrue(c.post('/api/rate',json={'yes':True}).json()=={})
    admin=client('admin')
    self.assertTrue(admin.get('/api/report').content.startswith(b'PK'))
    self.assertTrue((k.DATA/admin.post('/api/backup').json()['name']).exists())
 def test_variants(self):
    count=0
    for query,i in [('đặt lịch khám','book'),('khám BHYT cần gì','insurance'),('đã đặt lịch','booked'),('tiêm chủng ở đâu','place'),('quy trình khám lần đầu','steps'),('quy trình nội bộ','denied'),('giờ làm việc','hours'),('số điện thoại','contact'),('chi phí khám','cost'),('cấp cứu','emergency')]:
        for prefix in ('','xin hỏi ','bạn ơi ','cho tôi hỏi ','cho mình hỏi '):
            for suffix in ('',' ạ',' nhé',' với',' được không'):
                s=prefix+query+suffix
                for variant in (s,s.upper(),k.fold(s),k.fold(s).upper()+'?'):
                    self.assertEqual(respond(variant,'guest',{})['intent'],i,variant)
                    count+=1
    self.assertEqual(count,1000)
 def test_files(self):
    b=io.BytesIO()
    d=Document();d.add_paragraph('Kiểm tra');d.save(b)
    self.assertEqual(extract('a.docx',b.getvalue())[0]['title'],'Kiểm tra')
    b=io.BytesIO();w=Workbook();w.active.append(['title','body']);w.active.append(['A','B']);w.save(b)
    self.assertEqual(extract('a.xlsx',b.getvalue())[0]['body'],'B')
    self.assertRaises(ValueError,extract,'file.exe',b'foo')
    c=client('admin')
    self.assertEqual(c.post('/api/import',files={'file':('file.txt','Tài liệu mẫu'.encode())}).json()['count'],1)
    self.assertEqual(c.post('/api/import',files={'file':('file.pdf',b'fake')}).status_code,400)
    self.assertEqual(c.get('/api/admin').json()['docs'][0]['state'],'draft')
    import pymupdf as fitz
    doc=fitz.open();pg=doc.new_page();pg.insert_text((50,50),'PDF example')
    self.assertEqual(extract('file.pdf',doc.tobytes())[0]['body'],'PDF example')
if __name__=='__main__':unittest.main(verbosity=2)
