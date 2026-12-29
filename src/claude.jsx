import React,{useState,useEffect} from 'react'
import {api} from './common'

const CARD={display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(150px,1fr))',gap:8,margin:'8px 0'}
const LINE={border:'1px solid #d7e5e3',borderRadius:10,padding:'8px 10px',margin:'6px 0',display:'flex',justifyContent:'space-between',gap:8,alignItems:'center',flexWrap:'wrap'}

function Rattle(){
 const [q,setQ]=useState(''),[mode,setMode]=useState('patient'),[out,setOut]=useState(''),[busy,set]=useState(false)
 async function run(e){
   e.preventDefault()
   if(!q.trim())return
   set(true)
   try{
     const r=await api('claude/verify/rattle',{q,mode})
     const report=r.rattle
     const action={pass:'Đạt ngay lần đầu',repair:'Đã sửa và kiểm tra lại',block:'Đã chặn nội dung chưa xác minh'}
     const verdict=action[report.action]||(report.verdict==='pass'?'Đạt':'Lỗi')
     const gem=r.answer.gemini
     const scope={map:'tuyến đường và khoảng cách',dictionary:'từ điển MongoDB',document:'tài liệu MongoDB',directory:'danh mục vị trí',clinic:'hướng dẫn và danh mục khoa',template:'mẫu trả lời thủ tục'}[report.factScope]
     const source=(scope?'\nĐối chiếu · '+scope:'')+(gem?'\nGemini · '+gem.model+(gem.purpose==='intent'?' · phân loại yêu cầu':' · chọn tài liệu')+' · '+gem.decision+(gem.cached?' · dùng lại quyết định':''):'')
     const issues=report.action==='repair'?(r.answer.rattle?.initialIssues||[]).map(s=>'\nĐã sửa · '+s).join(''):''
     setOut(verdict+' · '+(report.initialFailures??report.failures)+' lỗi ban đầu'+issues+source+'\n'+
       report.checks.map(c=>(c.ok?'✓ ':'✗ ')+c.name+(c.detail?' — '+c.detail:'')).join('\n')+'\n\n'+r.answer.title+'\n'+r.answer.text)
   }catch(x){setOut(x.message)}finally{set(false)}
 }
 return <section className="paper"><h3>Rattle một câu trả lời</h3><form onSubmit={run}><div className="fields"><label>Câu hỏi<input value={q} onChange={e=>setQ(e.target.value)} maxLength={600}/></label><label>Chế độ<select value={mode} onChange={e=>setMode(e.target.value)}><option value="patient">Người bệnh</option><option value="staff">Nhân viên</option></select></label></div><button className="solid" disabled={busy||!q.trim()}>{busy?'Đang kiểm tra…':'Kiểm tra'}</button></form>{out&&<pre style={{whiteSpace:'pre-wrap',fontSize:13}}>{out}</pre>}</section>
}

