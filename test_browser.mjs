import {makeCalendar} from './src/calendar.mjs'
import {findRoute,validateGraph} from './src/wayfinder.mjs'
import assert from 'node:assert/strict'
import {replyView} from './src/replyView.mjs'
const note='(Nguồn dữ liệu mẫu — chưa được bệnh viện phê duyệt.)'
const sourceLabel='Dữ liệu mẫu (chưa được bệnh viện phê duyệt)'
const sample={sample:true,source:sourceLabel,text:'VNeID (mẫu). Dấu hiệu cần đến Cấp cứu ngay.\n'+note}
assert.equal(replyView(sample).text,'VNeID. Dấu hiệu cần đến Cấp cứu ngay.')
assert.equal(replyView(sample).source,'')
assert.equal(sample.source,sourceLabel)
assert.ok(sample.text.endsWith(note))
assert.equal(replyView({...sample,sample:false}).text,sample.text)
const term={sample:true,source:'https://medlineplus.gov/',text:'Lấy mẫu\r\n\r\nTừ điển tham khảo, chưa được bệnh viện phê duyệt.'}
assert.equal(replyView(term).text,'Lấy mẫu')
assert.equal(replyView(term).source,term.source)
assert.equal(replyView({...sample,text:'Vị trí là sơ đồ mẫu, hãy hỏi nhân viên để xác nhận.\n'+note}).text,'Vị trí là sơ đồ mẫu, hãy hỏi nhân viên để xác nhận.')
console.log('Reply formatting tests OK')
const base={day:'2028-02-29',time:'23:55',title:'Lịch cá nhân bác sĩ Phòng khám '.repeat(5)+'\nATTENDEE:xx',uid:'local-123'}
const file=makeCalendar(base)
assert.ok(file.includes('DTEND;TZID=Asia/Ho_Chi_Minh:20280301T002500'))
assert.ok(file.includes('TRIGGER:-PT60M'))
assert.ok(file.split('\r\n').every(l=>Buffer.byteLength(l)<=75))
assert.ok(!file.includes('\nATTENDEE:'))
assert.throws(()=>makeCalendar({...base,day:'2027-02-29'}))
assert.throws(()=>makeCalendar({...base,uid:'bad\nname'}))
const g={name:'Thử',nodes:['a','b','c'].map((id,i)=>({id,label:id,x:i,z:0,floor:i===0?0:1})),edges:[{a:'a',b:'b',meters:3,kind:'stairs'},{a:'b',b:'c',meters:1,kind:'walk'},{a:'a',b:'c',meters:6,kind:'lift',hint:'Lên',reverseHint:'Xuống'}]}
assert.equal(findRoute(g,'a','c').meters,4)
assert.equal(findRoute(g,'c','a',true).instructions[0],'Xuống')
assert.equal(findRoute(g,'a','c',true).instructions[0],'Lên')
assert.equal(findRoute(g,'a','a').meters,0)
assert.throws(()=>findRoute({...g,edges:g.edges.slice(0,2)},'a','b',true))
assert.throws(()=>validateGraph({...g,edges:[...g.edges,g.edges[0]]}))
assert.throws(()=>validateGraph({...g,nodes:[]}))
console.log('ICS and graph tests OK')
