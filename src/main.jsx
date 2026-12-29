import React,{useState,useRef,useEffect,useLayoutEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {MessagesSquare,CalendarDays,MapPinned,MapPin,Phone,ClipboardList,PanelLeft,Hospital,LogOut,ArrowUp,ArrowUpRight,ChevronRight,Plus,Volume2,AudioLines,Mic,ShieldCheck,Stethoscope,BookOpen,SlidersHorizontal,ArrowRight,Menu,X,IdCard,Box,Type,RotateCcw,HeartPulse} from 'lucide-react'
import {api} from './common'
import {ChatQueue,isPending} from './chatQueue.mjs'
import {openSelection,takeSelection,navigationQuestion} from './chatNavigation.mjs'
import {ChatTranscript} from './chatTranscript'
import {Directory,Booking,Journey,Library,Admin,Login} from './pages'
import {Board} from './board'
import {Model} from './model'
import {AiCenter} from './claude'
import './styles.css'
import './full.css'
const kiosk=new URLSearchParams(location.search).get('kiosk')==='1'
const initialSelection=takeSelection(location,history)
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{})
const nav=[['chat','Trò chuyện',MessagesSquare],['booking','Đặt lịch khám',CalendarDays],['directory','Tìm khoa, phòng',MapPin],['journey','Hành trình khám',ClipboardList],['map','Mô hình 3D',Box],['board','Lịch và dịch vụ',Hospital]]
const cards=[['booking','Đặt lịch khám','Hẹn khám qua YouMed',CalendarDays,'mint'],['directory','Tìm khoa, phòng','Tra cứu vị trí và lối vào',MapPin,'blue'],['journey','Quy trình khám','Theo dõi từng bước',ClipboardList,'orange'],['bh','Khám BHYT','Giấy tờ và thủ tục',IdCard,'purple']]
function App(){
 const [data,set]=useState(null),[page,to]=useState(()=>new URLSearchParams(location.search).get('view')==='map'?'map':'chat'),[messages,history]=useState([]),[q,write]=useState(''),[menu,show]=useState(false),[large,size]=useState(false),[progress,save]=useState({}),[err,warn]=useState(''),[listening,listen]=useState(false)
 const [queue]=useState(()=>new ChatQueue((body,signal)=>api('chat',{...body,q:navigationQuestion(body.q,body.ctx)},signal),history))
 const [graph,changeGraph]=useState(null)
 const [selection,selectRoute]=useState(initialSelection)
 const [booking,updateBooking]=useState(null)
 const main=useRef(),mic=useRef(),input=useRef(),follow=useRef(true)
 async function reload(){
   const info=await api('home')
   if(kiosk&&info.role!=='guest'){warn('Đăng xuất tài khoản nội bộ trước khi mở chế độ kiosk.');return}
   set(info)
 }
 useEffect(()=>{
   if(!kiosk)return
   size(true)
   let timer
   const resetIdle=()=>{clearTimeout(timer);timer=setTimeout(()=>window.location.reload(),120000)}
   const events=['pointerdown','keydown','wheel','touchstart']
   events.forEach(t=>window.addEventListener(t,resetIdle,{passive:true}));resetIdle()
   return ()=>{events.forEach(t=>window.removeEventListener(t,resetIdle));clearTimeout(timer)}
 },[])
 useEffect(()=>{reload().catch(e=>warn(e.message))},[])
 useLayoutEffect(()=>{
   follow.current=true
   if(main.current)main.current.scrollTop=0
 },[page,!!data])
 useLayoutEffect(()=>{
   if(page!=='chat'||!main.current)return
   if(!messages.length)main.current.scrollTop=0
   else if(follow.current)main.current.querySelector('.messages > section:last-child')?.scrollIntoView({block:'start'})
 },[page,messages])
 function trackScroll(e){
   const el=e.currentTarget
   follow.current=el.scrollHeight-el.scrollTop-el.clientHeight<56
 }
 function go(id,requested){
   if(id==='map'){
     selectRoute(openSelection(requested,messages.at(-1)?.r))
   }
   show(false);to(id);window.speechSynthesis?.cancel();mic.current?.abort();warn('')
 }
 function clear(){queue.clear();selectRoute(null);changeGraph(null);updateBooking(null);save({});write('');go('chat')}
 async function reset(){clear();await reload()}
 function ask(text){
   if(!text?.trim())return
   follow.current=true
   go('chat')
   queue.enqueue(text,progress)
 }
 function submit(e){
   e.preventDefault()
   const text=input.current.value
   if(!text.trim())return
   ask(text)
   write('')
   input.current.focus({preventScroll:true})
 }
 function voice(){
   if(listening)return mic.current.stop()
   let Speech=window.SpeechRecognition||window.webkitSpeechRecognition
   if(!Speech)return warn('Trình duyệt chưa hỗ trợ nhận giọng nói tiếng Việt. Hãy dùng bàn phím.')
   if(!confirm('Trình duyệt có thể gửi âm thanh đến dịch vụ nhận giọng nói. Tránh đọc thông tin cá nhân. Bật micro?'))return
   const m=mic.current=new Speech();m.lang='vi-VN';m.onresult=e=>write(e.results[0][0].transcript.slice(0,400));m.onend=()=>listen(false);m.onerror=()=>warn('Chưa thể nhận giọng nói. Kiểm tra quyền micro hoặc nhập bằng bàn phím.');m.start();listen(true)
 }
 useEffect(()=>{
   if(!data||data.role==='guest')return
   let active=true
   async function check(){
    if(!active)return
    try{const r=await api('session');if(active&&(r.identity!==data.identity||r.department!==data.department||r.role!==data.role))window.location.reload()}
    catch{if(active)window.location.reload()}
   }
   let h=setInterval(check,12000)
   window.addEventListener('focus',check)
   return ()=>{active=false;clearInterval(h);window.removeEventListener('focus',check)}
 },[data])
 if(!data)return <p>{err||'Đang mở trợ lý…'}</p>
 const role=data.role,guest=role==='guest',empty=!messages.length
 const olderChat=!data.verifiedChat&&['127.0.0.1','localhost'].includes(location.hostname)&&['8765','8766','8767'].includes(location.port)
 const mark=(k,i)=>save(old=>{let now=old[k]||[];return {...old,[k]:i<0?[]:now.includes(i)?now.filter(n=>n!==i):[...now,i]}})
 const pending=messages.filter(isPending).length
 const app={graph,changeGraph,selection,booking,updateBooking,data,go,ask,reset,reload,mark,progress,currentFlow:messages.findLast(m=>m.r)?.r.flow}
 const pages={directory:Directory,booking:Booking,journey:Journey,login:Login,map:Model,board:Board,library:Library,admin:role==='admin'?Admin:Login,ai:AiCenter}
 const Page=pages[page]
 const all=[...nav,...(!guest?[['library','Tài liệu',BookOpen]]:[]),...(guest&&data.docs.length?[['library','Tài liệu công khai',BookOpen]]:[]),...(role==='admin'?[['ai','Kiểm chứng AI',ShieldCheck]]:[])]
 return <div className={'layout '+(large?'large ':'')+(menu?'menu':'')}>
 {menu&&<button aria-label="Đóng" className="veil" onClick={()=>show(false)}/>}
 <aside><div className="brand"><img src="/logo.svg"/><div>Bình Tân <em>AI</em><small>Trợ lý bệnh viện</small></div></div>
 <button className="new" onClick={clear}><Plus size={20}/>Cuộc trò chuyện mới</button>
 <strong className="caption">DỊCH VỤ</strong><nav>{all.map(([id,t,I])=><button key={id} onClick={()=>go(id)} className={id===page?'selected':''}><I/>{t}</button>)}</nav>
 <div className="spacer"/>
 <section className="support"><div className="row"><Phone size={17}/>Chăm sóc khách hàng</div><a href="tel:02866796256">028 6679 6256</a><small>809 Hương Lộ 2, P. Bình Trị Đông, TP.HCM</small></section>
 <button className="mobile employee" onClick={()=>size(!large)}><Type/>Cỡ chữ {large?"chuẩn":"lớn"}</button> {kiosk?<small>Chế độ kiosk · Tự làm mới sau 2 phút không tương tác.</small>:<button className="employee" onClick={async()=>{if(!guest){await api('logout',{});await reset()}else go('login')}}>{guest?<Stethoscope/>:<LogOut/>}{guest?'Nhân viên':'Đăng xuất'}<ChevronRight size={15}/></button>}
 </aside>
 <div className="view"><header><button className="mobile" title="Mở menu" onClick={()=>show(true)}><Menu/></button><div className="connection"><img src="/logo.svg" width="30" className="mobile"/><span><b>Bệnh viện Đa khoa Bình Tân</b><small>Trợ lý hướng dẫn</small></span></div><span className="badge">{kiosk?'Kiosk · Thử nghiệm':'Bản thử nghiệm'}</span><div className="spacer"/><button title="Cỡ chữ" className="fontbtn" onClick={()=>size(!large)}>A{large?'−':'+'}</button><button title="Cuộc trò chuyện mới" className="mobile" onClick={clear}><RotateCcw size={20}/></button>
 <a className="urgent" href="tel:02837541784"><HeartPulse size={17}/>Cấp cứu</a></header>
 {page!=='chat'&&<div className="back"><button onClick={()=>go('chat')}>← Trở về trò chuyện</button></div>}
 <main ref={main} onScroll={trackScroll} className={page==='chat'&&empty?'welcome':''}>
 {Page?<div className={'content '+page}><Page app={app}/></div>:empty?
 <div className="intro">
 <div className="hero"><div><div className="eyebrow"><span/>Xin chào bạn!</div><h1>Mình có thể giúp gì<br/>cho bạn hôm nay?</h1></div><img alt="" src="/hospital.svg"/></div>
 <div className="grid cards">{cards.map(([id,t,s,I,color])=><button key={id} className="card" onClick={()=>id==='bh'?ask('Khám BHYT cần giấy tờ gì?'):go(id)}><i className={color}><I/></i><span><b>{t}</b><small>{s}</small></span><ChevronRight size={18}/></button>)}</div>
 <div className="wrap samples">{['Từ cổng phía tây đến Khoa Khám bệnh','Khám Nhi ở đâu?','Tôi đã đặt lịch','Giờ khám bệnh'].map(a=><button className="chip" key={a} onClick={()=>ask(a)}>{a}<ArrowUpRight size={15}/></button>)}</div></div>:
 <ChatTranscript messages={messages} app={app} queue={queue}/>}
 </main>
 {err&&<div className="notice" role="alert">{err}</div>}
 {page==='chat'&&olderChat&&<div role="status" className="notice">Phiên cũ chỉ ghi nhận lỗi. <a href={'http://127.0.0.1:8768/'+(kiosk?'?kiosk=1':'')}>Mở bản có Rattle tự sửa và chặn</a></div>}
 {page==='chat'&&<footer>
 <form className="compose" onSubmit={submit}>
   <input value={q} ref={input} onChange={e=>write(e.target.value)} aria-label="Câu hỏi"
     placeholder={listening?'Đang nghe…':pending?'Nhập câu hỏi tiếp theo…':'Nhập câu hỏi của bạn…'} maxLength={400} autoComplete="off"/>
   <button title="Nhập bằng giọng nói" type="button" className={listening?'record':''} onClick={voice}><Mic size={21}/></button>
   <button title="Gửi câu hỏi" type="submit" className="send" disabled={!q.trim()}><ArrowUp size={23}/></button>
 </form>
 <div className="privacy"><ShieldCheck size={14}/>Chỉ hỗ trợ hành chính. Vui lòng không nhập thông tin cá nhân.</div></footer>}
 </div></div>
}
createRoot(document.getElementById('root')).render(<App/>)
