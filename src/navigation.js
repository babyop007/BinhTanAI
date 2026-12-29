import * as T from 'three'
import {nodes,labels} from './world'
import {validateGraph} from './wayfinder.mjs'
export const demo={
 name:'Hai tầng minh họa',
 nodes:Object.entries(nodes).map(([id,[x,y,z]])=>({id,label:labels[id],x,z,floor:y>1?1:0})),
 edges:[['gate','hall',6],['hall','desk',5],['hall','lift',4],['lift','up',9,'lift'],['up','upper',4],['upper','room',5],['desk','stairs',4],['stairs','landing',6,'stairs'],['landing','room',4],['lift','counter',5]].map(([a,b,meters,kind='walk'])=>({a,b,kind,meters}))
}
export const graphKey=g=>{
 let s=JSON.stringify([g.name,g.nodes.map(n=>[n.id,n.x,n.z,n.floor])])
 let code=0;for(const c of s)code=(Math.imul(31,code)+c.charCodeAt(0))|0
 return 'BT-MAP-1:'+Math.abs(code).toString(36)+':'
}
export function parseMap(text){
 let g=validateGraph(JSON.parse(text))
 if(g.name.length>95||g.nodes.some(x=>x.label.length>100)||g.edges.some(e=>e.meters>1000||[e.hint,e.reverseHint].some(h=>h?.length>200)))throw Error('Tên, chỉ dẫn hoặc khoảng cách vượt giới hạn của bản đồ.')
 return g
}
export function network(scene,g,path){
 scene.background=new T.Color('#edf8f6')
 scene.add(new T.HemisphereLight(0xffffff,0x9fcfc7,2))
 const sun=new T.DirectionalLight(0xffffff,1.8);sun.position.set(6,12,5);scene.add(sun)
 const xyz=g.nodes.map(n=>new T.Vector3(n.x,n.floor*4,n.z))
 const box=new T.Box3().setFromPoints(xyz),origin=box.getCenter(new T.Vector3()),scale=17/Math.max(8,...box.getSize(new T.Vector3()).toArray())
 const p=new Map(g.nodes.map((n,i)=>[n.id,xyz[i].sub(origin).multiplyScalar(scale)]))
 function mesh(geo,col,loc,opts={}){
  const obj=new T.Mesh(geo,new T.MeshStandardMaterial({color:col,...opts}));obj.position.copy(loc);scene.add(obj);return obj
 }
 const group=new Set(g.nodes.map(n=>n.floor))
 for(const f of group){
  let scaleY=(f*4-origin.y)*scale
  mesh(new T.BoxGeometry(20,.07,20),0xa5d3cc,new T.Vector3(0,scaleY-.28,0),{transparent:true,opacity:.27,depthWrite:false})
 }
 const curve=new T.CurvePath()
 for(let i=1;i<path.length;i++)curve.add(new T.LineCurve3(p.get(path[i-1]),p.get(path[i])))
 for(let e of g.edges){
  const a=p.get(e.a),b=p.get(e.b)
  if(a.distanceTo(b)<.001)continue
  const route=new T.LineCurve3(a,b)
  mesh(new T.TubeGeometry(route,2,.065,6,false),0x80aca9,new T.Vector3())
 }
 if(path.length>1&&curve.getLength()>.001)mesh(new T.TubeGeometry(curve,Math.max(path.length*8,64),.115,8,false),0x055de0,new T.Vector3())
 for(const [id,v] of p){
   mesh(new T.SphereGeometry(.21),id===path.at(-1)?0xd54a32:id===path[0]?0x008479:0x266773,v)
 }
 const marker=mesh(new T.SphereGeometry(.28),0xffad08,p.get(path[0]))
 const end=p.get(path.at(-1))
 mesh(new T.ConeGeometry(.35,.82,24),0xdd513d,end.clone().add(new T.Vector3(0,.65,0))).rotation.x=Math.PI
 return t=>{if(curve.getLength()>.001)marker.position.copy(curve.getPoint(t%9/9))}
}
