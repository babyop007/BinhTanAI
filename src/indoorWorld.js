import * as T from 'three'
import {geo,layout} from './tripState'

// Bố trí nội thất được tính bằng mét theo trục song song với mặt tiền.
const white=0xf7faf7,wall=0xe3f0ef,teal=0x168979,steel=0x6c929a,glass=0x72bcc0
function roomFurniture(draw,id,room,trip){
  const {box,disk,bush}=draw,[x,z]=room.door
  const w=room.width,h=Math.abs(room.depth),sign=Math.sign(room.depth)
  const local=(c,u,y,v,a,b,d)=>box(c,x+u,y,z+v*sign,a,b,d)
  const accent=id===trip.to?0xf27742:id===trip.from?0x05957b:
    room.block==='E'?0x917bc3:room.floor===0?0x438ba2:room.floor===2?0x71899c:0x388c99
  const tile=id===trip.to?0xffc395:id===trip.from?0xa0e5cc:room.block==='E'?0xdad2ee:0xd0e7ea
  local(tile,0,.065,h/2,w,.075,h)
  local(white,0,.83,h,w,1.6,.19)
  local(accent,0,1.68,h,w,.1,.26)
  for(const side of [-1,1]){
    local(wall,w/2*side,.76,h/2,.18,1.45,h)
    local(white,w/2*side,1.51,h/2,.24,.12,h)
    const gap=(w-2.55)/2
    local(white,(w/2-gap/2)*side,.55,0,gap,1.03,.2)
    local(accent,(w/2-gap/2)*side,1.12,0,gap,.17,.22)
    local(accent,side*1.34,1.17,0,.18,2.32,.25)
    local(glass,side*(w/2-.95),1.26,h-.16,1.34,.46,.12)
  }
  local(accent,0,.095,0,2.55,.05,.4)
  // Quầy, màn hình và ghế của từng phòng.
  const deskX=w*.23,deskZ=Math.min(2.3,h*.54)
  local(0xe6bf87,deskX,.52,deskZ,2.16,.9,.75)
  local(white,deskX,1.01,deskZ,2.24,.13,.87)
  local(0x224655,deskX,1.4,deskZ+.2,.78,.52,.12)
  local(steel,deskX,1.17,deskZ+.2,.11,.26,.11)
  local(0x53737c,deskX,1.1,deskZ-.16,.58,.05,.22)
  disk(steel,x+deskX,.32,z+sign*(deskZ+.83),.18,.52)
  disk(accent,x+deskX,.59,z+sign*(deskZ+.83),.66,.15)
  if(['khoa:lab','khoa:pharmacy','ho-so','to-chuc'].includes(id)){
    for(let r=0;r<3;r++){
      local(0x659aa1,-w*.3,.5+r*.47,h-.58,w*.27,.075,.68)
      for(let j=-2;j<=2;j++)local((r+j)%2?white:0x98c8b5,-w*.3+j*.5,.71+r*.47,h-.57,.41,.36,.38)
    }
  }else{
    const count=h>5.5?2:1
    for(let n=0;n<count;n++){
      const u=-w*.3+n*2.15
      local(steel,u,.42,h-1.58,1.45,.5,2.7)
      local(white,u,.76,h-1.58,1.43,.22,2.65)
      local(0xa0d7cd,u,.91,h-2.05,1.41,.13,1.47)
      local(white,u,.99,h-.7,1.16,.28,.54)
    }
  }
  disk(white,x+w/2-.55,.36,z+sign*.64,.58,.58)
  bush(0x63a079,x+w/2-.55,1,z+sign*.64,.84,.96,.8)
}

function hallway(draw,segment){
  const {box}=draw
  const [[x,z],[u,v]]=segment
  const centerX=(x+u)/2,centerZ=(z+v)/2
  const across=z===v,span=Math.abs((across?u-x:v-z))
  box(0xfaf6e8,centerX,.052,centerZ,across?span+3.6:3.6,.026,across?3.6:span+3.6)
  for(const side of [-1,1]){
    box(0xabc7c3,centerX+(across?0:1.78*side),.07,centerZ+(across?1.78*side:0),
        across?span:.08,.025,across?.08:span)
  }
}

