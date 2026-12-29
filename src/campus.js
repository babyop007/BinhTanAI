import * as T from 'three'
import {geo} from './tripState'
import {buildings,facade,slab} from './campusBuildings'

// Mỗi nhóm tầng có các khối ghép riêng để có thể ẩn hiện mà không dựng lại cảnh.
function kit(parent){
  const batches=new Map()
  function put(type,c,x,y,z,w,h,d,angle=0){
    const matrix=new T.Matrix4().makeRotationY(angle).scale(new T.Vector3(w,h,d)).setPosition(x,y,z)
    if(!batches.has(type))batches.set(type,[])
    batches.get(type).push([matrix,new T.Color(c)])
  }
  const box=(...args)=>put('box',...args)
  const disk=(c,x,y,z,d,h)=>put('round',c,x,y,z,d,h,d)
  const bush=(...args)=>put('bush',...args)
  function flush(){
    for(const [type,items] of batches){
      const geometry=type==='box'?new T.BoxGeometry():type==='round'?new T.CylinderGeometry(.5,.5,1,22):new T.IcosahedronGeometry(.5,1)
      const mesh=new T.InstancedMesh(geometry,new T.MeshStandardMaterial({roughness:.87}),items.length)
      items.forEach(([m,color],i)=>{mesh.setMatrixAt(i,m);mesh.setColorAt(i,color)})
      mesh.castShadow=mesh.receiveShadow=true
      parent.add(mesh)
    }
    batches.clear()
  }
  return {put,box,disk,bush,flush}
}

function roads(paint){
  const {box,disk}=paint
  const wide=geo.streets,narrow=geo.paths.map(path=>path.map(id=>geo.points[id]))
  for(const [paths,width,y,color] of [[wide,11,-.14,0x8da6ab],[narrow,5.5,.01,0xafbec0]]){
    for(const [w,h,c] of [[width+1.32,y-.026,0xf8f6ec],[width,y,color]]){
      for(const path of paths)path.forEach(([x,z],i)=>{
        disk(c,x,h,z,w,.034)
        if(!i)return
        const {at,len}=facade(path[i-1],path[i],box)
        at(c,len/2,h,0,len,.034,w)
        if(paths===wide&&w===width){
          for(let j=1.7;j<len;j+=5)at(0xfffbe8,j,h+.03,0,2.7,.035,.15)
          for(const side of [-1,1])at(0xe7eddf,len/2,h+.03,side*(w/2-.42),len,.03,.12)
        }
      })
    }
  }
  // Cổng theo nút OSM, kể cả cổng bị khóa.
  geo.gates.forEach(id=>{
    const [x,z]=geo.points[id]
    const path=geo.paths.find(p=>p.includes(id)),i=path.indexOf(id)
    const a=geo.points[path[i-1]],b=geo.points[path[i+1]]
    const angle=Math.atan2(b[0]-a[0],b[1]-a[1])
    const gate=(color,u,y,w,h,d)=>box(color,x+Math.cos(angle)*u,y,z-Math.sin(angle)*u,w,h,d,angle)
    for(const side of [-1,1]){
      gate(0xfffaec,side*3.37,1.95,.87,3.9,1.2)
      gate(0x078575,side*3.37,3.94,.99,.28,1.36)
    }
    if(geo.closed.includes(id)){
      gate(0xa75a49,0,1.18,6.4,2.36,.27)
      gate(0xffefe1,0,1.88,6.4,.28,.3)
    }
  })
}
function landscape(paint){
  const {box,disk,bush}=paint
  // Cây để minh họa, không liên quan đến dữ liệu tính đường.
  const rows=[
    [-87,-31,-55,-30,5],[-65,-23,-55,-22,3],[-33,-34,-13,-39,4],
    [27,-54,52,-65,4],[65,-62,74,-28,5],[90,5,95,33,5],
    [-54,36,-39,36,3],[-21,29,-21,14,3],[1,42,24,36,4],
    [32,31,47,26,3],[9,62,26,62,3],[62,45,68,43,2],
    [-63,7,-59,0,2],[-4,-3,11,0,3],[31,-12,40,-10,3]
  ]
  let index=0
  for(const [x0,z0,x1,z1,n] of rows){
    const {at,len}=facade([x0,z0],[x1,z1],box)
    at(0x9acfa5,len/2,.025,0,len+3,.12,3.4)
    for(let i=0;i<n;i++){
      const x=x0+(x1-x0)*i/(n-1),z=z0+(z1-z0)*i/(n-1)
      const h=3.9+Math.sin(index++*4)*.95,c=[0x489976,0x499681,0x65af74,0x639d67][index%4]
      disk(0xe8e6d2,x,.15,z,2.1,.26)
      disk(0x896f4d,x,h*.38,z,.38,h*.74)
      bush(c,x,h,z,h*1.24,h*1.26,h*1.18)
      bush(0x8fcf78,x-.77,h*1.34,z-.5,h*.77,h*.69,h*.75)
    }
  }
  for(const [i,a] of geo.site.entries()){
    const {at,len}=facade(a,geo.site[(i+1)%geo.site.length],box)
    // Ranh theo OSM chỉ là vạch trên mặt đất.
    at(0x84b19e,len/2,-.039,0,len,.035,.45)
  }
}

export function campus(scene,trip){
  scene.background=new T.Color(0xe7f1ef)
  scene.add(new T.HemisphereLight(0xfffefc,0xc0d5de,1.78))
  const sun=new T.DirectionalLight(0xfff1df,1.69)
  sun.position.set(-85,164,-115)
  sun.castShadow=true
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-132,right:132,top:122,bottom:-122,near:3,far:390})
  sun.shadow.camera.updateProjectionMatrix()
  sun.shadow.normalBias=.065
  sun.shadow.bias=-.00021
  scene.add(sun)
  const base=kit(scene)
  base.box(0xe5eeeb,0,-1.18,0,1100,1.8,1100)
  slab(scene,geo.site,[],-.84,.77,0xd4e4d9)
  for(const hole of geo.courts)slab(scene,hole,[],-.05,.062,0xa6d4b5)
  roads(base)
  landscape(base)
  base.flush()
  const level=buildings(scene,kit,trip)
  return {sun,level}
}
