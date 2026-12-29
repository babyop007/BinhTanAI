import * as T from 'three'

// Một bước chân bám theo độ dài đường trên sa bàn. Trục +Z là phía trước.
export function walker(scene,wheelchair=false){
  const person=new T.Group()
  scene.add(person)
  const fabric=0xf99a19,pants=0x183852,skin=0xf4bd91,hair=0x323746
  const mesh=(parent,geo,color,x,y,z)=>{
    const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,roughness:.82}))
    m.position.set(x,y,z)
    // Không đưa nhân vật đang di chuyển vào bóng đổ tĩnh của sa bàn.
    m.castShadow=false
    parent.add(m)
    return m
  }
  function pivot(parent,x,y,z){
    const g=new T.Group()
    g.position.set(x,y,z);parent.add(g)
    return g
  }
  function ball(parent,x,y,z,r,color,stretch=[1,1,1]){
    const o=mesh(parent,new T.SphereGeometry(r,16,12),color,x,y,z)
    o.scale.set(...stretch)
    return o
  }
  const limb=(parent,l,r,col)=>mesh(parent,new T.CapsuleGeometry(r,l-1.32*r,4,10),col,0,-l/2,0)
  const pelvis=pivot(person,0,.86,0)
  const body=pivot(pelvis,0,.015,0)
  ball(body,0,.285,0,.32,fabric,[.87,1.21,.62])
  ball(body,0,.31,-.177,.21,0x215f72,[.89,1.2,.53])
  ball(body,0,.27,-.25,.15,0x6ca9b3,[.85,.6,.36])
  const head=pivot(body,0,.813,.018)
  ball(head,0,0,0,.236,skin,[.94,1.12,1])
  ball(head,0,.086,-.046,.242,hair,[1,.89,.99])
  ball(head,0,.164,.079,.174,hair,[1.19,.65,.89])
  const limbs=[-1,1].map(dir=>{
    ball(head,.084*dir,.005,.21,.019,hair)
    ball(head,.22*dir,-.014,.003,.05,skin)
    const arm=pivot(body,dir*.252,.457,.002)
    limb(arm,.282,.088,fabric)
    const elbow=pivot(arm,0,-.285,0)
    limb(elbow,.265,.067,skin)
    ball(elbow,0,-.258,0,.077,skin)
    const hip=pivot(pelvis,.124*dir,0,0)
    limb(hip,.42,.113,pants)
    const knee=pivot(hip,0,-.42,0)
    limb(knee,.42,.091,pants)
    const ankle=pivot(knee,0,-.42,0)
    ball(ankle,0,-.026,.065,.096,0xeff5f7,[1,.79,1.77])
    return {dir,arm,elbow,hip,knee,ankle}
  })
  const base=mesh(person,new T.CylinderGeometry(.51,.51,.052,32),0xffbb29,0,.028,0)
  base.receiveShadow=true
  mesh(person,new T.CylinderGeometry(.49,.55,.018,28),0xd59230,.04,.06,-.025).scale.set(.65,1,.65)
  mesh(person,new T.TorusGeometry(.52,.054,8,32),0xffffff,0,.055,0).rotation.x=Math.PI/2
  const wheels=[]
  if(wheelchair){
    mesh(person,new T.BoxGeometry(.55,.075,.52),0x174861,0,.52,.02)
    mesh(person,new T.BoxGeometry(.54,.59,.065),0x174861,0,.80,-.23)
    mesh(person,new T.BoxGeometry(.46,.05,.23),0x395667,0,.145,.54)
    for(const dir of [-1,1]){
      const side=.34*dir
      mesh(person,new T.BoxGeometry(.045,.43,.045),0x496875,.23*dir,.34,.43)
      for(const [radius,z] of [[.32,0],[.092,.44]]){
        const wheel=pivot(person,side,radius+.055,z)
        mesh(wheel,new T.TorusGeometry(radius,.029,8,26),0x183546,0,0,0).rotation.y=Math.PI/2
        for(let i=0;i<6;i++)mesh(wheel,new T.BoxGeometry(.022,radius*1.97,.018),0xbad3d5,0,0,0).rotation.x=i*Math.PI/6
        wheels.push({wheel,radius})
      }
    }
  }
  return ({point,walk,heading},moving,scale,visible=true)=>{
    person.visible=visible
    if(!visible)return
    person.position.set(point[0],.26+(point[2]||0),point[1])
    person.scale.setScalar(scale)
    person.rotation.y=heading
    const phase=moving?(walk/scale)*Math.PI/.62:0
    const height=wheelchair?.64:.852+.023*Math.cos(phase*2)
    pelvis.position.y=height
    if(wheelchair){
      for(const {wheel,radius} of wheels)wheel.rotation.x=walk/(radius*scale)
      for(const {dir,arm,elbow,hip,knee,ankle} of limbs){
        hip.rotation.x=-1.5;knee.rotation.x=1.42;ankle.rotation.x=.08
        arm.rotation.z=dir*.22
        arm.rotation.x=.15+.28*Math.sin(phase)
        elbow.rotation.x=-.69
      }
      return
    }
    body.rotation.y=.145*Math.sin(phase)
    body.rotation.x=.045
    for(const {dir,arm,elbow,hip,knee,ankle} of limbs){
      const theta=phase+(dir<0?Math.PI:0)
      const forward=moving?Math.sin(theta)*.28:0
      const up=moving?.153*Math.max(0,Math.cos(theta))**2:0
      const down=height-.15-up
      const bend=Math.acos(Math.min(1,Math.hypot(forward,down)/.84))
      hip.rotation.x=-Math.atan2(forward,down)-bend
      knee.rotation.x=2*bend
      ankle.rotation.x=-hip.rotation.x-knee.rotation.x
      arm.rotation.x=.19+.55*Math.sin(theta)
      arm.rotation.z=dir*.119
      elbow.rotation.x=-.5-.21*Math.sin(theta)
    }
  }
}
