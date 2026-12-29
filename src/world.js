import * as T from 'three'
export const nodes={gate:[0,.2,8],hall:[0,.2,2],desk:[-5,.2,2],lift:[4,.2,2],stairs:[-5,.2,-2],up:[4,3.4,2],landing:[-5,3.4,-2],upper:[0,3.4,2],room:[-5,3.4,2],counter:[5,.2,6]}
export const labels={gate:'Lối vào',hall:'Sảnh',desk:'Tiếp nhận',lift:'Thang máy',stairs:'Cầu thang',up:'Ra thang máy',landing:'Đầu thang',upper:'Sảnh trên',room:'Phòng mẫu',counter:'Quầy mẫu'}
export function world(scene,path){
 const material=(color,opt={})=>new T.MeshStandardMaterial({color,...opt})
 function mesh(shape,m,x,y,z){let obj=new T.Mesh(shape,m);obj.position.set(x,y,z);obj.castShadow=true;obj.receiveShadow=true;scene.add(obj);return obj}
 const box=(w,h,d,x,y,z,color,opt)=>mesh(new T.BoxGeometry(w,h,d),material(color,opt),x,y,z)
 scene.background=new T.Color('#e9f6f5')
 scene.add(new T.HemisphereLight(0xffffff,0x779db1,2.2))
 const sun=new T.DirectionalLight(0xfff3dc,2.1);sun.position.set(7,16,8);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);Object.assign(sun.shadow.camera,{left:-15,right:15,top:15,bottom:-15});scene.add(sun)
 box(20,.45,19,0,-.44,1,0x96d6bc)
 box(16,.25,10,0,-.11,0,0xffffff)
 box(2,.21,4,0,-.1,7,0xfffaf0)
 box(6,.2,2,3,-.1,6,0xd7eeea)
 const upper=path.some(k=>nodes[k][1]>1)
 for(let f=0;f<=(upper?1:0);f++){
   const y=f*3.2
   if(f)box(16,.16,9,0,y-.09,0,0xe4f4fa,{transparent:true,opacity:.49,depthWrite:false})
   for(let x of [-7.8,7.8]){
     box(.18,2.5,9,x,y+1.25,0,0xffffff)
     for(let z=-4;z<4;z+=2)box(.15,1.25,1.5,x+Math.sign(x)*.12,y+1.38,z+.45,0x5ca3ae)
   }
   box(16,2.6,.2,0,y+1.3,-4.5,0xd4ebed)
   for(let x of [-2,1,4]){
    box(.12,2.4,4,x,y+1.2,-2.3,0xffffff)
    box(2.1,1.45,.13,x+1,y+.73,-.35,0x8ec9ce)
    box(1.55,.45,2,x+1.24,y+.39,-2.3,0xfefefe)
    box(1.55,.14,1.1,x+1.24,y+.68,-1.9,0x7ed4b9)
   }
   box(1.8,2.65,1.8,4.6,y+1.325,.1,0x338b91)
   for(let x of [4.2,5])box(.76,2,.13,x,y+1,1.03,0xd4e5e6)
   if(!f){box(2.6,.9,.9,-5,.48,.82,0x058879);box(2.85,.12,1.03,-5,1,.82,0xffffff)}
   else{box(2.7,2,.14,-5,y+1,.7,0x16867b);box(1.2,.26,.1,-5,y+1.3,.8,0xffffff);box(.26,1.2,.1,-5,y+1.3,.8,0xffffff)}
 }
 if(upper)for(let n=0;n<16;n++)box(1.4,.2,.28,-6.1,n*.2+.1,-.4-n*.25,0x9bbbc2)
 for(let [x,z] of [[-7,6],[-5,7],[-8,8],[8,6],[6,8],[8,-6],[-8,-6]]){
  mesh(new T.CylinderGeometry(.1,.16,1.5),material(0x885d39),x,.35,z)
  mesh(new T.IcosahedronGeometry(.93,1),material(0x46a785,{flatShading:true}),x,1.6,z)
 }
 const points=path.map(k=>new T.Vector3(...nodes[k]))
 const curve=new T.CurvePath()
 for(let i=1;i<points.length;i++)curve.add(new T.LineCurve3(points[i-1],points[i]))
 if(points.length>1)mesh(new T.TubeGeometry(curve,100,.095,8,false),new T.MeshBasicMaterial({color:0x0059df}),0,0,0)
 for(const p of points)mesh(new T.SphereGeometry(.15),new T.MeshBasicMaterial({color:0x0059df}),...p.toArray())
 let p=points.at(-1)
 mesh(new T.ConeGeometry(.36,.9,28),material(0xe44e3c),p.x,p.y+.67,p.z).rotation.x=Math.PI
 mesh(new T.SphereGeometry(.42),material(0xe44e3c),p.x,p.y+1.18,p.z)
 const moving=mesh(new T.SphereGeometry(.27),new T.MeshBasicMaterial({color:0xffbd24}),...points[0].toArray())
 return seconds=>{if(points.length>1)moving.position.copy(curve.getPoint((seconds%8)/8))}
}
