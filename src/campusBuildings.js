import * as T from 'three'
import {geo,layout} from './tripState'
import {interior} from './indoorWorld'

// Biên dạng theo OSM. Cao độ, mặt dựng và chi tiết kiến trúc là minh họa.
export function slab(parent,outline,holes,y,depth,color){
  const ring=poly=>poly.map(([x,z])=>new T.Vector2(x,-z))
  const shape=new T.Shape(ring(outline))
  for(const hole of holes)shape.holes.push(new T.Path(ring(hole)))
  const geometry=new T.ExtrudeGeometry(shape,{depth,bevelEnabled:false,steps:1})
  geometry.rotateX(-Math.PI/2)
  const obj=new T.Mesh(geometry,new T.MeshStandardMaterial({color,roughness:.87}))
  obj.position.y=y
  obj.castShadow=y>=0
  obj.receiveShadow=true
  parent.add(obj)
  return obj
}

// Dùng cùng trục dọc mặt đứng cho cửa sổ, mái, diềm và lam chắn nắng.
export function facade(a,b,box){
  const [x,z]=a,dx=b[0]-x,dz=b[1]-z,len=Math.hypot(dx,dz)
  const u=dx/len,v=dz/len,angle=Math.atan2(-v,u)
  const at=(c,s,y,d,w,h,t)=>box(c,x+s*u+d*v,y,z+s*v-d*u,w,h,t,angle)
  return {at,len}
}
const green=0x07978a, mint=0xbce8d5, ivory=0xfffdf4, sea=0x5da5af, steel=0x417588
const floorHeight=layout.rise
function windows(ring,box,y,accent,aux=false){
  for(const [i,a] of ring.entries()){
    const {at,len}=facade(a,ring[(i+1)%ring.length],box)
    at(aux?0xf9f8ed:ivory,len/2,y+3.9,0,len+.16,.38,.56)
    at(accent,len/2,y+3.62,0,len+.08,.17,.44)
    if(len<2.85)continue
    const count=Math.max(1,Math.floor(len/(aux?4.5:3.2)))
    const gap=len/count,w=gap*.72
    for(let j=0;j<count;j++){
      const s=gap*(j+.5)
      at(ivory,s,y+2.17,0,w+.26,2.38,.23)
      at((i+j)%3===1?steel:sea,s,y+2.18,0,w,2.09,.28)
      at(0x9bcbd2,s,y+2.98,0,w,.38,.31)
      at(ivory,s,y+2.18,0,.095,2.1,.34)
      at(ivory,s,y+2.76,0,w,.085,.34)
      at(aux?0xd6dfe0:accent,s,y+1.03,0,w+.36,.13,.52)
      if(!aux)at(ivory,s-gap*.47,y+1.94,0,.26,3.65,.46)
    }
  }
}

export function buildings(scene,kit,trip){
  const {main,courts,annexes}=geo
  const floors=[]
  const front=main[12],other=main[13]
  const accent=0x008e88
  for(let index=0;index<3;index++){
    const group=new T.Group()
    group.name=['Trệt','Lầu 1','Lầu 2'][index]
    scene.add(group)
    const y=index*floorHeight
    const {box,flush}=kit(group)
    slab(group,main,courts,y+.07,3.88,index===0?0xc7e6d9:mint)
    const top=slab(group,main,courts,y+3.93,.18,index===2?0xbad1d0:0xe8f1eb)
    windows(main,box,y,index===0?0x278d86:0x56af97)
    for(const court of courts)windows(court,box,y,accent)
    const {at,len}=facade(front,other,box)
    const c=len/2
    at(green,c,y+2.06,-.33,len+.2,4.1,.62)
    at(0x255769,c,y+2.12,-.67,len-.78,3.51,.12)
    for(let j=-3;j<=3;j++){
      at(j%2?0x5aa4b3:0x357e90,c+j*1.94,y+2,-.77,1.78,3.25,.09)
      at(ivory,c+j*1.94+.91,y+2,-.84,.08,3.3,.14)
    }
    at(ivory,c,y+3.97,-.72,len+.25,.25,.7)
    for(const s of [.33,len-.33])at(green,s,y+2,-.91,.76,4.18,.83)
    if(index===0){
      at(0x046e70,c,3.72,-1.75,len+1,.4,3.5)
      at(ivory,c,3.46,-3.4,len+1,.21,.27)
      for(const s of [1.3,len-1.3])at(ivory,s,1.75,-2.92,.47,3.42,.47)
      for(let i=0;i<3;i++)at(0xe1e9df,c,.1+i*.14,-2.15+i*.31,10,.16,2.65-i*.55)
    }
    if(index===2){
      at(ivory,c,y+4.9,-.35,len+1.6,2.05,.61)
      at(accent,c,y+5.98,-.35,len+1.8,.19,.77)
      for(const side of [-1,1])at(green,c+side*6.3,y+4.91,-.68,3.22,.22,.14)
      for(const [w,h] of [[.52,1.63],[1.63,.52]])at(0xe6573c,c,y+4.9,-.69,w,h,.19)
      for(const [x,z] of [[-14,-13],[48,-27],[5,21],[48,10]]){
        box(0xe1e9e5,x,y+4.73,z,6.25,1.22,3.45,.255)
        box(0x85a9ad,x,y+5.4,z,6.55,.17,3.75,.255)
      }
    }
    flush()
    floors.push(group)
  }
  // Mô phỏng khu E ở khối phụ phía sau.
  const aux=kit(scene)
  annexes.forEach(ring=>{
    slab(scene,ring,[],.05,3.89,0xe4e2d2)
    slab(scene,ring,[],3.94,.2,0x95b2b9)
    windows(ring,aux.box,0,0x8ba9ac,true)
  })
  aux.flush()
  const wing=new T.Group()
  scene.add(wing)
  const extra=kit(wing)
  slab(wing,annexes[0],[],floorHeight,3.99,0xd8dbed)
  windows(annexes[0],extra.box,floorHeight,0x8d79b1,true)
  const connector=new T.Group()
  connector.rotation.y=layout.angle
  connector.position.set(layout.origin[0],0,layout.origin[1])
  wing.add(connector)
  const path=kit(connector)
  const [[x],[,a],[,b]]=layout.bridge
  for(const [y,color,h] of [[4,0x76969e,.42],[5.4,0x82c9ca,2.45],[6.71,ivory,.18]])
    path.box(color,x,y,(a+b)/2,4.7,h,b-a+.45)
  for(let i=0;i<=6;i++)path.box(ivory,x,5.4,a+(b-a)*i/6,4.8,2.52,.15)
  path.flush()
  extra.flush()
  const rooms=interior(scene,kit,slab,trip)
  return floor=>{
    wing.visible=floor===null||floor===2
    floors.forEach((group,i)=>{group.visible=floor===null||i<floor})
    rooms.forEach((group,i)=>{group.visible=i===floor})
  }
}
