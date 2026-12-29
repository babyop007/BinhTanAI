import React,{useState} from 'react'
import {Search, MapPin, ArrowRight, ChevronRight, Check, Plus, Upload, Download, BookOpen, FileText, Clock, KeyRound, ExternalLink, Save, History} from 'lucide-react'
import {api,fold,Doc,Source,Checklist,Action} from './common'
import {Board,FeedAdmin} from './board'
import {Evidence,Reminder,Members,AIConfig,Password,Insights} from './extras'
import {BookingDemo} from './booking-demo'
import QRCode from 'qrcode'
export const youmed='https://youmed.vn/dat-kham/benh-vien/benh-vien-binh-tan'
const tel=['CSKH · 028 6679 6256','tel:02866796256']
function Filter({value,onChange,hint}){return <label className="filter"><Search size={18}/><input placeholder={hint} value={value} onChange={e=>onChange(e.target.value)}/></label>}
export function Directory({app}){
 const [q,setQ]=useState(''), [d,setD]=useState(app.target||''),[qr,setQr]=useState('')
 const loc=app.data.places.find(x=>x.id===d)
 const found=app.data.places.filter(x=>fold(x.title+' '+x.where+' '+({eye:'nhan khoa',ent:'tmh',dental:'rhm',imaging:'sieu am x-quang',vaccine:'tiem ngua',pedi:'em be'}[x.id]||'')).includes(fold(q)))
 const open=id=>{setD(id);setQr('');document.querySelector('main').scrollTop=0}
 return <><h2>Tìm khoa, phòng</h2><p>Chọn điểm đến. Ưu tiên thông tin trên phiếu khám và biển chỉ dẫn tại viện.</p>
 {loc?<div className="paper"><button className="source" onClick={()=>open('')}>← Tất cả điểm đến</button><h3>{loc.title}</h3><div className="where"><MapPin/>{loc.where}</div><p>{loc.description}</p>
 <Source url={loc.source}/><div className="wrap"><Action item={loc.id==='vaccine'?['Đặt tiêm · 028 3754 1785','tel:02837541785']:tel}/>{!['pediWard','pharmacy','lab','imaging'].includes(d)&&<button className="outline" onClick={()=>app.ask('Đặt lịch '+loc.title)}>Hướng dẫn đặt lịch</button>}
 <button className="outline" onClick={()=>app.go('map',{from:'',to:'khoa:'+loc.id})}>Chỉ đường 3D</button>
 <button className="outline" onClick={async()=>setQr(await QRCode.toDataURL([loc.title,loc.where,'Xác nhận lại tại quầy trước khi đi.',loc.source].join('\n'),{width:300,margin:2}))}>Tạo QR chỉ dẫn</button></div>
 {qr&&<div className="qr"><img width="215" src={qr}/><small>QR văn bản · Quét để lưu chỉ dẫn tham khảo</small><a download={'Chi-dan-'+d+'.png'} className="source" href={qr}>Tải ảnh QR</a></div>}</div>:<>
 <Filter hint="Tên khoa, phòng hoặc dịch vụ…" value={q} onChange={setQ}/><div className="grid">{found.map(x=><button className="item" key={x.id} onClick={()=>open(x.id)}><MapPin/><span><b>{x.title}</b><small>{x.where}</small></span><ChevronRight/></button>)}</div>{!found.length&&<p>Chưa có điểm này. <a href="tel:02866796256">Gọi CSKH để xác nhận</a></p>}</>}
 </>
}
export function Booking({app}){
 const [id,set]=useState('general'),[date,day]=useState(''),[qr,pic]=useState('')
 const vac=id==='vaccine', dept=app.data.places.find(x=>x.id===id).title
 const today=new Date(Date.now()+7*3600000)
 return <><h2>Đặt lịch khám</h2><p>Chuẩn bị thông tin tại đây, rồi xác nhận trên kênh đặt hẹn.</p>
 <section className="paper"><div className="fields"><label>Dịch vụ quan tâm<select value={id} onChange={e=>{set(e.target.value);pic('')}}>{app.data.places.filter(x=>!['pediWard','pharmacy','imaging','lab'].includes(x.id)).map(x=><option key={x.id} value={x.id}>{x.title}</option>)}</select></label><label>Ngày dự kiến<input type="date" value={date} min={today.toISOString().slice(0,10)} onChange={e=>day(e.target.value)}/></label></div>
 <Board app={app} booking dept={id} date={date}/><div className="notice">{dept}{date?' · '+date.split('-').reverse().join('/'):''}<br/>Đây là dự định cá nhân, chưa giữ chỗ. Lịch trống và dịch vụ do nơi tiếp nhận xác nhận. Thông tin ở đây không tự chuyển sang YouMed.</div>
 <div className="wrap"><Action item={vac?['Gọi đặt tiêm · 028 3754 1785','tel:02837541785']:['Đến YouMed đặt khám',youmed]}/>{!vac&&<button className="outline" onClick={async()=>pic(await QRCode.toDataURL(youmed,{width:244,margin:1}))}>QR mở YouMed</button>}<button className="outline" onClick={()=>app.ask('Tôi đã đặt lịch')}>Đã có lịch hẹn</button></div>{qr&&<div className="qr"><img src={qr} width="190"/><small>QR dẫn đến kênh đặt khám, không phải phiếu hẹn.</small></div>}</section>
 <Reminder dept={dept} date={date}/><BookingDemo dept={dept} date={date} today={today.toISOString().slice(0,10)} app={app}/><Checklist flow={vac?'vaccine':'book'} app={app}/></>
}
export function Journey({app}){
 const [flow,set]=useState(app.currentFlow||'first')
 return <><h2>Hành trình khám</h2><p>Chọn thủ tục và đánh dấu việc đã làm. Tiến độ chỉ giữ trong lần mở này.</p><select aria-label="Chọn hành trình" value={flow} onChange={e=>set(e.target.value)}>{Object.entries(app.data.flows).map(([k,[t,v]])=><option key={k} value={k}>{t} · {app.progress[k]?.length||0}/{v.length} bước</option>)}</select><section className="paper"><Checklist flow={flow} app={app}/><div className="wrap"><button className="solid" onClick={()=>app.go('directory')}>Tìm khoa, phòng <ArrowRight size={16}/></button><button className="outline" onClick={()=>app.go('booking')}>Đặt lịch</button><button className="outline" onClick={()=>app.mark(flow,-1)}>Làm lại</button></div></section><small>Danh sách tham khảo cho người bệnh. Luôn làm theo hướng dẫn tại viện.</small></>
}
export function Library({app}){
 const [q,setQ]=useState('')
 const [ranked,result]=useState(null)
 const [busy,wait]=useState(false)
 const docs=ranked?.docs||app.data.docs.filter(r=>fold(r.title+' '+r.body+' '+r.kind).includes(fold(q)))
 return <><h2>Tra cứu tài liệu</h2>{app.data.role!=='guest'&&<Password app={app}/>}<Evidence app={app}/><p>Đối chiếu nguồn và thời hạn của từng tài liệu. Các bản tham khảo không thay thế quy trình đã ban hành.</p><form onSubmit={async e=>{e.preventDefault();if(!q.trim())return;wait(true);try{result(await api('search',{q}))}catch{result({docs:[],error:true})}finally{wait(false)}}}>
 <Filter value={q} onChange={v=>{setQ(v.slice(0,400));result(null)}} hint="Tìm theo tên, nội dung, biểu mẫu…"/>
 <div className="wrap"><button className="solid" disabled={busy||!q.trim()}>{busy?'Đang tra cứu…':'Tìm theo ý nghĩa'}</button><button className="outline" type="button" onClick={()=>{setQ('');result(null)}}>Xóa bộ lọc</button></div></form>
 {ranked&&<small>{ranked.error?'Không thể tìm kiếm. Thử đăng nhập lại.':ranked.semantic?'Kết quả gợi ý · MiniLM cục bộ và từ khóa':'Chế độ tìm từ khóa'}</small>}{docs.map(doc=><Doc doc={doc} key={doc.id}/>)}{!docs.length&&<p>Chưa có tài liệu phù hợp.</p>}</>
}
export function Login({app}){
 const [err,error]=useState(''),[mode,select]=useState('staff')
 async function submit(e){e.preventDefault();try{const a=await api('login',Object.fromEntries(new FormData(e.target)));await app.reset();app.go(a.role==='admin'?'admin':'library')}catch(x){error(x.message)}}
 return <form className="paper login" onSubmit={submit}><KeyRound size={32} color="#008577"/><h2>Đăng nhập nội bộ</h2><p>Chỉ dùng tài khoản của bản cục bộ này.</p><label>Tài khoản<select name={mode==="custom"?"type":"name"} onChange={e=>select(e.target.value)}><option value="staff">Nhân viên</option><option value="admin">Quản trị viên</option><option value="custom">Tài khoản khoa</option></select></label>{mode==='custom'&&<label>Tên đăng nhập<input required name="name" autoComplete="username"/></label>}<label>Mật khẩu<input type="password" required autoComplete="current-password" name="pw"/></label><button className="solid">Đăng nhập <ArrowRight size={17}/></button>{err&&<p role="alert">{err}</p>}<small>Bản cục bộ · Tài khoản ban đầu nằm trong TAI-KHOAN.cmd trên máy chủ.</small></form>
}
const empty={title:'',body:'',src:'',level:'staff',state:'draft',kind:'Quy trình',expires:''}
const names={published:'Đã duyệt',draft:'Bản nháp',archived:'Lưu trữ'}
export function Admin({app}){
 const [state,update]=useState(null),[doc,edit]=useState(null),[msg,say]=useState(''),[q,setQ]=useState(''),[hist,setHist]=useState([])
 const refresh=()=>api('admin').then(update).catch(e=>say(e.message))
 React.useEffect(()=>{refresh()},[])
 if(!state)return <p>{msg||'Đang tải…'}</p>
 const field=k=>({value:doc[k],onChange:e=>edit({...doc,[k]:e.target.value})})
 async function job(path,data){
 try{const r=await api(path,data);say(r.name?'Đã tạo '+r.name:r.count?'Đã nhập '+r.count+' bản nháp.':'Đã lưu thay đổi.');edit(null);setHist([]);await refresh();app.reload()}
 catch(e){say(e.message)}}
 const total=state.stats.filter(x=>x.kind!=='vote').reduce((n,r)=>n+r.n,0)
 const votes=state.stats.find(x=>x.kind==='vote')
 return <><h2>Quản trị</h2><p>Chỉ nhập thông tin không định danh. Kiểm tra nguồn trước khi duyệt.</p>
 {msg&&<div className="notice" role="status">{msg}</div>}
 {doc?<form className="paper fieldsform" onSubmit={e=>{e.preventDefault();job('save',doc)}}><h3>{doc.id?'Cập nhật tài liệu':'Tài liệu mới'}</h3>
 <label>Loại nội dung<select {...field('kind')}>{['Quy trình','Biểu mẫu','Thông báo','Dịch vụ','Lịch khám','Bảng giá','Hướng dẫn tham khảo','Danh bạ','Tham khảo công khai'].map(t=><option key={t}>{t}</option>)}<optgroup label="Hành trình · mỗi bước một dòng">{Object.entries(app.data.flows).map(([key,[title]])=><option key={key} value={'flow:'+key}>{title}</option>)}</optgroup><optgroup label="Cập nhật vị trí công khai">{app.data.places.map(p=><option key={p.id} value={'place:'+p.id}>{p.title}</option>)}</optgroup></select></label>
 <label>{doc.kind.startsWith('place:')?'Vị trí mới (cổng, khu, lầu, phòng)':'Tiêu đề'}<input required maxLength="240" {...field('title')}/></label>
 <label>Nội dung<textarea required rows={7} maxLength="6000" {...field('body')}/></label>
 <label>Nguồn hoặc liên kết HTTPS<input required {...field('src')}/></label>
 <div className="fields"><label>Phạm vi<select {...field('level')}><option value="staff">Nội bộ dùng chung</option><option value="public">Công khai</option><optgroup label="Chỉ một nhóm">{app.data.places.map(p=><option key={p.id} value={'team:'+p.id}>{p.title}</option>)}</optgroup></select></label><label>Ngày hết hạn<input type="date" required={doc.kind.startsWith('place:')} {...field('expires')}/></label><label>Trạng thái<select {...field('state')}>{Object.entries(names).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label></div>
 <div className="wrap"><button className="solid"><Save size={16}/>Lưu phiên bản</button><button type="button" className="outline" onClick={()=>{edit(null);setHist([])}}>Quay lại</button>
 {doc.id&&<button type="button" className="outline" onClick={async()=>{const h=await api('history/'+doc.id);setHist(h);say(h.length?'Chọn bản cũ để xem lại.':'Chưa có phiên bản cũ.')}}><History size={16}/>Lịch sử</button>}</div>
 {hist.map(r=><Doc key={r.version} doc={r}/>)}</form>:<>
 <Members app={app}/><FeedAdmin app={app}/><AIConfig app={app}/><Insights stats={state.stats} app={app}/>{state.docs.some(r=>r.expires&&r.state==='published'&&new Date(r.expires+'T23:59:59')<new Date(Date.now()+7*86400000))&&<div className="notice">Có tài liệu đã hết hạn hoặc sẽ hết hạn trong 7 ngày. Hãy kiểm tra từng ngày hiệu lực.</div>}<div className="stats">{[[total,'Lượt hỏi'],[state.docs.length,'Tài liệu'],[state.stats.find(x=>x.kind==='unknown')?.n||0,'Chưa rõ'],[(votes?.likes||0)+'/'+(votes?.n||0),'Hữu ích']].map(([n,l])=><div key={l}><strong>{n}</strong><small>{l}</small></div>)}</div>
 <div className="wrap"><button className="solid" onClick={()=>{edit(empty);say('')}}><Plus size={16}/>Thêm mới</button><label className="outline"><Upload size={16}/>Nhập tệp<input type="file" hidden accept=".txt,.docx,.pdf,.xlsx" onChange={e=>{if(e.target.files[0]){let data=new FormData();data.append('file',e.target.files[0]);job('import',data);e.target.value=''}}}/></label><a href="/api/report" className="outline"><Download size={16}/>Excel</a><button className="outline" onClick={()=>job('backup',{})}>Sao lưu</button><button className="outline" onClick={()=>window.print()}>In / PDF</button></div>
 <small>PDF có chữ, DOCX, TXT hoặc XLSX (cột title, body) · Tối đa 6 MB</small>
 <details className="doc"><summary>Phân bố lượt hỏi & nhật ký quản trị<ChevronRight size={16}/></summary>{state.stats.map(x=><p key={x.kind}>{x.kind} · {x.n}</p>)}{state.popular.map(x=><p key={x.dept}>{app.data.places.find(p=>p.id===x.dept)?.title} · {x.n}</p>)}{state.logs.map((x,i)=><small key={i}>{x.ts} · {x.actor} · {x.action} {x.item}</small>)}</details>
 <Filter value={q} onChange={setQ} hint="Tìm tài liệu để chỉnh sửa…"/>{state.docs.filter(r=>fold(r.title+r.kind).includes(fold(q))).map(r=><button key={r.id} className="item wide" onClick={()=>{say('');edit(r);document.querySelector('main').scrollTop=0}}><FileText/><span><b>{r.title}</b><small>{r.level==='public'?'Công khai':r.level==='staff'?'Nội bộ':app.data.places.find(p=>'team:'+p.id===r.level)?.title} · {names[r.state]} · v{r.version} {r.expires&&' · Hạn '+r.expires}</small></span><ChevronRight/></button>)}</>}</>
}
