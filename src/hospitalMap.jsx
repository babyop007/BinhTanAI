import React,{useState,useEffect} from 'react'
import {ArrowLeftRight,Accessibility} from 'lucide-react'
import {api} from './common'
import {Scan} from './scan'
import {RouteView,OlderMap} from './routeView'

const example={from:'cong-chinh',to:'khoa:general',wheelchair:false}
export function HospitalMap({app}){
  const initial=app.selection||example
  const [from,start]=useState(initial.from||''),[to,end]=useState(initial.to||'')
  const [editing,edit]=useState(!(app.selection?.from&&app.selection?.to))
  const [wheelchair,setWheel]=useState(!!initial.wheelchair)
  const [graph,load]=useState(null),[result,show]=useState(initial.atlas?initial:null)
  const [error,note]=useState(''),[attempt,retry]=useState(0)
  useEffect(()=>{
    const controller=new AbortController()
    const {signal}=controller
    note('')
    if(!graph){
      api('claude/map',undefined,signal).then(data=>{
        if(signal.aborted)return
        load({name:'Bình Tân · OSM',nodes:data.nodes,legacy:data.layoutVersion!==1})
      }).catch(e=>{if(!signal.aborted)note(e.message)})
    }else if(!graph.legacy&&from&&to){
      if(!graph.nodes.some(n=>n.id===from)){start('');edit(true);return}
      if(!graph.nodes.some(n=>n.id===to)){end('');edit(true);return}
      if(initial.atlas&&initial.from===from&&initial.to===to&&initial.wheelchair===wheelchair&&initial.reason!=='directory'){
        show(initial)
        return
      }
      api('claude/route',{from,to,wheelchair},signal).then(res=>{
        if(!signal.aborted)show(res)
      }).catch(e=>{if(!signal.aborted)note(e.message)})
    }
    return ()=>controller.abort()
  },[from,to,wheelchair,graph,attempt])
  const route=result?.from===from&&result?.to===to&&result?.wheelchair===wheelchair?result:null
  const prompt=React.useMemo(()=>{
    const startInfo=graph?.nodes.find(n=>n.id===from),goalInfo=graph?.nodes.find(n=>n.id===to)
    const focus=goalInfo||startInfo
    const place=focus?.simulation?focus.label+' · '+focus.simulation.label+' (mô phỏng). ':''
    return {atlas:true,from,to,startInfo,goalInfo,fromLabel:startInfo?.label||'',toLabel:goalInfo?.label||'',
      reason:'directory',steps:[],wheelchair,summary:place+'Chọn '+(!from?'điểm xuất phát':'điểm đến')+' để tra đường đi.',
      focusFloor:focus?.simulation?.floor??null}
  },[graph,from,to,wheelchair])
  function dropdown(label,id,set,letter){
    return <label className="mapPicker"><i>{letter}</i><span>{label}</span>
      <select aria-label={label} value={id} onChange={e=>set(e.target.value)}>
        <option value="">Chọn {label.toLowerCase()}</option>
        {graph.nodes.map(n=><option key={n.id} value={n.id}>{n.label}</option>)}
      </select>
    </label>
  }
  if(graph?.legacy)return <OlderMap selection={{from,to,wheelchair}}/>
  const locked=from&&to&&!editing
  const name=id=>graph.nodes.find(n=>n.id===id)?.label
  return <>
    {graph&&<div className={'mapControls'+(locked?' routeActions':'')}>
      {locked&&<div className="knownRoute">
        <span><i>A</i>{name(from)}</span><b aria-hidden="true">→</b><span><i>B</i>{name(to)}</span>
        <button type="button" className="chip" onClick={()=>edit(true)}>Đổi điểm</button>
      </div>}
      {!locked&&<>
      {dropdown('Điểm xuất phát',from,start,'A')}
      {dropdown('Điểm đến',to,end,'B')}
      </>}
      <button className="mapSwap" type="button" title="Đảo chiều" aria-label="Đảo chiều" onClick={()=>{start(to);end(from)}}><ArrowLeftRight size={18}/>{locked&&'Đảo chiều'}</button>
      <button type="button" aria-pressed={wheelchair} className="mapMode" onClick={()=>setWheel(x=>!x)}><Accessibility size={18}/>Lối xe lăn</button>
    </div>}
    {error?<div className="notice" role="alert">{error} <button className="chip" onClick={()=>retry(attempt+1)}>Thử lại</button></div>:
      !from||!to?<RouteView key={from+'|'+to} route={route||prompt} directory={graph?.nodes} selectGoal={end}/>:
      !route?<p role="status">Đang tính lộ trình…</p>:
      <RouteView key={JSON.stringify([from,to,wheelchair,route.steps])} route={route} directory={graph?.nodes} selectGoal={end}/>}
    {graph&&<Scan graph={graph} from={from} start={start}/>}
  </>
}
