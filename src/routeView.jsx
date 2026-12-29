import React,{useRef,useEffect,useMemo,useState} from 'react'
import {Box,Expand,Focus,LocateFixed,Minus,Plus,Pause,Play,RotateCcw,Footprints,Accessibility,MapPin,Flag,Volume2,Navigation2,Layers,ExternalLink} from 'lucide-react'
import {createTrip,geo,levelName} from './tripState'
import {showTrip} from './route3d'
import {lengthOf,metersText,modelLengths} from './tripLengths.mjs'
import {mapLink} from './chatNavigation.mjs'
import './route.css'

export function OlderMap({selection}){
  const local=['8765','8766','8767'].includes(location.port)&&['127.0.0.1','localhost'].includes(location.hostname)
  const url=mapLink(selection,new URLSearchParams(location.search).get('kiosk')==='1')
  return <div className="notice" role="status">
    {selection?.from&&selection?.to?'Đã nhận điểm đi và điểm đến. ':'Phiên này chưa có lối đi trong nhà. '}
    {local?<a href={url}>Mở bản đồ mới trên máy này</a>:'Mở lại ứng dụng bằng MO-BINH-TAN.cmd để dùng dữ liệu khuôn viên.'}
  </div>
}

function Control({label,icon:Icon,...props}){
  return <button type="button" aria-label={label} title={label} {...props}><Icon size={17}/></button>
}
function readTrip(route){
  window.speechSynthesis.cancel()
  const parts=route.steps.map((st,i)=>'Chặng '+(i+1)+', đến '+st.toLabel+'. '+st.instruction+' Khoảng '+metersText(lengthOf(st))+' mét.')
  const title=route.reason==='directory'?'':route.fromLabel+' đến '+route.toLabel+'.'
  const u=new SpeechSynthesisUtterance([title,route.summary,route.inference||'',...parts].join(' '))
  u.lang='vi-VN'
  window.speechSynthesis.speak(u)
}
function FloorList({floor,directory,selectGoal,route}){
  if(!directory||floor===null)return null
  const listed=directory.filter(x=>x.simulation?.floor===floor)
  return <div className="floorList">
    <b>{levelName(floor)} · {listed.length} điểm mô phỏng</b>
    <div className="floorGroup type2">
      {listed.map(p=><button type="button" key={p.id} aria-pressed={route.to===p.id} onClick={()=>selectGoal(p.id)}>
        <span>{p.label}{p.simulation.area==='Khu E'?' · E':''}</span>
      </button>)}
    </div>
  </div>
}
export function RouteView({route,expand,directory,selectGoal}){
  const trip=useMemo(()=>{try{return createTrip(route)}catch{return null}},[route])
  const [failed,fail]=useState(false),[follow,track]=useState(false)
  const [frame,draw]=useState({running:true,meters:0,index:0,progress:0})
  const scene=useRef(),view=useRef()
  const [floor,choose]=useState(route.focusFloor??null)
  const preview=!!expand
  function setFloor(n){
    choose(n);track(false);view.current?.level(n)
  }
  useEffect(()=>{
    if(!trip||failed)return
    let handle
    try{
      handle=showTrip(scene.current,trip,scene.current.querySelectorAll('.tripTag'),draw,()=>fail(true),preview)
      view.current=handle
      if(route.focusFloor!=null)handle.level(route.focusFloor)
    }catch(e){console.error('Không dựng được mô hình 3D',e);fail(true)}
    return ()=>{view.current=null;handle?.dispose();window.speechSynthesis?.cancel()}
  },[trip,failed,preview])
  const meters=trip?.meters||0
  const moving=meters>0,arrived=frame.progress===1
  const simulated=route.reason==='simulation',survey=route.reason==='survey'
  const totals=useMemo(()=>modelLengths(route),[route])
  const start=route.steps[0]?.fromLabel,end=route.steps.at(-1)?.toLabel
  const count=route.reason==='directory'?'Sơ đồ theo tầng':survey?route.distance+' m':moving?'≈ '+meters+' m':route.reason==='same'?'0 m':'Chưa có số đo'
  const sources=[...new Map([route.goalInfo,route.startInfo].filter(p=>p?.floor&&p.source).map(p=>[p.source,p])).values()]
  const enabled=!!trip&&!failed
  const step=trip?.legs[frame.index]
  const auto=simulated&&frame.auto!==false
  const activeFloor=auto?(frame.shown??step?.floor):floor
  const returnToRoute=()=>{choose(null);view.current?.focus();track(false)}
  const stage=frame.lift?'Trong thang máy':activeFloor===null?'Toàn cảnh':levelName(activeFloor)
  return <div className={'tripView '+(preview?'compactTrip':'fullTrip')}>
    <div className="tripHeadline">
      <span className="tripCount">{route.wheelchair?<Accessibility/>:<Footprints/>}
        <b>{count}</b>{moving?(simulated?' · Mô phỏng':' · Ngoài trời'):survey?' · Đã duyệt':''}</span>
      {preview?<button className="mapExpand" onClick={expand}><Expand size={16}/>Mở rộng 3D</button>:
        'speechSynthesis' in window&&<button className="mapExpand" onClick={()=>readTrip(route)}><Volume2 size={17}/>Đọc lộ trình</button>}
    </div>
    <div className="tripLayout">
      <div className="tripVisual">
        {enabled?<div className="tripScene" ref={scene}>
          {trip.labels.map(({type,text},i)=>
            <div className={'tripTag '+type} key={i}>
              {['origin','target','via'].includes(type)&&<i>{type==='origin'?'A':type==='target'?'B':i-1}</i>}
              {text}
            </div>)}
          <div className="tripNorth" title="Hướng Bắc"><b>B</b><Navigation2 size={21} fill="currentColor"/></div>
          <div className="tripScale" aria-label="Tỉ lệ theo chiều ngang"/>
          <a className="tripCredit" href={geo.copyright} target="_blank" rel="noreferrer">{geo.attribution} · ODbL</a>
        </div>:<div className="notice">{!trip?'Tuyến này chưa có đủ tọa độ cho sa bàn.':'Thiết bị chưa mở được WebGL.'} Xem các chặng bên dưới.</div>}
        {enabled&&simulated&&<span className="levelLive"><Layers size={14}/>{stage}</span>}
        {enabled&&!preview&&<div className="levelBar" aria-label="Tầng hiển thị">
          {simulated?<button type="button" aria-pressed={auto} onClick={()=>{returnToRoute();if(!frame.running)view.current?.play()}}>Theo tuyến</button>:<Layers size={16}/>}
          {[null,0,1,2].map((n,i)=>
            <button type="button" key={i} onClick={()=>setFloor(n)} aria-pressed={!auto&&floor===n}>
              {['Tổng thể','Trệt','Lầu 1','Lầu 2'][i]}
            </button>)}
        </div>}
        {enabled&&<div className="tripHud">
          {moving&&<>
            <Control label={frame.running?'Tạm dừng':'Tiếp tục'} icon={frame.running?Pause:Play} onClick={()=>view.current?.play()} className="hudPlay"/>
            <Control label="Đi lại từ đầu" icon={RotateCcw} onClick={()=>view.current?.seek(0,true)}/>
            <input type="range" aria-label="Tiến độ mô phỏng" min="0" max={meters} step="0.1"
              value={frame.progress*meters} onChange={e=>view.current?.seek(Number(e.target.value)/meters,false)}/>
          </>}
          <div className="tripTools">
            <Control label="Thu nhỏ" icon={Minus} onClick={()=>view.current?.zoom(.8)}/>
            <Control label="Phóng to" icon={Plus} onClick={()=>view.current?.zoom(1.25)}/>
            {moving&&<Control label="Theo người đi" icon={LocateFixed} aria-pressed={follow} onClick={()=>track(view.current?.follow())}/>}
            {moving&&<Control label="Xem toàn tuyến" icon={Focus} onClick={returnToRoute}/>}
            <Control label="Toàn khuôn viên" icon={Box} onClick={()=>setFloor(null)}/>
          </div>
        </div>}
        {enabled&&moving&&<div className="tripNow">
          {arrived?<Flag size={17}/>:<MapPin size={17}/>}
          <b>{simulated&&!auto?'Đang xem '+stage:arrived?'Đã tới '+end:'Đến '+step?.toLabel}</b>
          <span>Còn ≈ {meters-frame.meters} m</span>
        </div>}
      </div>
      <div className="tripGuide">
        {!auto&&<FloorList {...{floor,directory,selectGoal,route}}/>}
        <div className="atlasSummary">{route.summary}</div>
        {simulated&&<div className="modelBreakdown">
          {totals.outside>0&&<span>Ngoài sân <b>{metersText(totals.outside)} m</b></span>}
          <span>{totals.outside?'Lối mô phỏng':'Tổng mô phỏng'} <b>{metersText(totals.model)} m</b></span>
          {totals.lift>0&&<small>Đã tính {metersText(totals.lift)} m di chuyển theo chiều đứng bằng thang máy.</small>}
        </div>}
        {enabled&&!preview&&floor===null&&route.goalInfo?.simulation&&
          <button className="openFloor" onClick={()=>setFloor(route.goalInfo.simulation.floor)}><Layers size={16}/>Xem {route.goalInfo.simulation.floor?'lầu '+route.goalInfo.simulation.floor:'tầng trệt'} · {route.goalInfo.simulation.area}</button>}
        {route.inference&&<div className="atlasInference">{route.inference} <a href={route.photo} target="_blank" rel="noreferrer">Ảnh mặt tiền</a></div>}
        {route.steps.length>0&&<div className="tripPoint"><i>A</i><span>{start}</span></div>}
        <ol className="tripSteps">{route.steps.map((st,i)=>
          <li key={i} className={enabled&&i===frame.index&&!arrived?'isWalking':''}>
            <button type="button" disabled={!enabled||!moving} onClick={()=>{view.current?.seek(trip.legs[i].start/meters,true);view.current?.focus();track(false)}}>
              <i>{i===route.steps.length-1?'B':i+1}</i>
              <span><b>{st.toLabel}</b><small>{st.instruction}</small></span>
              <strong>{metersText(totals.lengths[i])} m</strong>
            </button>
          </li>)}</ol>
        <div className="atlasSources">
          {sources.map(p=><a key={p.id} href={p.source} target="_blank" rel="noreferrer"><ExternalLink size={13}/>Bệnh viện · {p.label}</a>)}
          <a href="https://www.openstreetmap.org/way/458857428" target="_blank" rel="noreferrer"><ExternalLink size={13}/>Khuôn viên trên OSM</a>
          <a href="/campus-osm.json" download>Tải dữ liệu ODbL</a>
        </div>
        {!preview&&<small className="tripHint">Kéo để xoay, cuộn để phóng to. Chọn một chặng để xem lại. Bố trí trong nhà và cầu nối khu E được mô phỏng, chưa khảo sát thực tế.</small>}
      </div>
    </div>
  </div>
}

export function RouteButton({onClick,children}){
  return <button className="outline showTrip" onClick={onClick}><Box size={18}/>{children||'Chỉ đường 3D'}</button>
}
