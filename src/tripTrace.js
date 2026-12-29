import * as T from 'three'
import {layout} from './tripState'

// Chỉ vẽ đường trên tầng đang xem. Cabin và nhân vật cùng dùng một cao độ.
export function trace(scene,trip){
  const basic=color=>new T.MeshBasicMaterial({color})
  const white=basic(0xffffff),blue=basic(0x1765de),passed=basic(0x009b81),orange=basic(0xf06437)
  const violet=basic(0x7957a5),shape=new T.BoxGeometry(1,1,1)
  const disk=new T.CylinderGeometry(1,1,1,28)
  const arrow=new T.ConeGeometry(.44,1.15,3,1)
  const layers=[0,1,2].map(()=>new T.Group())
  scene.add(...layers)
  function add(parent,geometry,material,x,y,z){
    const m=new T.Mesh(geometry,material)
    m.position.set(x,y,z)
    parent.add(m)
    return m
  }
  const cabin=new T.Group()
  scene.add(cabin)
  cabin.rotation.y=layout.angle
  add(cabin,shape,violet,0,.17,0).scale.set(3.24,.12,2.93)
  add(cabin,shape,white,0,.235,0).scale.set(3.04,.04,2.78)
  const pane=new T.MeshStandardMaterial({color:0x9e85c2,transparent:true,opacity:.35,depthWrite:false})
  for(const side of [-1,1]){
    add(cabin,shape,pane,1.53*side,1.37,0).scale.set(.075,2.3,2.7)
    add(cabin,shape,violet,1.53*side,2.51,0).scale.set(.095,.08,2.7)
    for(const z of [-1.35,1.35])add(cabin,shape,violet,1.53*side,1.38,z).scale.set(.075,2.35,.075)
  }
  add(cabin,shape,pane,0,1.39,1.36).scale.set(3.06,2.26,.08)
  const markers=[]
  for(const p of trip.pieces){
    if(p.kind==='lift')continue
    const {a,b,size,heading,floor}=p,parent=layers[floor],y=a[2]
    const x=(a[0]+b[0])/2,z=(a[1]+b[1])/2,w=p.kind==='outside'?1.64:1.04
    for(const [material,width,h] of [[white,w+.44,.126],[blue,w,.16]]){
      const strip=add(parent,shape,material,x,y+h,z)
      strip.rotation.y=heading
      strip.scale.set(width,.022,size)
      for(const [u,v] of [a,b])add(parent,disk,material,u,y+h,v).scale.set(width/2,.022,width/2)
    }
    const progress=add(parent,shape,passed,x,y+.186,z)
    progress.rotation.y=heading
    markers.push({p,progress,w})
    const count=Math.max(1,Math.floor(size/5))
    for(let i=0;i<count;i++){
      const t=(i+.5)/count
      const tip=add(parent,arrow,white,a[0]+(b[0]-a[0])*t,y+.212,a[1]+(b[1]-a[1])*t)
      tip.rotation.order='YXZ'
      tip.rotation.y=heading
      tip.rotation.x=Math.PI/2
      tip.scale.z=.06
    }
  }
  for(const {point:[x,z,y=0],type,floor} of trip.pins){
    const c=type==='target'?orange:type==='via'?blue:passed,parent=layers[floor]
    const size=type==='via'?.74:1.39
    for(const [r,h,color] of [[size,.21,white],[size*.83,.23,c],[size*.42,.25,white]])
      add(parent,disk,color,x,y+h,z).scale.set(r,.02,r)
    if(type!=='via'){
      add(parent,disk,c,x,y+1.6,z).scale.set(.14,2.72,.14)
      add(parent,new T.SphereGeometry(.51,16,12),c,x,y+3.03,z)
    }
  }
  return (state,level,visible)=>{
    layers.forEach((g,n)=>{g.visible=(level===n||level===null&&!trip.simulated&&n===0)})
    cabin.visible=!!state.lift&&visible
    if(cabin.visible)cabin.position.set(state.point[0],state.point[2],state.point[1])
    for(const {p,progress,w} of markers){
      const t=T.MathUtils.clamp((state.meters-p.start)/p.meters,0,1)
      progress.visible=t>.001
      if(!progress.visible)continue
      progress.scale.set(w,.017,p.size*t)
      progress.position.x=p.a[0]+(p.b[0]-p.a[0])*t/2
      progress.position.z=p.a[1]+(p.b[1]-p.a[1])*t/2
    }
  }
}
