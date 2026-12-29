import React,{useEffect,useState} from 'react'
import {CalendarPlus,Download,UserPlus,ShieldCheck,BookOpen,FileText,MessagesSquare,CircleCheck,KeyRound,AudioLines,Activity} from 'lucide-react'
import {Source,api} from './common'
import {makeCalendar} from './calendar.mjs'
export function download(content,name,mime='text/plain;charset=utf-8'){
 const url=URL.createObjectURL(new Blob([content],{type:mime}))
 const el=document.createElement('a');el.href=url;el.download=name;el.click()
 setTimeout(()=>URL.revokeObjectURL(url),30000)
}
export function Reminder({dept,date}){
 const [time,setTime]=useState('08:00'),[alarm,change]=useState(60),[msg,status]=useState('')
 function run(){
  try{
   if(!date)throw Error('Chọn ngày dự kiến ở đầu trang.')
   if(!(new Date(date+'T'+time+':00+07:00').getTime()>Date.now()))throw Error('Chọn thời điểm trong tương lai theo giờ Việt Nam.')
   const cal=makeCalendar({day:date,time,alarm,title:'Chuẩn bị đi khám · '+dept,uid:crypto.randomUUID(),description:'Chỉ nhắc việc cá nhân. Kiểm tra xác nhận của nơi đặt lịch trước khi đi.'})
   download(cal,'Nhac-lich-'+date+'.ics','text/calendar;charset=utf-8')
   status('Mở tệp .ics trong ứng dụng lịch để lưu và bật thông báo.')
  }catch(e){status(e.message)}
 }
 return <details className="doc"><summary><b>Nhắc lịch cá nhân</b><CalendarPlus size={19}/></summary>
 <p>Chọn ngày ở đầu trang, sau đó nhập giờ theo lịch đã xác nhận. Tệp lịch không tạo hoặc thay đổi lịch khám tại viện.</p>
 <div className="fields"><label>Giờ Việt Nam<input type="time" value={time} onChange={e=>setTime(e.target.value)}/></label><label>Nhắc trước<select value={alarm} onChange={e=>change(+e.target.value)}>{[15,30,60,120,1440].map(v=><option key={v} value={v}>{v<60?v+' phút':v/60+' giờ'}</option>)}</select></label></div>
 <button className="solid" onClick={run}><Download size={17}/>Tải lời nhắc .ics</button><small role="status">{msg}</small></details>
}
export function Evidence({app,term=''}){
 const [q,query]=useState(term),[state,set]=useState(null),[busy,pending]=useState(false)
 async function submit(e){
   e.preventDefault();pending(true);set(null)
   try{set(await api('evidence',{q}))}catch(e){set({err:e.message})}finally{pending(false)}
 }
 return <div className="paper rag"><div className="row"><h3>Hỏi tài liệu</h3><span className="local">AI trên máy</span></div>
 <small>MiniLM tìm tài liệu. Qwen chọn câu nguyên văn từ các nguồn bạn có quyền đọc. Kiểm tra lại ngữ cảnh trước khi áp dụng.</small>
 {app.data.ai?<form onSubmit={submit}><textarea value={q} onChange={e=>query(e.target.value)} rows="2" maxLength="400" placeholder="Ví dụ, tiếp nhận BHYT bằng căn cước cần gì?"/><button disabled={busy||!q.trim()} className="solid"><BookOpen size={16}/>{busy?'Đang đọc trên CPU…':'Tìm đoạn trả lời'}</button></form>:<small>Mô hình Qwen đang tắt hoặc chưa được cài đặt.</small>}
 {state&&<div role="status">{state.err?<p>{state.err}</p>:<>
  <small>{state.engine}</small>{!state.evidence.length&&<p>Chưa tìm được trích đoạn đủ liên quan. Thử tìm theo từ khóa bên dưới hoặc hỏi bộ phận phụ trách.</p>}
  {state.evidence.map((r,n)=><blockquote key={n}>{r.text}<small>{r.title} · v{r.version}</small><Source url={r.source}/></blockquote>)}
 </>}</div>}</div>
}
export function Members({app}){
 const [list,update]=useState([]),[msg,note]=useState(''),[newpw,issue]=useState('')
 const fetchAll=()=>api('members').then(update).catch(e=>note(e.message))
 useEffect(()=>{fetchAll()},[])
 const act=async(name,dept,action)=>{
  if(action!=='create'&&!confirm('Cập nhật tài khoản '+name+' và kết thúc các phiên hiện có?'))return
  try{let res=await api('members',{name,dept,action});issue(res.password||'');note('Đã cập nhật '+name);fetchAll()}catch(e){note(e.message);issue('')}
 }
 const opts=app.data.places.map(x=><option key={x.id} value={x.id}>{x.title}</option>)
 return <details className="doc" onToggle={e=>{if(!e.target.open)issue('')}}><summary><b>Tài khoản và phân quyền theo khoa</b><ShieldCheck size={19}/></summary>
 <p>Tài khoản mới chỉ xem tài liệu dùng chung và tài liệu của nhóm được giao. Khi chuyển nhóm hoặc khóa, hệ thống thu hồi phiên.</p>
 <form className="fieldsform" onSubmit={e=>{e.preventDefault();let f=new FormData(e.target);act(f.get('name'),f.get('dept'),'create')}}>
 <div className="fields"><label>Tên đăng nhập<input required name="name" minLength="3" maxLength="40" placeholder="vd. nv-kham-01"/></label><label>Nhóm phụ trách<select name="dept">{opts}</select></label></div>
 <button className="solid"><UserPlus size={16}/>Tạo tài khoản khoa</button></form>
 <p role="status">{msg}</p>{newpw&&<div className="notice">Mật khẩu chỉ hiển thị lần này<br/><code>{newpw}</code> <button className="source" onClick={()=>issue('')}>Ẩn mật khẩu</button></div>}
 {list.filter(x=>!['staff','admin'].includes(x.name)).map(m=><div className="member" key={m.name}><h4>{m.name} · {m.active?'Đang dùng':'Đã khóa'}</h4><select aria-label={'Nhóm '+m.name} value={m.dept} onChange={e=>act(m.name,e.target.value,'move')}>{opts}</select>
 <div className="wrap"><button className="outline" onClick={()=>act(m.name,m.dept,m.active?'disable':'enable')}>{m.active?'Khóa':'Mở khóa'}</button><button className="outline" onClick={()=>act(m.name,m.dept,'reset')}>Cấp lại mật khẩu</button></div></div>)}
 </details>
}
export function Password({app}){
 const [msg,set]=useState('')
 async function submit(e){e.preventDefault();try{await api('password',Object.fromEntries(new FormData(e.target)));await app.reset()}catch(e){set(e.message)}}
 return <details className="doc"><summary><b>Tài khoản · {app.data.identity}</b><KeyRound size={16}/></summary><form className="fieldsform" onSubmit={submit}><p>Đổi mật khẩu sẽ đăng xuất trên các phiên của tài khoản. Tệp khởi tạo không chứa mật khẩu mới.</p>
 <div className="fields"><label>Mật khẩu hiện tại<input type="password" autoComplete="current-password" name="current" required/></label><label>Mật khẩu mới<input type="password" name="new" minLength="12" maxLength="128" required autoComplete="new-password"/></label></div><button className="outline">Đổi mật khẩu và đăng xuất</button>{msg&&<p>{msg}</p>}</form></details>
}
export function AIConfig({app}){
 const [msg,note]=useState('')
 async function toggle(){try{const r=await api('ai-preference',{enabled:!app.data.ai});await app.reload();note(r.enabled?'Đã bật Qwen cục bộ.':'Qwen đang tắt hoặc thiếu tệp mô hình.')}catch(e){note(e.message)}}
 return <details className="doc"><summary><b>Cấu hình AI và kết nối</b><Activity size={18}/></summary><p>Qwen2.5 1.5B · {app.data.ai?'Đang bật':'Đang tắt'}</p>
 <button className="outline" onClick={toggle}>{app.data.ai?'Tắt Qwen':'Bật Qwen'}</button><small role="status">{msg}</small>
 <p>Truy xuất bằng MiniLM và từ khóa chạy độc lập. Qwen chỉ nhận các đoạn đã qua kiểm tra quyền, không điều khiển đặt hẹn.</p>
 <p>YouMed · Mở trang ngoài<br/>HIS / LIS / PACS / Zalo · Chưa kết nối</p></details>
}
export function Insights({stats,app}){
 const [days,range]=useState('30'),[rows,load]=useState([])
 useEffect(()=>{api('insights?days='+days).then(load).catch(()=>load([]))},[days,stats])
 let m=Math.max(1,...rows.map(x=>x.n))
 const labels={place:'Chỉ đường',book:'Đặt khám',insurance:'BHYT',steps:'Thủ tục',booked:'Tra lịch hẹn',emergency:'Cấp cứu',unknown:'Chưa nhận diện',clinical:'Chuyển tư vấn',cost:'Chi phí',contact:'Liên hệ',hours:'Giờ khám',denied:'Yêu cầu nội bộ',greet:'Lời chào',staff:'Nghiệp vụ'}
 return <details className="doc"><summary><b>Xu hướng câu hỏi</b><Activity size={19}/></summary><div className="wrap">{[['1','Hôm nay'],['7','7 ngày'],['30','30 ngày'],['365','12 tháng']].map(([k,n])=><button key={k} onClick={()=>range(k)} className={'chip '+(days===k?'active':'')}>{n}</button>)}</div>
 {!rows.length&&<p>Chưa có lượt hỏi trong khoảng này.</p>}
 {rows.map(x=><div className="trend" key={x.kind}><span>{labels[x.kind]||x.kind}</span><progress value={x.n} max={m}/><b>{x.n}</b></div>)}
 <small>Chỉ lưu số lượt theo nhóm, không ghi nội dung chat. Số liệu có thể gồm lượt thử.</small></details>
}
