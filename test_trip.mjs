import assert from 'node:assert/strict'
import test from 'node:test'
import {spawnSync} from 'node:child_process'
import {createTrip,geo,positionAt,advance,layout} from './src/tripState.js'
import {metersText,modelLengths} from './src/tripLengths.mjs'
import {replyView} from './src/replyView.mjs'

// Dùng chung dữ liệu với máy chủ, thử tất cả cặp điểm.
const res=spawnSync('python',['-B','-X','utf8','-c',[
  'import json,campus_atlas as a',
  'print(json.dumps([a.plan(x,y,False,dict(ok=x==y,steps=[],distance=0)) for x in a.PLACES for y in a.PLACES]))'
].join('\n')],{encoding:'utf8',maxBuffer:8*1024*1024})
assert.equal(res.status,0,res.stderr)
const routes=JSON.parse(res.stdout)
const route=(a,b)=>routes.find(r=>r.from===a&&r.to===b)

test('Mạng đường nội bộ và tuyến mô phỏng dùng đúng hình học',()=>{
  assert.equal(geo.units,'metres')
  assert.equal(geo.courts.length,2)
  assert.equal(geo.annexes.length,4)
  assert.ok(geo.closed.includes('6735777924'))
  const demo=route('cong-tay','khoa:general'),trip=createTrip(demo)
  assert.equal(demo.reason,'simulation')
  assert.equal(trip.meters,113)
  assert.equal(demo.outdoorMeters,68)
  assert.deepEqual(positionAt(trip,0).point,[...geo.points['5769581821'],0])
  assert.equal(positionAt(trip,1).point[2],layout.rise)
  assert.equal(positionAt(trip,7/113).index,1)
  assert.equal(trip.pins.at(-1).text,'Khoa Khám bệnh')
  const bad=structuredClone(demo)
  bad.steps[1].points.splice(1,2)
  assert.throws(()=>createTrip(bad))
  assert.throws(()=>createTrip({...demo,distance:68}))
  assert.throws(()=>createTrip({...demo,layoutVersion:99}))
  assert.throws(()=>createTrip({ok:true,from:'cong-chinh',to:'khoa:lab',distance:145}))
  const elevator=structuredClone(demo)
  elevator.steps.find(k=>k.kind==='lift').points[1][0]+=1
  assert.throws(()=>createTrip(elevator))
})

test('Tất cả các cặp điểm liên tục, đảo đúng hướng và không qua cổng hạn chế',()=>{
  const blocked=geo.points['6735777924']
  assert.equal(routes.length,784)
  for(const r of routes){
    const trip=createTrip(r),back=createTrip(route(r.to,r.from))
    assert.deepEqual(trip.points,[...back.points].reverse())
    assert.ok(!trip.points.some(([x,z])=>x===blocked[0]&&z===blocked[1]))
    assert.equal(!!trip.pieces.length,r.from!==r.to)
    assert.ok(trip.labels.every(l=>l.point.every(Number.isFinite)))
    if(r.from===r.to)continue
    assert.equal(trip.meters,r.distance)
    for(const k of [0,.12,.25,.5,.67,.81,1]){
      const a=positionAt(trip,k)
      assert.ok(a.point.every(Number.isFinite))
      assert.ok(Number.isFinite(a.walk)&&Number.isFinite(a.heading))
      assert.ok(Math.abs(a.meters-trip.meters*k)<1e-6)
    }
    let progress=0
    for(let i=0;i<130&&progress<1;i++){
      const next=advance(trip,progress,.5)
      assert.ok(next>progress)
      progress=next
    }
    assert.equal(progress,1)
  }
  assert.equal(createTrip(route('cong-chinh','khoa:lab')).meters,45)
  assert.equal(createTrip(route('cong-chinh','khoa:pediWard')).legs.filter(l=>l.kind==='bridge').length,1)
})

test('Cabin đi thẳng đứng, không bước chân khi đổi tầng',()=>{
  const trip=createTrip(route('khoa:lab','ho-so'))
  const ride=trip.pieces.find(p=>p.kind==='lift')
  const a=positionAt(trip,(ride.start+.25*ride.meters)/trip.meters)
  const b=positionAt(trip,(ride.start+.75*ride.meters)/trip.meters)
  assert.equal(a.walk,b.walk)
  assert.deepEqual(a.point.slice(0,2),b.point.slice(0,2))
  assert.equal(Math.round((b.point[2]-a.point[2])*10),41)
})

test('Hiển thị đúng chiều cao cabin theo tầng cho cả hai chiều',()=>{
  for(const data of routes.filter(r=>r.reason==='simulation')){
    const result=modelLengths(data)
    assert.equal(Math.round(result.outside+result.model),data.distance)
    const floorA=data.startInfo.simulation?.floor??0,floorB=data.goalInfo.simulation?.floor??0
    assert.equal(result.lift,Math.abs(floorA-floorB)*layout.rise)
    const text=replyView({route:data}).text
    for(const step of data.steps.filter(st=>st.kind==='lift')){
      const rise=metersText(Math.abs(step.floor-step.toFloor)*layout.rise)
      assert.ok(text.includes(step.fromLabel+' → '+step.toLabel+' ('+rise+' m)'))
    }
  }
})
