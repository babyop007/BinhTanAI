from fastapi import FastAPI,Request,Response,HTTPException,Depends,UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse,StreamingResponse,FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.datastructures import MutableHeaders
from pydantic import BaseModel,Field
import io, os, time, secrets, re, csv
import knowledge as k
from catalog import STEPS, DEPTS
from assistant_local import respond
from importer import extract
from pathlib import Path
import access,local_rag,claude_ai
ROOT=Path(__file__).parent
from contextlib import asynccontextmanager
from lean_runtime import lean_check

@asynccontextmanager
async def lifespan(app):
    import semantic,gemini_decision
    lean_check(refresh=False)
    semantic.prepare(k.available("guest"))
    if gemini_decision.gemini_status()["configured"]:
        gemini_decision.transport()
    try:
        yield
    finally:
        gemini_decision.close_transport()

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
_extra_hosts=[h.strip() for h in os.getenv("BVBT_ALLOWED_HOSTS","").split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver',*_extra_hosts])
import registry,bulletin,conversation
k.init()
registry.seed(k)
sessions={}
failures=[]
class LocalHeaders:
    """Xác thực yêu cầu và thêm header ngay trên ASGI, kể cả khi truyền tệp."""
    headers = {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"}

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        req = Request(scope)
        gateway_secret = os.getenv("BVBT_GATEWAY_SECRET", "").strip()
        if gateway_secret and scope["path"] != "/healthz":
            if not secrets.compare_digest(req.headers.get("x-bt-gateway-key", ""), gateway_secret):
                return await JSONResponse({"detail": "Chỉ cho phép truy cập qua cổng Cloudflare."}, 403)(scope, receive, send)
        if scope["method"] not in ("GET", "HEAD"):
            if req.headers.get("x-bt") != "1":
                return await JSONResponse({"detail": "Chỉ nhận thao tác từ ứng dụng."}, 403)(scope, receive, send)
            origin = req.headers.get("origin")
            if origin:
                allowed_origins = {str(req.base_url).rstrip("/")}
                allowed_origins.update(o.strip().rstrip("/") for o in os.getenv("BVBT_PUBLIC_ORIGINS", "").split(",") if o.strip())
                if os.getenv("BVBT_TRUST_PROXY") == "1" or gateway_secret:
                    xf_host = req.headers.get("x-forwarded-host", "").split(",")[0].strip()
                    if xf_host:
                        xf_proto = req.headers.get("x-forwarded-proto", "https").split(",")[0].strip()
                        if xf_proto in ("http", "https"):
                            allowed_origins.add(f"{xf_proto}://{xf_host}")
                    host_hdr = req.headers.get("host", "").strip()
                    if host_hdr:
                        allowed_origins.add(f"https://{host_hdr}")
                if origin.rstrip("/") not in allowed_origins:
                    return await JSONResponse({"detail": "Chỉ nhận thao tác từ ứng dụng."}, 403)(scope, receive, send)
            if int(req.headers.get("content-length", 0)) > 6500000:
                return await JSONResponse({"detail": "Tệp quá lớn."}, 413)(scope, receive, send)

        async def respond(message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(self.headers)
            await send(message)
        await self.app(scope, receive, respond)


app.add_middleware(LocalHeaders)
@app.exception_handler(ValueError)
async def invalid(req,exc):
    return JSONResponse({'detail':str(exc)[:240]},400)
def role(request:Request):
    u,t=sessions.get(request.cookies.get('bt'),('guest',0))
    if t>time.time() and k.membership_active(u.name,u.dept):return u
    return 'guest' 
def admin(u=Depends(role)):
    if u!='admin':raise HTTPException(403,'Hãy đăng nhập lại bằng tài khoản quản trị.')
    return u
def _is_https(request:Request)->bool:
    return request.url.scheme=='https' or (os.getenv('BVBT_TRUST_PROXY')=='1' and request.headers.get('x-forwarded-proto','').split(',')[0].strip()=='https')
@app.post('/api/login')
def login(body:dict,response:Response,request:Request):
    now=time.time()
    failures[:]=[x for x in failures if x>now-60]
    if len(failures)>=8:raise HTTPException(429,'Thử lại sau một phút.')
    row=k.user_login(str(body.get('name')))
    if not row or not secrets.compare_digest(k.digest(str(body.get('pw',''))[:128],row['salt']),row['pw']):
        failures.append(now)
        raise HTTPException(401,'Tài khoản hoặc mật khẩu chưa đúng.')
    token=secrets.token_urlsafe(32)
    sessions.pop(request.cookies.get('bt'),None)
    u=access.Actor(row['role'],row['name'],row['dept'])
    sessions[token]=(u,now+3600*4)
    response.set_cookie('bt',token,httponly=True,samesite='strict',secure=_is_https(request),max_age=14400)
    k.event(u.name,'login')
    return {'role':u}
@app.post('/api/logout')
def logout(request:Request,response:Response):
    sessions.pop(request.cookies.get('bt'),None)
    response.delete_cookie('bt',httponly=True,samesite='strict',secure=_is_https(request))
    return {}
@app.get('/api/home')
def home(u=Depends(role)):
    return dict(verifiedChat=True,role=u,identity=getattr(u,'name','guest'),department=getattr(u,'dept',''),feed=bulletin.current(k),ai=local_rag.enabled(),places=k.locations(),flows=registry.flows(k),docs=[d for d in k.available(u) if not d['kind'].startswith('place:')])
class Query(BaseModel):
    q:str=Field(min_length=1,max_length=400)
    ctx:dict=Field(default_factory=dict)
@app.post('/api/search')
def search(data:Query,u=Depends(role)):
    import semantic
    docs=k.retrieve(data.q,u)
    return {'docs':docs, 'semantic':bool(semantic.model())}
@app.post('/api/chat')
def chat(data:Query,request:Request):
    u=role(request)
    mode='staff' if u in ('staff','admin') else 'patient'
    return JSONResponse(claude_ai.answer_query(data.q,u,mode,data.ctx))
@app.post('/api/rate')
def rate(body:dict):
    k.track('vote','',1 if body.get('yes') else 0)
    return {}
@app.get('/api/insights')
def insights(days:int=30,u=Depends(admin)):
    return registry.insights(k,days)
@app.get('/api/admin')
def overview(u=Depends(admin)):
    return dict(docs=[access.unpack(d) for d in k.all_records()],logs=k.audit_list(40),stats=k.kind_stats(),popular=k.popular_depts())
@app.get('/api/history/{i}')
def history(i:int,u=Depends(admin)):
    return k.history_list(i)
@app.post('/api/save')
def save(doc:dict,u=Depends(admin)):
    return {'id':k.put(doc,u)}
@app.post('/api/import')
def ingest(file:UploadFile,u=Depends(admin)):
    results=extract(file.filename,file.file.read(6291457))
    seen={(r['title'],r['body']) for r in [access.unpack(x) for x in k.all_records() if x['state']!='archived']}
    unique=[]
    for r in results:
        fingerprint=(r['title'][:220] or file.filename[:200],r['body'])
        if fingerprint in seen:continue
        unique.append(r)
        seen.add(fingerprint)
    if not unique:raise ValueError('Toàn bộ nội dung đã tồn tại. Không nhập trùng.')
    results=unique
    for r in results:
        k.upsert(dict(title=r['title'][:220] or file.filename[:200],body=r['body'],src=file.filename[:240]+' · '+r['page']),u)
    return {'count':len(results)}
@app.get('/api/report')
def report(u=Depends(admin)):
    from openpyxl import Workbook
    wb=Workbook()
    ws=wb.active
    ws.title='Tổng hợp'
    ws.append(['Ngày','Chủ đề','Chuyên khoa','Lượt','Hữu ích'])
    for row in k.report_rows():
        ws.append([row['d'],row['kind'],DEPTS.get(row['dept'],''),row['n'],row['likes']])
    buf=io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="BinhTan.xlsx"'})
@app.post('/api/backup')
def backup(u=Depends(admin)):
    return {'name':k.backup(u)}
access.routes(app,k,sessions,admin,role)
bulletin.routes(app,k,admin)
@app.get('/api/session')
def session_status(u=Depends(role)):
    return dict(role=u,identity=getattr(u,'name','guest'),department=getattr(u,'dept',''))
@app.post('/api/evidence')
def evidence(data:Query,request:Request,u=Depends(role)):
    if len(data.q.strip())<3:raise ValueError("Nhập câu hỏi cụ thể hơn.")
    basic=respond(data.q,u,{})
    if basic['intent'] in ['clinical','emergency','denied'] or re.search(r'(?:\d[ .-]?){9,}|@',data.q):
        raise ValueError("Chỉ tra cứu thủ tục, không nhập dữ liệu cá nhân hoặc yêu cầu tư vấn y tế.")
    result=local_rag.extract(data.q,u)
    if getattr(role(request),'name',None)!=getattr(u,'name',None):raise HTTPException(403,'Phiên đã thay đổi.')
    return result
@app.post('/api/ai-preference')
def preference(body:dict,u=Depends(admin)):
    val='on' if body.get('enabled') is True else 'off'
    k.pref_set('qwen',val)
    k.event(u.name,'qwen',val)
    return {'enabled':local_rag.enabled()}
@app.get('/healthz')
def healthz():
    from lean_runtime import lean_status
    from gemini_decision import gemini_status
    try:
        k.db().command('ping')
        mongo_ok=True
    except Exception:
        mongo_ok=False
    ls=lean_status()
    gs=gemini_status()
    payload={'ok':mongo_ok,'mongo':mongo_ok,'leanVerified':ls['verified'],'leanBinary':ls['binary'],'geminiConfigured':gs['configured'],'geminiModel':gs['model'],'rattle':True}
    return JSONResponse(payload,200 if mongo_ok else 503)
claude_ai.routes(app,k,sessions,admin,role)
app.mount('/',StaticFiles(directory=ROOT/'static',html=True),name='ui')
