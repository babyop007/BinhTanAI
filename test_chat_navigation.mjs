import assert from 'node:assert/strict'
import test from 'node:test'
import {ChatQueue} from './src/chatQueue.mjs'
import {mapLink,navigationQuestion,openSelection,selectionFor,takeSelection} from './src/chatNavigation.mjs'

const query='t đang đứng ở cổng chính muốn tới khoa mắt'
const trip={start:'cong-chinh',goal:'khoa:eye',wheelchair:false}
const points={from:trip.start,to:trip.goal,wheelchair:false}
const reply={intent:'route',ctx:{trip},route:{...points,atlas:true,distance:60}}

test('Câu đầu giữ hai điểm, chỉ gửi một lần, không thay đổi câu hiển thị',async()=>{
  const requests=[]
  const chat=new ChatQueue(async({q,ctx})=>{
    requests.push(navigationQuestion(q,ctx))
    return {...reply,text:'Tuyến đường'}
  },()=>{})
  chat.enqueue(query)
  await chat.tail
  assert.deepEqual(requests,['Tôi đang ở cổng chính muốn tới khoa mắt'])
  assert.equal(chat.rows[0].text,query)
  assert.equal(openSelection(undefined,chat.rows[0].r),reply.route)
  assert.equal(openSelection(reply.route,reply),reply.route)
  chat.clear()
  assert.equal(openSelection(undefined,chat.rows.at(-1)?.r),null)
})

test('Không gán cổng chính nếu thiếu điểm, có hai lựa chọn hoặc khi cổng là đích',()=>{
  for(const q of ['muốn tới khoa mắt','Tôi từ khoa Mắt tới cổng chính','t ở cổng chính hoặc cổng tây',
    't ở cổng 2 muốn tới khoa mắt','Cổng chính ở đâu?', 'Cổng chính mở lúc nào?', 'Ở cổng 12 đến khoa Mắt'])
    assert.equal(navigationQuestion(q),q)
  assert.equal(navigationQuestion('cổng chính',{trip:{start:'khoa:eye'}}),'cổng chính')
  for(const q of ['t ở cổng chính','cổng chính','t o cong chanh','t đứng ở cổng số một'])
    assert.equal(navigationQuestion(q),'Tôi đang ở cổng chính')
  assert.equal(navigationQuestion(query.normalize('NFD')),navigationQuestion(query))
  assert.match(navigationQuestion('t đang đứng ở cổng chính muốn tới khoa Mắt để khám bệnh'),/tới khoa Mắt$/)
  assert.match(navigationQuestion('t đang đứng ở cổng chính muốn tới khoa Mắt 0912345678'),/0912345678/)
})

test('Danh mục giữ điểm đi nếu câu trước đã nêu vị trí, không dùng kết quả của khoa khác',()=>{
  const incomplete={ctx:{trip},route:{from:'',to:'khoa:eye',atlas:true,reason:'directory'}}
  assert.deepEqual(selectionFor(incomplete),points)
  assert.deepEqual(openSelection({from:'',to:'khoa:lab'},reply),{...points,to:'khoa:lab'})
  assert.equal(openSelection(undefined,{intent:'greet',ctx:{}}),null)
  assert.equal(selectionFor({ctx:{dept:'eye'}}).from,'')
  assert.equal(selectionFor({ctx:{trip:{start:'cong-chinh',goal:''}}}).to,'')
})

test('Liên kết từ bản cũ chỉ chuyển mã điểm và tùy chọn xe lăn, rồi xóa phần sau dấu #',()=>{
  for(const wheelchair of [true,false]){
    const selection={...points,wheelchair}
    const url=new URL(mapLink({...selection,q:'Khách thử nghiệm',text:'Tin nhắn riêng'},true))
    assert.equal(url.search,'?view=map&kiosk=1')
    assert.deepEqual([...new URLSearchParams(url.hash.slice(1)).keys()],wheelchair?['from','to','wheel']:['from','to'])
    const history={replaceState(_,__,path){this.path=path}}
    assert.deepEqual(takeSelection(url,history),selection)
    assert.equal(history.path,'/?view=map&kiosk=1')
  }
  assert.equal(new URL(mapLink({from:'nhập tên của tôi',to:'https://example.org'})).hash,'')
})
