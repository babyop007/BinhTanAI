import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'

export function tripCamera(element,trip){
  const camera=new T.OrthographicCamera(-12,12,9,-9,.1,1200)
  const controls=new OrbitControls(camera,element)
  Object.assign(controls,{minPolarAngle:.12,maxPolarAngle:1.27,enableDamping:true,
    dampingFactor:.105,minZoom:.48,maxZoom:19,zoomSpeed:.7})
  const route=new T.Box3().setFromPoints(trip.points.map(([x,z,y])=>new T.Vector3(x,y,z)))
  const center=route.getCenter(new T.Vector3())
  center.y+=1.5
  const anchor=new T.Vector3(),offset=new T.Vector3(-50,226,-284)
  let following=false,height=170,aspect=1
  function target(point){
    camera.position.add(anchor.copy(point).sub(controls.target))
    controls.target.copy(point)
  }
  function frame(point,extent,cutaway=false){
    following=false
    controls.target.copy(point)
    camera.position.copy(point).add(cutaway?new T.Vector3(-50,386,-186):offset)
    camera.zoom=T.MathUtils.clamp(height/extent,controls.minZoom,controls.maxZoom)
    camera.updateProjectionMatrix()
    controls.update()
  }
  function home(){frame(new T.Vector3(0,3,-5),height)}
  function focus(){
    if(!trip.points.length){home();return}
    const d=route.getSize(new T.Vector3())
    frame(center,Math.max(38,(d.x+.25*d.z+33)/aspect,.98*d.z+.22*d.x+35),trip.simulated)
  }
  function level(n){frame(new T.Vector3(18,4.1*n+1,n===1?8:-4),Math.max(n===1?109:89,110/aspect),true)}
  home()
  function resize(w,h){
    aspect=w/h
    height=Math.max(151,253/aspect)
    camera.left=-height*aspect/2
    camera.right=-camera.left
    camera.top=height/2
    camera.bottom=-camera.top
    camera.updateProjectionMatrix()
  }
  function zoom(factor){
    camera.zoom=T.MathUtils.clamp(camera.zoom*factor,controls.minZoom,controls.maxZoom)
    camera.updateProjectionMatrix()
  }
  function follow(){
    if(following){focus();return false}
    following=true
    camera.zoom=Math.min(controls.maxZoom,Math.max(1,height/24))
    camera.updateProjectionMatrix()
    return true
  }
  return {camera,resize,home,level,focus,zoom,follow,
    update([x,z,h]){
      if(following)target(new T.Vector3(x,.9+h,z))
      controls.update()
      camera.updateMatrixWorld()
    },
    dispose:()=>controls.dispose()}
}

// Chiếu nhãn lên màn hình để chữ luôn rõ khi thay đổi góc nhìn.
export function placeTags(tags,labels,camera,width,height,path,level,compact){
  const project=([x,z,y=.24])=>{
    const v=new T.Vector3(x,y,z).project(camera)
    return [(v.x+1)*width/2,(1-v.y)*height/2]
  }
  const pins=labels.map((l,i)=>{
    const secondary=l.type==='room'
    const show=l.type==='building'?level===null:l.type==='street'?level===null:
      secondary?l.floor===level&&!compact:l.floor===(level??0)
    if(!show){tags[i].style.visibility='hidden';return [-1000,-1000]}
    return project(l.point)
  })
  const corridor=path.filter(p=>level===null||Math.abs(p[2]-level*4.1)<.01).map(project)
  const avoid=[]
  for(let i=1;i<corridor.length;i++){
    const [x,z]=corridor[i-1],[u,v]=corridor[i]
    const n=Math.max(1,Math.ceil(Math.hypot(x-u,z-v)/10))
    for(let j=0;j<=n;j++)avoid.push([x+(u-x)*j/n,z+(v-z)*j/n])
  }
  // Tên điểm đầu và cuối được ưu tiên. Tránh đặt tên đè lên người đi.
  const order=[...pins.keys()]
  const used=[]
  for(const i of order){
    const tag=tags[i],[px,py]=pins[i]
    if(px<0||px>width||py<0||py>height){tag.style.visibility='hidden';continue}
    const w=tag.offsetWidth,h=tag.offsetHeight
    const endpoint=tag.classList.contains('origin')||tag.classList.contains('target')
    const gap=!endpoint?9:Math.min(39,Math.max(18,height*camera.zoom/camera.top*1.22))
    const left=T.MathUtils.clamp(px-w/2,7,width-w-7)
    const above=[left,py-gap-h-10],below=[left,py+gap*.85]
    const sides=[[px+gap,py-h/2],[px-gap-w,py-h/2]]
    const low=py>height*.55
    const room=labels[i].type==='room'
    const candidates=endpoint?[low?below:above,low?above:below,...sides,[left,py+gap+h+6],[left,py-gap-2*h-6]]:
      room?[[left,py-h/2]]:[...sides,above,below]
    const best=candidates.find(([x,y])=>x>5&&x+w<width-5&&y>5&&y+h<height-22&&!(y<57&&(x+w>width-56||x<295))&&
      !used.some(r=>x<r.x+r.w+4&&x+w>r.x-4&&y<r.y+r.h+4&&y+h>r.y-4)&&
      !avoid.some(([u,v])=>u>x-7&&u<x+w+7&&v>y-9&&v<y+h+18)&&
      !pins.some(([u,v],j)=>j!==i&&labels[j].type!=='room'&&u>x-7&&u<x+w+7&&v>y-7&&v<y+h+7))
    if(!best||px<0||px>width||py<0||py>height){tag.style.visibility='hidden';continue}
    const [x,y]=best
    tag.style.visibility='visible'
    used.push({x,y,w,h})
    tag.style.transform='translate3d('+Math.round(x)+'px,'+Math.round(y)+'px,0)'
  }
}
