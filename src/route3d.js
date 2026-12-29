import * as T from 'three'
import {campus} from './campus'
import {walker} from './walker'
import {positionAt,advance} from './tripState'
import {trace} from './tripTrace'
import {tripCamera,placeTags} from './tripCamera'

export function showTrip(container,trip,tags,publish,onLost,compact){
  const renderer=new T.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'})
  const canvas=renderer.domElement,scene=new T.Scene()
  canvas.setAttribute('aria-label','Mô hình 3D minh họa đường đi')
  canvas.setAttribute('role','img')
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.75))
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate=false
  renderer.shadowMap.needsUpdate=true
  const {sun,level}=campus(scene,trip)
  const move=trip.meters?walker(scene,trip.wheelchair):null,paint=trace(scene,trip)
  const rig=tripCamera(canvas,trip)
  let auto=trip.simulated,shown=null,mode=null
  function reveal(value){
    if(value===shown)return
    shown=value
    level(value)
    renderer.shadowMap.needsUpdate=true
    dirty=true
    prevUI=-Infinity
  }
  const needle=container.querySelector('.tripNorth svg'),scale=container.querySelector('.tripScale')
  container.prepend(canvas)
  let width=0,height=0,visible=true,progress=0,running=trip.meters>0
  let prevTime=0,prevUI=-Infinity,hold=0,dirty=true
  const lastPose=new T.Matrix4(),lastLens=new T.Matrix4()
  const resize=()=>{
    width=container.clientWidth;height=container.clientHeight
    if(!width||!height)return
    renderer.setSize(width,height,false)
    rig.resize(width,height)
    dirty=true
  }
  const observer=new ResizeObserver(resize)
  observer.observe(container);resize()
  if((compact||auto)&&trip.meters)rig.focus()
  const inView=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;prevTime=0})
  inView.observe(container)
  function update(t){
    if(!visible||!width||!height||document.hidden)return
    if(running&&prevTime&&t-prevTime<1000/45)return
    const dt=prevTime?Math.min(.12,(t-prevTime)/1000):0
    prevTime=t
    if(running){
      if(progress>=1){
        hold+=dt
        if(hold>2.4){progress=0;hold=0}
      }else progress=advance(trip,progress,dt)
    }
    const state=positionAt(trip,progress)
    reveal(auto?state.floor:mode)
    rig.update(state.point)
    if(!running&&!dirty&&lastPose.equals(rig.camera.matrixWorld)&&lastLens.equals(rig.camera.projectionMatrix))return
    dirty=false
    lastPose.copy(rig.camera.matrixWorld)
    lastLens.copy(rig.camera.projectionMatrix)
    const showWalker=state.floor===shown||(shown===null&&!trip.simulated)
    const magnify=Math.max(1,Math.min(state.lift?1.05:trip.simulated?2.3:3.7,rig.camera.top/(rig.camera.zoom*16)))
    move?.(state,running&&!state.lift&&progress<1,magnify,showWalker)
    paint(state,shown,showWalker)
    renderer.render(scene,rig.camera)
    placeTags(tags,trip.labels,rig.camera,width,height,trip.points,shown,compact)
    if(needle)needle.style.transform='rotate('+(Math.atan2(rig.camera.matrixWorld.elements[8],rig.camera.matrixWorld.elements[10]))+'rad)'
    if(scale){
      const ppm=height*rig.camera.zoom/(2*rig.camera.top)
      const size=[1,2,5,10,20,50,100].filter(n=>n*ppm<82).at(-1)||1
      const label=size+' m'
      if(scale.textContent!==label)scale.textContent=label
      scale.style.width=Math.round(size*ppm)+'px'
    }
    if(t-prevUI>80||progress===1&&hold===0){
      publish({progress,running,index:state.index,meters:Math.floor(state.meters+1e-7),shown,auto,lift:state.lift})
      prevUI=t
    }
  }
  const reset=()=>{hold=0;prevUI=-Infinity;dirty=true}
  const lost=event=>{event.preventDefault();onLost()}
  canvas.addEventListener('webglcontextlost',lost)
  renderer.setAnimationLoop(update)
  return {
    zoom:rig.zoom,home:rig.home,
    focus(){auto=trip.simulated;rig.focus();reset()},
    follow(){auto=trip.simulated;reset();return rig.follow()},
    level(n){
      auto=false;mode=n
      if(trip.simulated)running=false
      reveal(n);reset()
      if(n===null)rig.home()
      else rig.level(n)
    },
    play(){running=!running;if(running)auto=trip.simulated;reset()},
    seek(value,play=running){
      auto=trip.simulated;progress=T.MathUtils.clamp(value,0,1);running=play&&trip.meters>0;reset()
    },
    dispose(){
      observer.disconnect()
      inView.disconnect()
      renderer.setAnimationLoop(null)
      canvas.removeEventListener('webglcontextlost',lost)
      rig.dispose()
      sun.shadow.dispose()
      const materials=new Set(),shapes=new Set()
      scene.traverse(o=>{
        if(o.isInstancedMesh)o.dispose()
        if(o.geometry)shapes.add(o.geometry)
        if(o.material)materials.add(o.material)
      })
      shapes.forEach(geo=>geo.dispose())
      materials.forEach(mat=>mat.dispose())
      renderer.dispose()
      renderer.forceContextLoss()
      canvas.remove()
    }
  }
}
