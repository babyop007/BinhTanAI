import {Listings} from './board'
import {download,Evidence} from './extras'
import {replyView} from './replyView.mjs'
import {selectionFor} from './chatNavigation.mjs'
import {RouteView,RouteButton,OlderMap} from './routeView'
import React,{useState} from 'react'
import {ArrowUpRight, ChevronRight, BookOpen, Check, ClipboardList, Phone, MapPin, ExternalLink, Volume2, Square, ThumbsUp, ThumbsDown, CornerDownRight, Copy, ScanLine} from 'lucide-react'
export async function api(path,data,signal){
 const credentials=new URLSearchParams(location.search).get('kiosk')==='1'?'omit':'same-origin'
 const options={credentials,signal}
 if(data!==undefined){
   options.method='POST'
   options.headers=data instanceof FormData?{'X-BT':'1'}:{'X-BT':'1','Content-Type':'application/json'}
   options.body=data instanceof FormData?data:JSON.stringify(data)
 }
 const resp=await fetch('/api/'+path,options)
 const body=await resp.json()
 if(!resp.ok) throw new Error(typeof body.detail==='string'?body.detail:'Kiểm tra dữ liệu rồi thử lại.')
 return body
}
export const fold=s=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d')
export function Source({url}){
 if(!url)return null
 if(!/^https:\/\//i.test(url))return <small>Nguồn · {url}</small>
 try{return <a className="source" href={url} target="_blank" rel="noopener noreferrer"><BookOpen size={14}/>Nguồn · {new URL(url).hostname.replace('www.','')}<ArrowUpRight size={13}/></a>}catch{return null}
}
export function Doc({doc}){return <details className="doc"><summary><div><small>{doc.kind} · v{doc.version}</small><h4>{doc.title}</h4></div><ChevronRight size={17}/></summary><p>{doc.body}</p><button className="chip" onClick={()=>download([doc.title,doc.body,doc.src].join('\n\n'),'Tai-lieu-'+doc.id+'-v'+doc.version+'.txt')}>Tải bản văn bản</button><Source url={doc.src}/><small>Cập nhật {doc.updated.slice(0,10)} {doc.expires&&' · Hạn '+doc.expires}</small></details>}
export function Action({item:[t,url],go}){
 if(url.startsWith('@'))return <button className="outline" onClick={()=>go(url.slice(1))}>{t}<ChevronRight size={16}/></button>
 return <a className="solid" href={url} target={url.startsWith('tel:')?'_self':'_blank'} rel="noreferrer noopener">{url.startsWith('tel:')?<Phone size={16}/>:<ExternalLink size={16}/>}{t}</a>
}
export function Checklist({flow,app}){
 const [title,steps]=app.data.flows[flow],done=app.progress[flow]||[]
 return <div className="checklist"><div className="row"><h4>{title}</h4><small>{done.length}/{steps.length} bước</small></div><progress max={steps.length} value={done.length}/>
 {steps.map((s,i)=><label key={s}><input type="checkbox" checked={done.includes(i)} onChange={()=>app.mark(flow,i)}/><span>{s}</span></label>)}
  {done.length===steps.length?<b>Đã đánh dấu đủ các bước</b>:<small>Tiếp theo · Bước {steps.findIndex((s,i)=>!done.includes(i))+1}</small>}</div>
}
export function Reply({r:reply,app,query,active=false}){
 const r=replyView(reply)
 const trip=r.ctx?.trip
 const selection=selectionFor(r)
 const openTrip=()=>app.go('map',selection)
 const oldMap=r.route&&(!r.route.atlas||['partial','indoor_unknown'].includes(r.route.reason))
 const showRoute=active&&r.route?.atlas&&!oldMap
 const [vote,setVote]=useState(null),[reading,setReading]=useState(false),[copied,setCopied]=useState(false)
 function speak(){
   speechSynthesis.cancel()
   if(!reading){const u=new SpeechSynthesisUtterance([r.title,r.where,r.text].filter(Boolean).join('. '));u.lang='vi-VN';u.onend=()=>setReading(false);u.onerror=()=>setReading(false);speechSynthesis.speak(u)}
   setReading(!reading)
 }
 return <article className={'reply '+r.intent}><div className="botline"><img src="/logo.svg" width="24"/>Bình Tân AI</div>
 <h3>{r.title}</h3>{r.where&&<div className="where"><MapPin size={18}/>{r.where}</div>}
 {oldMap?<OlderMap selection={selection}/>:showRoute?<RouteView route={r.route} expand={openTrip}/>:<p>{r.text}</p>}
 {!oldMap&&!showRoute&&(trip||(['place','guide'].includes(r.intent)&&r.ctx?.dept))&&
   <RouteButton onClick={openTrip}>{trip?'Xem đường đi 3D':'Chỉ đường 3D từ vị trí của tôi'}</RouteButton>}
 {r.flow&&<Checklist flow={r.flow} app={app}/>}
 {r.feed&&<Listings rows={r.feed} app={app}/>}
 {r.docs?.map(x=><Doc key={x.id} doc={x}/>)}
 <div className="wrap">{r.actions?.map(a=><Action key={a[0]} item={a} go={app.go}/>)}</div>
  {query&&app.data.ai&&!['private','clinical','emergency','denied','greet'].includes(r.intent)&&<details className="asksource"><summary>Đối chiếu với tài liệu bằng AI</summary><Evidence app={app} term={query}/></details>}
 <div className="row tools"><Source url={r.source}/><span className="spacer"/>
 {'speechSynthesis' in window&&<button title="Đọc nội dung" onClick={speak}>{reading?<Square/>:<Volume2/>}</button>}
 <button title="Sao chép" onClick={async()=>{await navigator.clipboard.writeText([r.title,r.where,r.text,r.source].filter(Boolean).join('\n'));setCopied(true)}}>{copied?<Check/>:<Copy/>}</button>
 {vote===null?[true,false].map(yes=><button title={yes?'Hữu ích':'Chưa hữu ích'} key={String(yes)} onClick={async()=>{await api('rate',{yes});setVote(yes)}}>{yes?<ThumbsUp/>:<ThumbsDown/>}</button>):<small>Cảm ơn bạn</small>}</div>
 <div className="wrap">{r.chips?.map(q=><button className="chip" key={q} onClick={()=>app.ask(q)}>{q}<CornerDownRight size={14}/></button>)}</div></article>
}
