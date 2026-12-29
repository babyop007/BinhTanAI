import unittest, os,io,csv
from datetime import date,timedelta
from test_app import client,k
import bulletin
class Full(unittest.TestCase):
 def test_context(self):
    g=client()
    def ask(s,ctx={}):return g.post('/api/chat',json={'q':s,'ctx':ctx}).json()
    r=ask('Tui đi khám BHYT cần mang gì, ở đâu và mấy giờ?')
    self.assertEqual({x['intent'] for x in [r]+r['related']},{'place','hours','insurance'})
    self.assertIn('Bước 2',ask('tiếp theo',dict(r['ctx'],done=[0]))['text'])
    self.assertEqual(ask('dat lihc kham tmh')['ctx']['dept'],'ent')
    self.assertEqual(ask('cấp cứu và đặt lịch khám nhi')['intent'],'emergency')
    self.assertFalse(ask('cấp cứu và đặt lịch khám nhi').get('related'))
 def test_departments(self):
    a=client('admin')
    def act(action,dept='pedi'):
        r=a.post('/api/members',json=dict(action=action,name='qa.nv',dept=dept))
        self.assertEqual(r.status_code,200)
        return r.json().get('password')
    pw=act('create')
    person=client()
    def login():
        return person.post('/api/login',json=dict(name='qa.nv',pw=pw))
    self.assertEqual(login().status_code,200)
    doc=dict(title='Tài liệu phòng thử',body='SECRET_QA_TRIAL_098',src='simulated',level='team:pedi',state='published')
    i=a.post('/api/save',json=doc).json()['id']
    self.assertIsInstance(k.db()['records'].find_one({'id':i})['body'],bytes)
    self.assertIn(doc['body'],person.get('/api/home').text)
    for c in [client('staff'),client()]:
        self.assertNotIn(doc['body'],c.get('/api/home').text)
        self.assertNotIn(doc['body'],c.post('/api/search',json={'q':'Tài liệu phòng thử'}).text)
        self.assertNotIn(doc['body'],c.post('/api/chat',json={'q':'Tài liệu phòng thử'}).text)
        self.assertEqual(c.post('/api/members',json={}).status_code,403)
    act('move','ob')
    self.assertEqual(person.get('/api/home').json()['role'],'guest')
    self.assertEqual(login().status_code,200)
    self.assertNotIn(doc['body'],person.get('/api/home').text)
    act('disable','ob')
    self.assertEqual(login().status_code,401)
    act('enable','ob')
    pw=act('reset','ob')
    self.assertEqual(login().status_code,200)
    self.assertEqual(person.post('/api/password',json={'current':pw,'new':'new-simulated-password'}).status_code,200)
    self.assertEqual(person.get('/api/session').json()['role'],'guest')
    self.assertEqual(login().status_code,401)
 def test_feed(self):
    a=client('admin');g=client()
    today=date.today().isoformat()
    def upload(row):
        buf=io.StringIO()
        writer=csv.writer(buf);writer.writerow(bulletin.FIELDS);writer.writerow(row)
        return a.post('/api/feed-check',files={'file':('test.csv',buf.getvalue().encode())})
    self.assertEqual(upload(['lich','pedi','Ví dụ',today,today,'11:00','06:00','Ví dụ','','Sim']).status_code,400)
    inp=['lich','pedi','Tên thử',today,today,'09:00','10:00','TEST','','Sim']
    draft=upload(inp).json()
    self.assertFalse(g.get('/api/home').json()['feed'])
    self.assertEqual(a.post('/api/feed-publish',json={'rows':[]}).status_code,400)
    self.assertEqual(a.post('/api/feed-publish',json={'rows':draft}).status_code,200)
    result=g.post('/api/chat',json={'q':'Giờ khám Nhi hôm nay'}).json()
    self.assertEqual(result['feed'][0]['ten'],'Tên thử')
    self.assertFalse(g.post('/api/chat',json={'q':'Giờ khám Nhi ngày mai'}).json().get('feed'))
    self.assertEqual(a.post('/api/feed-withdraw',json={}).status_code,200)
    self.assertFalse(g.get('/api/home').json()['feed'])
    self.assertTrue(a.get('/api/insights?days=7').json())
 def test_docs(self):
    a=client('admin');g=client()
    r=dict(title='Luồng mới mẫu',body='Một\nHai',src='Test',kind='flow:first',level='public',state='published',expires=str(date.today()+timedelta(days=2)))
    i=a.post('/api/save',json=r).json()['id']
    self.assertEqual(g.get('/api/home').json()['flows']['first'][1],['Một','Hai'])
    a.post('/api/save',json=dict(r,id=i,version=1,state='archived'))
    self.assertNotEqual(g.get('/api/home').json()['flows']['first'][1],['Một','Hai'])
    file={'file':('tmp.txt','Xin chào bạn'.encode())}
    self.assertEqual(a.post('/api/import',files=file).status_code,200)
    self.assertEqual(a.post('/api/import',files=file).status_code,400)
 def test_evidence(self):
    g=client()
    r=g.post('/api/evidence',json={'q':'Đặt lịch khám trên YouMed'})
    self.assertEqual(r.status_code,200,r.text)
    docs={d['id']:d for d in g.get('/api/home').json()['docs']}
    self.assertTrue(r.json()['evidence'],r.text)
    for h in r.json()['evidence']:
        self.assertIn(h['text'],docs[h['id']]['body'])
    self.assertEqual(g.post('/api/evidence',json={'q':'Cấp cứu'}).status_code,400)
    self.assertEqual(g.post('/api/chat',json={'q':'đau ngực 0987654321'}).json()['intent'],'emergency')
    self.assertEqual(g.post('/api/ai-preference',json={'enabled':False}).status_code,403)
    admin=client('admin')
    admin.post('/api/ai-preference',json={'enabled':False})
    self.assertEqual(g.post('/api/evidence',json={'q':'Tiếp nhận BHYT'}).status_code,400)
    admin.post('/api/ai-preference',json={'enabled':True})
if __name__=='__main__':unittest.main(verbosity=2)
