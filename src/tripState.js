// Hệ trục dùng chung cho bản đồ, đồ thị, tầng và hoạt ảnh. Điểm lưu dưới dạng [x,z,y].
import geo from '../static/campus-osm.json' with {type:'json'}
import layout from '../static/campus-layout.json' with {type:'json'}
export {geo,layout}

export const levelName=n=>n?'Lầu '+n:'Trệt'
const sin=Math.sin(layout.angle),cos=Math.cos(layout.angle)
export const world=([u,v],floor)=>[layout.origin[0]+u*cos+v*sin,layout.origin[1]-u*sin+v*cos,floor*layout.rise]
const distance=([x,z,y=0],[u,v,h=0])=>Math.hypot(x-u,z-v,y-h)
const mix=(a,b,t)=>t<=0?a:t>=1?b:a.map((x,i)=>x+(b[i]-x)*t)
const allowed=new Set()
for(const path of geo.paths)path.slice(1).forEach((v,i)=>{
  const u=path[i]
  if(geo.closed.includes(u)||geo.closed.includes(v))return
  for(const [a,b] of [[u,v],[v,u]])allowed.add(geo.points[a]+'|'+geo.points[b])
})

function destination(place){
  if(place?.scope==='outside')return [place.x,place.z,0]
  const room=layout.rooms[place?.id]
  if(room)return world(room.door,room.floor)
}
function makeLabels(pins,route){
  const labels=pins.filter(p=>p.type!=='via')
  const lift=route.steps.some(s=>s.kind==='lift')
  for(let floor=0;floor<=2;floor++){
    labels.push({point:world(layout.lift,floor),text:'Thang máy',type:lift?'lift':'room',floor})
  }
  for(const [id,r] of Object.entries(layout.rooms)){
    if(pins.some(p=>p.id===id))continue
    labels.push({point:world([r.door[0],r.door[1]+r.depth*.6],r.floor),floor:r.floor,
      text:r.name,type:'room',id})
  }
  labels.push({point:[17,-3,14],text:'Khối chính',type:'building'},
    {point:world([-16,77],2),text:'Khu E · Mô phỏng',type:'building'},
    {point:geo.streets[0][6],text:'Hương lộ 2',type:'street'},
    {point:geo.streets[1][6],text:'Đường Mã Lò',type:'street'})
  return labels
}
export function createTrip(route){
  const simulated=route.reason==='simulation'
  if(!route.atlas||simulated&&route.layoutVersion!==layout.version)throw Error('Cần tải lại dữ liệu bản đồ.')
  const pieces=[],legs=[],pins=[],points=[]
  let offset=0,walk=0,elapsed=0
  if(simulated||route.reason==='outside'){
    let previous=route.from
    for(const [index,step] of route.steps.entries()){
      if(!Array.isArray(step.points)||step.points.length<2)throw Error('Thiếu tọa độ.')
      const pts=step.points.map(([x,z,y=0])=>[x,z,y])
      if(previous!==step.from||points.length&&distance(points.at(-1),pts[0])>.001)
        throw Error('Tuyến bị gián đoạn.')
      const length=pts.slice(1).reduce((total,p,i)=>total+distance(pts[i],p),0)
      if(!(step.meters>0)||Math.abs(length-step.meters)>1.001)throw Error('Chiều dài không khớp.')
      const kind=step.kind||'outside',floor=step.floor??0,toFloor=step.toFloor??0
      const lift=kind==='lift'
      legs.push({...step,start:offset,kind,floor,toFloor})
      if(!index){
        points.push(pts[0])
        pins.push({point:pts[0],text:step.fromLabel,type:'origin',floor,id:step.from})
      }
      let passed=0
      for(let i=1;i<pts.length;i++){
        const a=pts[i-1],b=pts[i],size=distance(a,b)
        if(!size||!Number.isFinite(size)||Math.abs(a[2]-layout.rise*floor)>.001||
           Math.abs(b[2]-layout.rise*toFloor)>.001||lift!==(floor!==toFloor))throw Error('Sai cao độ.')
        if(lift&&(distance(a,world(layout.lift,floor))>.001||distance(b,world(layout.lift,toFloor))>.001))
          throw Error('Đổi tầng ngoài thang máy.')
        if(kind==='outside'&&!allowed.has(a.slice(0,2)+'|'+b.slice(0,2)))throw Error('Ngoài mạng đường.')
        points.push(b)
        const duration=lift?2.6+size/3.2:size/3.1
        pieces.push({a,b,size,index,walk,kind,floor,toFloor,time:elapsed,duration,start:offset+step.meters*passed/length,
          meters:step.meters*size/length,heading:lift?(pieces.at(-1)?.heading??0):Math.atan2(b[0]-a[0],b[1]-a[1])})
        elapsed+=duration
        if(!lift)walk+=size
        passed+=size
      }
      pins.push({point:pts.at(-1),text:step.toLabel,type:step.to===route.to?'target':'via',floor:toFloor,id:step.to})
      offset+=step.meters
      previous=step.to
    }
    if(previous!==route.to||!offset||route.distance!==offset||distance(destination(route.startInfo),points[0])>.001||
      distance(destination(route.goalInfo),points.at(-1))>.001||
      Math.round(pieces.reduce((n,p)=>n+p.size,0))!==offset)throw Error('Tuyến không khớp các mốc.')
  }else{
    for(const [place,type] of [[route.goalInfo,'target'],[route.startInfo,'origin']]){
      const point=destination(place)
      if(point&&!pins.some(p=>p.id===place.id))
        pins.push({point,text:place.label,id:place.id,type,floor:place.simulation?.floor??0})
    }
  }
  const labels=makeLabels(pins,route)
  return {pieces,legs,pins,labels,meters:offset,elapsed,duration:offset?Math.max(6,Math.min(58,elapsed)):0,
    points,simulated,wheelchair:!!route.wheelchair,from:route.from,to:route.to}
}

// Cabin tăng tốc rồi hãm dần. Quãng đường trên thanh tua bám theo cao độ nhân vật.
export function advance(trip,progress,seconds){
  const total=progress*trip.meters,p=trip.pieces.find(k=>k.start+k.meters>total+1e-7)
  if(!p)return 1
  const t=Math.max(0,Math.min(1,(total-p.start)/p.meters))
  const cursor=p.time+p.duration*(p.kind==='lift'?Math.acos(1-2*t)/Math.PI:t)+seconds*trip.elapsed/trip.duration
  const next=trip.pieces.find(k=>k.time+k.duration>cursor)
  if(!next)return 1
  const phase=(cursor-next.time)/next.duration
  const u=next.kind==='lift'?(1-Math.cos(Math.PI*phase))*.5:phase
  return Math.min(1,(next.start+u*next.meters)/trip.meters)
}
export function positionAt(trip,progress){
  const meters=trip.meters*Math.max(0,Math.min(1,progress))
  const p=trip.pieces.find(x=>meters+1e-7<x.start+x.meters)??trip.pieces.at(-1)
  if(!p)return {point:[0,0,0],heading:0,walk:0,index:0,meters:0,floor:0}
  const t=meters===trip.meters?1:Math.max(0,Math.min(1,(meters-p.start)/p.meters))
  const lift=p.kind==='lift'
  return {point:mix(p.a,p.b,t),heading:p.heading,walk:p.walk+(lift?0:t*p.size),index:p.index,meters,lift,
    floor:lift?Math.min(p.floor,p.toFloor):p.floor}
}