function bridge(draw){
  const {box}=draw
  const [[x],[,z1],[,z2]]=layout.bridge
  const n=z2-z1,z=(z1+z2)/2
  box(0x608b95,x,-.21,z,4.8,.47,n+.3)
  box(0xf8f0db,x,.05,z,4.55,.065,n+.3)
  for(const side of [-1,1]){
    const u=x+side*2.16
    box(steel,u,.65,z,.15,1.3,n)
    box(white,u,1.32,z,.23,.14,n)
    for(let i=0;i<6;i++)box(white,u,.73,z1+i*n/5,.23,1.4,.23)
    for(const dz of [-1,1])box(0x749094,u,-2.05,z+dz*n*.32,.5,4.1,.5)
  }
}

function lift(draw){
  const {box}=draw,[x,z]=layout.lift
  box(0xd7bcf0,x,.067,z,3.7,.06,3.35)
  box(0x745e9a,x,1.19,z+1.69,3.7,2.32,.16)
  for(const side of [-1,1]){
    box(0xb4a4d2,x+side*1.82,1.18,z,.19,2.35,3.5)
    box(0x8b75ae,x+side*1.62,1.18,z-1.67,.42,2.35,.22)
    box(white,x+side*1.62,1.96,z-1.79,.16,.4,.07)
  }
}

export function interior(scene,kit,slab,trip){
  return [0,1,2].map(floor=>{
    const group=new T.Group(),basis=new T.Group()
    group.name='Mặt bằng mô phỏng '+floor
    group.position.y=layout.rise*floor
    scene.add(group)
    slab(group,geo.main,geo.courts,-.16,.20,0xe2e9e6)
    if(floor===1)slab(group,geo.annexes[0],[],.015,.044,0xdde9e8)
    basis.position.set(layout.origin[0],0,layout.origin[1])
    basis.rotation.y=layout.angle
    group.add(basis)
    const draw=kit(basis)
    for(const segment of layout.hallways)hallway(draw,segment)
    if(!floor)for(const entry of Object.values(layout.entrances))hallway(draw,entry.line)
    if(floor===1)bridge(draw)
    lift(draw)
    for(const [key,room] of Object.entries(layout.rooms))if(room.floor===floor)roomFurniture(draw,key,room,trip)
    // Dải ghế chờ và trụ đỡ dọc lối qua hai sân trong.
    for(const side of [-1,1]){
      for(const z of [18,23,31,36]){
        draw.box(0xf8ffff,3.16*side,1.24,z,.5,2.45,.5)
        draw.box(teal,3.16*side,2.45,z,.56,.19,.56)
      }
      for(let i=0;i<5;i++){
        const v=24+i*1.25
        draw.box(steel,side*2.7,.32,v,.26,.6,.27)
        draw.box(0x5dabb1,side*2.7,.65,v,.8,.16,1.12)
        draw.box(0x487d95,side*3.03,1,v,.14,.75,1.12)
      }
    }
    if(floor!==1)for(const side of [-1,1])for(let j=0;j<4;j++){
      const x=side*(6+j*6.8)
      draw.box(0x91bfac,x,.27,39.7,5.9,.5,1.5)
      for(let k=-1;k<=1;k++)draw.bush(0x559d78,x+k*1.78,.97,39.7,1.95,1.13,1.43)
    }
    draw.flush()
    // Tường cắt thấp, chừa khoảng trống cho cửa và hai đầu cầu.
    const trim=kit(group)
    for(const ring of [geo.main,...geo.courts,...(floor===1?[geo.annexes[0]]:[])]){
      ring.forEach(([x,z],i)=>{
        const [u,v]=ring[(i+1)%ring.length],length=Math.hypot(u-x,v-z),angle=Math.atan2(z-v,u-x)
        const n=Math.ceil(length/1.65)
        const openings=floor===0?Object.values(layout.entrances).map(e=>e.line[0]):floor===1?layout.bridge.slice(1,3):[]
        for(let j=0;j<n;j++){
          const a=x+(u-x)*(j+.5)/n,b=z+(v-z)*(j+.5)/n
          const dx=a-layout.origin[0],dz=b-layout.origin[1],co=Math.cos(layout.angle),si=Math.sin(layout.angle)
          if(openings.some(([p,q])=>Math.hypot(p-dx*co+dz*si,q-dx*si-dz*co)<3))continue
          trim.box(white,a,.59,b,length/n+.03,1.14,.26,angle)
          trim.box(0x4da397,a,1.19,b,length/n+.04,.13,.32,angle)
        }
      })
    }
    trim.flush()
    group.visible=false
    return group
  })
}
