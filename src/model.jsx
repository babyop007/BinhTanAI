import React,{useState,useEffect,useRef} from 'react'
import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {world} from './world'
import {demo,parseMap,network} from './navigation'
import {findRoute} from './wayfinder.mjs'
import {download} from './extras'
import {Scan} from './scan'
import {HospitalMap} from './hospitalMap'
import {Volume2,Download,ArrowLeftRight} from 'lucide-react'
export function Model({app}){
 const [survey,toggle]=useState(false)
 return <>
  <div className="mapHeading"><h2>Chỉ đường 3D</h2>
   <button type="button" className="chip" onClick={()=>toggle(!survey)}>{survey?'Bản đồ khoa, phòng':'Mở tệp khảo sát / bản thử'}</button>
  </div>
  {survey?<SurveyModel app={app}/>:<HospitalMap app={app}/>}
 </>
}
function SurveyModel({app}){
 const [g,setGraph]=useState(app.graph||demo),[notice,note]=useState('')
 const [a,start]=useState(g.nodes[0].id),[b,end]=useState(g===demo?'room':g.nodes.at(-1).id),[wheel,set]=useState(false),[err,error]=useState(false)
 const ref=useRef(),labels=Object.fromEntries(g.nodes.map(v=>[v.id,v.label]))
 const route=React.useMemo(()=>{try{return findRoute(g,a,b,wheel)}catch(e){return {ids:[a],instructions:[],error:e.message}}},[a,b,wheel,g])
 const path=route.ids
 function useGraph(x){setGraph(x);app.changeGraph(x);start(x.nodes[0].id);end(x===demo?'room':x.nodes.at(-1).id);note('')}
 async function load(e){let f=e.target.files[0];e.target.value='';if(!f)return;try{if(f.size>500000)throw Error('Tệp tối đa 500 KB.');useGraph(parseMap(await f.text()))}catch(e){note(e.message)}}
 function speak(){window.speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(route.instructions.join('. '));u.lang='vi-VN';window.speechSynthesis.speak(u)}
 useEffect(()=>{
  const el=ref.current
  if(route.error)return
  let renderer
  try{renderer=new T.WebGLRenderer({antialias:true})}catch{error(true);return}
  el.appendChild(renderer.domElement)
  renderer.setPixelRatio(Math.min(devicePixelRatio,2))
  renderer.shadowMap.enabled=true
  const scene=new T.Scene(),cam=new T.PerspectiveCamera(39,1,.1,150)
  cam.position.set(11,19,24)
  const controls=new OrbitControls(cam,renderer.domElement)
  controls.target.set(0,1,1);controls.minDistance=9;controls.maxDistance=54;controls.maxPolarAngle=1.4;controls.enableDamping=true
  const tick=g===demo?world(scene,path):network(scene,g,path)
  const resize=new ResizeObserver(()=>{if(el.clientHeight){cam.aspect=el.clientWidth/el.clientHeight;cam.updateProjectionMatrix();renderer.setSize(el.clientWidth,el.clientHeight)}})
  resize.observe(el)
  let t=performance.now()
  renderer.setAnimationLoop(()=>{tick((performance.now()-t)/1000);controls.update();renderer.render(scene,cam)})
  return ()=>{window.speechSynthesis?.cancel();resize.disconnect();renderer.setAnimationLoop(null);controls.dispose();scene.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});renderer.dispose();renderer.domElement.remove()}
 },[a,b,wheel,g])
 const sel=(v,fn)=><select value={v} onChange={e=>fn(e.target.value)}>{g.nodes.map(n=>n.id).map(k=><option key={k} value={k}>{labels[k]}</option>)}</select>
 return <><h2>Mô phỏng đường đi</h2><div className="notice">Mặt bằng thử nghiệm. Không dùng để di chuyển tại bệnh viện.</div><div className="fields"><label>Từ{sel(a,start)}</label><label>Đến{sel(b,end)}</label></div>
 <label className="row"><input type="checkbox" checked={wheel} onChange={e=>set(e.target.checked)}/>Tránh cầu thang</label>
 <div className="wrap"><button className="chip" onClick={()=>{start(b);end(a)}}><ArrowLeftRight size={15}/>Đảo chiều</button>
 <span className="chip">{g.name}</span></div>
 <div className="scene" ref={ref} hidden={!!route.error}>{err&&<p>WebGL chưa sẵn sàng. Xem các bước bên dưới.</p>}</div>
 {route.error?<div className="notice">{route.error}</div>:<>
 <small>Kéo để xoay, cuộn để thu phóng. Chấm vàng di chuyển theo đường xanh tới đích màu đỏ.</small>
 <div className="where">{path.map(k=>labels[k]).join(' → ')} · {Number(route.meters.toFixed(1))} m</div>
 <ol className="directions">{route.instructions.map((s,i)=><li key={i}>{s}</li>)}</ol>
 {!route.instructions.length&&<p>Bạn đã chọn cùng điểm đi và đến.</p>}
 {'speechSynthesis' in window&&route.instructions.length>0&&<button className="outline" onClick={speak}><Volume2 size={17}/>Đọc lộ trình</button>}</>}
 <Scan graph={g} from={a} start={start}/>
 {app.data.role==='admin'&&<details className="doc"><summary>Thử sơ đồ theo tệp khảo sát</summary>
 <p>Chỉ nhập thông tin vị trí được phép chia sẻ. Sơ đồ mới dùng trong bộ nhớ của phiên này, chưa công bố cho người bệnh. Tọa độ và chiều dài tính bằng mét.</p>
 <div className="wrap"><button className="outline" onClick={()=>download(JSON.stringify(demo,null,2),'So-do-mau.json','application/json')}><Download size={16}/>Tải mẫu</button>
 <label className="outline">Nhập sơ đồ<input type="file" hidden accept=".json" onChange={load}/></label>
 <button className="outline" onClick={()=>useGraph(demo)}>Về mẫu</button></div><p>{notice}</p></details>}</>
}