function AdminAI({app}){
 const [s,set]=useState(null),[msg,say]=useState(''),[ana,setAna]=useState(null),[ad,setAd]=useState(null),[suite,setSuite]=useState(null),[out,setOut]=useState('')
 const [kb,setKb]=useState({title:'',content:'',keywords:'',audience:'patient',sourceLabel:'',sourceHref:''})
 const load=()=>api('claude/admin').then(set).catch(e=>say(e.message))
 useEffect(()=>{load();api('claude/analytics?days=30').then(setAna).catch(()=>{});api('claude/integrations').then(setAd).catch(()=>{})},[])
 async function act(action,payload){try{const r=await api('claude/admin',{action,payload});set(r);say('Đã lưu thay đổi.');setAna(await api('claude/analytics?days=30'))}catch(e){say(e.message)}}
 if(!s)return <p>{msg||'Đang tải…'}</p>
 const cards=[['Mục tri thức',s.kb.length],['Tuyến đường',s.edges.length],['Quy trình đã duyệt',s.procedures.filter(p=>p.approved).length+'/'+s.procedures.length],['MongoDB',s.mongo?.connected?'đã nối · '+Object.keys(s.mongo.counts).length+' bộ sưu tập':'chưa nối']]
 return <>
 {msg&&<div className="notice" role="status">{msg}</div>}
 <section className="paper"><h3>Kho tri thức MongoDB</h3><p>Toàn bộ dữ liệu (tài liệu, tài khoản, lịch sử, nhật ký, thống kê) lưu trong một cơ sở dữ liệu MongoDB.</p>
 <p><small>{s.mongo?.connected?'DB '+s.mongo.database+' · '+s.mongo.url+' · '+JSON.stringify(s.mongo.counts):'Chưa nối MongoDB: '+(s.mongo?.error||'')}</small></p>
 <div style={CARD}>{cards.map(c=><div key={c[0]} style={LINE}><b>{c[1]}</b><small>{c[0]}</small></div>)}</div>
 <div className="wrap"><button className="outline" onClick={()=>act('seed-demo',{})}>Nạp/bù dữ liệu mẫu</button></div>
 {s.kb.map(d=><div key={d.id} style={LINE}><div><b>{d.title}</b> <small>{d.sample?'mẫu':'đã duyệt'}</small><div><small>{d.sourceLabel} · {d.audience} · {d.keywords.join(', ')}</small></div></div><button className="outline" onClick={()=>{if(confirm('Xoá mục tri thức này?'))act('delete-kb',{id:d.id})}}>Xoá</button></div>)}
 <details className="doc"><summary>Thêm mục tri thức</summary><form onSubmit={e=>{e.preventDefault();act('add-kb',kb)}}>
 <div className="fields"><label>Tiêu đề<input value={kb.title} onChange={e=>setKb({...kb,title:e.target.value})} maxLength={160}/></label><label>Từ khóa (dấu phẩy)<input value={kb.keywords} onChange={e=>setKb({...kb,keywords:e.target.value})}/></label><label>Đối tượng<select value={kb.audience} onChange={e=>setKb({...kb,audience:e.target.value})}><option value="patient">Người bệnh</option><option value="staff">Nhân viên</option><option value="both">Cả hai</option></select></label></div>
 <div className="fields"><label>Nhãn nguồn<input value={kb.sourceLabel} onChange={e=>setKb({...kb,sourceLabel:e.target.value})}/></label><label>Liên kết nguồn<input value={kb.sourceHref} onChange={e=>setKb({...kb,sourceHref:e.target.value})} placeholder="/lien-he hoặc https://..."/></label></div>
 <label>Nội dung<textarea rows={4} maxLength={2000} value={kb.content} onChange={e=>setKb({...kb,content:e.target.value})}/></label><button className="solid">Thêm</button></form></details></section>
 <section className="paper"><h3>Quy trình / thủ tục (duyệt hiển thị)</h3>{s.procedures.map(p=><div key={p.id} style={LINE}><div><b>{p.title}</b> <small>({p.steps} bước)</small></div><label><input type="checkbox" checked={p.approved} onChange={e=>act('set-procedure',{id:p.id,approved:e.target.checked})}/> Duyệt hiển thị</label></div>)}</section>
 <section className="paper"><h3>Tuyến đường đã khảo sát</h3>{s.edges.map(e=><div key={e.id} style={LINE}><div><b>{e.from} → {e.to}</b> <small>{e.meters} m · {e.wheelchair?'xe lăn':'bậc thang'}{e.sample?' · tuyến mẫu':''}</small><div><small>{e.instruction}</small></div></div><button className="outline" onClick={()=>act('delete-edge',{id:e.id})}>Xoá</button></div>)}</section>
 {ana&&<section className="paper"><h3>Thống kê 30 ngày (ẩn danh)</h3><p>Tổng {ana.total} câu · tỷ lệ trả lời {Math.round(ana.resolvedRate*100)}% · độ trễ TB {ana.avgLatencyMs} ms</p>{ana.byIntent.map(i=><div key={i.intent} style={LINE}><span>{i.intent}</span><span>{i.count} câu · {i.resolved} trả lời được</span></div>)}<h4>Câu chưa trả lời được (băm ẩn danh)</h4>{ana.unanswered.length?ana.unanswered.map(u=><div key={u.questionHash+u.day+u.mode} style={LINE}><span><code>{u.questionHash}</code> <small>{u.day} · {u.mode} · {u.intent}</small></span><span>{u.count} lần</span></div>):<p>Không có.</p>}</section>}
 {ad&&<section className="paper"><h3>Tích hợp & OCR (biến môi trường)</h3>{ad.adapters.map(a=><div key={a.id} style={LINE}><div><b>{a.label}</b> <small>{a.configured?'đã cấu hình':'chưa cấu hình'}</small><div><small>{a.envVar} — {a.note}</small></div></div></div>)}</section>}
 <section className="paper"><h3>Tự xác nhận lịch hẹn (quy tắc)</h3><p>Tự động xác nhận mặc định TẮT (cờ BVBT_AI_AUTO_CONFIRM=1 mới cho ghi nhận). Hệ thống chỉ đề xuất mã đủ điều kiện; không ghi lịch hẹn thật.</p>
 <button className="outline" onClick={async()=>{try{const list=JSON.parse(document.getElementById('cands').value);const r=await api('claude/auto-confirm/evaluate',{candidates:list});document.getElementById('autoOut').dataset.codes=JSON.stringify(r.autoConfirmCodes||[]);setOut(JSON.stringify(r,null,2))}catch(e){setOut(e.message)}}}>Đánh giá</button>
 <textarea id="cands" rows={5} defaultValue='[{"code":"A1","status":"pending","hasPhone":true,"hasName":true,"departmentSlug":"general","appointmentDate":"2099-01-01","capacityRemaining":3},{"code":"A2","status":"pending","hasPhone":false,"hasName":true,"departmentSlug":"general","appointmentDate":"2099-01-01","capacityRemaining":3}]' style={{width:'100%'}}/>
 <div className="wrap"><button className="outline" onClick={async()=>{const codes=JSON.parse(document.getElementById('autoOut').dataset.codes||'[]');try{setOut(JSON.stringify(await api('claude/auto-confirm/confirm',{codes}),null,2))}catch(e){setOut(e.message)}}}>Ghi nhận xác nhận mã đủ điều kiện</button></div><pre id="autoOut" style={{whiteSpace:'pre-wrap',fontSize:12}}>{out}</pre></section>
 <section className="paper"><h3>Bộ kiểm thử Rattle + Lean 4</h3><div className="wrap"><button className="solid" onClick={async()=>{setSuite({loading:true});try{setSuite(await api('claude/verify/suite'))}catch(e){setSuite({error:e.message})}}}>Chạy bộ kiểm thử Rattle</button><button className="outline" onClick={async()=>{try{const r=await api('claude/verify/lean',{});setOut(r.ran?(r.ok?'Lean 4: đạt — ':'Lean 4: lỗi — ')+r.detail:'Lean 4: '+r.detail)}catch(e){setOut(e.message)}}}>Chạy Lean 4</button></div>
 {suite&&(suite.loading?<p>Đang chạy…</p>:suite.error?<p>{suite.error}</p>:<><p><b>{suite.passed}/{suite.total} đạt</b> <small>({suite.generatedAt})</small></p>{suite.rattle.map(r=><div key={r.q} style={LINE}><div><b>{r.q}</b> <small>{r.mode} · {r.handledBy} → {r.intent}</small></div><span>{r.ok?'đạt':'lỗi'}</span></div>)}{suite.autoConfirm.map(r=><div key={r.case} style={LINE}>Tự xác nhận ca {r.case}: mong {r.want} · nhận {r.got}<span>{r.ok?'đạt':'lỗi'}</span></div>)}{suite.guard.map(r=><div key={r.input} style={LINE}>Bộ lọc: {r.input}<span>{r.ok?'đạt':'lỗi'}</span></div>)}</>)}</section>
 </>}

export function AiCenter({app}){
 const [st,setSt]=useState(null)
 useEffect(()=>{api('claude/verify/status').then(setSt).catch(()=>{})},[])
 const admin=app.data.role==='admin'
 const gem=st?.gemini
 const decision={not_run:'chưa có lượt gọi',answer:gem?.lastPurpose==='intent'?'đã phân loại yêu cầu':'đã chọn tài liệu',abstain:'cần hỏi lại',error:'lỗi kết nối hoặc mô hình'}
 return <><h2>Kiểm chứng AI</h2><p>Gemini phân loại yêu cầu và chọn tài liệu từ các cụm từ hành chính định sẵn. Rattle đối chiếu ý định, nội dung và nguồn trước khi trả lời. Lean kiểm chứng quy tắc cho phép trả lời, sửa hoặc chặn.</p>
 {st&&<div style={{...CARD,display:'grid'}}>{[
   ['Gemini Decision',gem.configured?[gem.model,gem.source,decision[gem.lastDecision]||'đã cấu hình'].filter(Boolean).join(' · '):'Chưa cấu hình'],
   ['Rattle',st.rattle.enforce?'Đang bật · sửa một lần, kiểm tra lại và chặn nếu còn lỗi':'Phiên cũ · chỉ ghi nhận lỗi'],
   ['Lean 4',st.lean.verified?'Đã kiểm chứng · lịch hẹn và '+st.lean.evidenceCases+' tổ hợp quyết định Rattle':st.lean.note]
 ].map(([title,detail])=><div key={title} style={LINE}><b>{title}</b><small>{detail}</small></div>)}</div>}
 <Rattle/>{admin&&<AdminAI app={app}/>}</>
}
