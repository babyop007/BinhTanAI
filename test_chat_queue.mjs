import test from 'node:test'
import assert from 'node:assert/strict'
import {setImmediate as tick} from 'node:timers/promises'
import {ChatQueue} from './src/chatQueue.mjs'

function gate() {
  let resolve, reject
  const promise = new Promise((ok, fail)=>{resolve=ok;reject=fail})
  return {promise, resolve, reject}
}
const reply = (text,ctx={}) => ({text,ctx,intent:'guide'})

test('Giữ cả đợt 50 lượt và chuyển ngữ cảnh đúng thứ tự', async () => {
  const first = gate(), actual = []
  let ui
  const queue = new ChatQueue(async ({q,ctx})=>{
    actual.push([q,ctx])
    if (q === '1') await first.promise
    return reply('đáp '+q,{flow:'lab',dept:q})
  },rows=>{ui=rows})
  const batch = Array.from({length:50},(_,i)=>String(i+1))
  queue.enqueue('  ')
  for (const text of batch) queue.enqueue(text, {lab:[0,2]})
  await tick()
  assert.deepEqual(ui.map(row=>row.text),batch)
  assert.equal(actual.length,1)
  assert.equal(ui[0].status,'sending')
  assert.ok(ui.slice(1).every(t=>t.status==='waiting'))
  first.resolve()
  await queue.tail
  assert.deepEqual(actual.map(([q])=>q),batch)
  assert.deepEqual(ui.map(row=>row.r.text),batch.map(q=>'đáp '+q))
  assert.equal(new Set(ui.map(row=>row.id)).size, 50)
  for (let i=1;i<50;i++) assert.deepEqual(actual[i][1],{flow:'lab',dept:String(i),done:[0,2]})
})

test('Câu trùng nhau vẫn có phản hồi riêng. Thông tin cá nhân không xuất hiện trên màn hình trong khi chờ',async()=>{
  const values=[]
  const queue = new ChatQueue(async({q})=>reply(q.includes('@')?'giấu':'ok'), rows=>values.push(JSON.stringify(rows)))
  queue.enqueue('a@b.vn')
  queue.enqueue('BHYT')
  queue.enqueue('BHYT')
  await queue.tail
  assert.equal(queue.rows.length,3)
  assert.ok(values.every(v=>!v.includes('a@b.vn')))
})

test('Không chặn câu sau khi hết thời gian chờ hoặc máy chủ trả lỗi',async()=>{
  const seen = []
  const queue = new ChatQueue(({q},signal)=>{
    seen.push(q)
    if(q==='kẹt') return new Promise(()=>{})
    if(q==='lỗi') throw new Error('Lỗi')
    return reply('ổn')
  },()=>{},25)
  for(const q of ['kẹt','lỗi','câu sau']) queue.enqueue(q)
  await queue.tail
  assert.deepEqual(seen,['kẹt','lỗi','câu sau'])
  assert.deepEqual(queue.rows.map(t=>t.status),['failed','failed','answered'])
  assert.match(queue.rows[0].error,/thời gian chờ/)
  assert.equal(queue.active.size,0)
})

test('Gửi lại đúng ô, dùng ngữ cảnh gốc, không ghi đè chủ đề mới',async()=>{
  const calls=[]
  const retry=gate()
  const queue=new ChatQueue(({q,ctx})=>{
    calls.push([q,ctx.dept])
    if(q==='ở đâu') {
      if(calls.length===2)throw new Error('mất mạng')
      return retry.promise
    }
    return reply(q,{dept:q})
  },()=>{})
  queue.enqueue('imaging')
  const failed=queue.enqueue('ở đâu')
  queue.enqueue('lab')
  await queue.tail
  queue.retry(failed)
  queue.retry(failed)
  retry.resolve(reply('đáp án cũ',{dept:'imaging'}))
  await tick()
  queue.enqueue('giờ khám')
  await queue.tail
  assert.deepEqual(calls,[['imaging',undefined],['ở đâu','imaging'],['lab',undefined],['ở đâu','imaging'],['giờ khám','lab']])
  assert.equal(queue.rows[1].r.text,'đáp án cũ')
  assert.equal(queue.rows.length,4)
})

test('Cấp cứu đi ngay, trả đúng ô và không bị câu đến trước gắn nhầm ngữ cảnh',async()=>{
  const first=gate(),calls=[]
  const queue = new ChatQueue(({q,ctx})=>{
    calls.push([q,ctx.dept])
    return q==='chậm' ? first.promise : reply(q)
  },()=>{})
  queue.enqueue('chậm')
  await tick()
  queue.enqueue('Tôi khó thở')
  queue.enqueue('tiếp theo')
  await tick()
  assert.deepEqual(calls.map(x=>x[0]),['chậm','Tôi khó thở'])
  assert.equal(queue.rows[1].r.text,'Tôi khó thở')
  first.resolve(reply('xong',{dept:'pedi'}))
  await queue.tail
  assert.deepEqual(calls[2],['tiếp theo',undefined])
})

test('Xóa giữa đợt hủy các lượt chưa xong. Kết quả đến muộn không trở lại',async()=>{
  let signal
  const old=gate(),called=[]
  const queue=new ChatQueue(({q,ctx},s)=>{
    called.push(q)
    if(q==='cũ'){signal=s;return old.promise}
    return reply('mới')
  },()=>{})
  queue.enqueue('cũ')
  queue.enqueue('đang đợi')
  const oldTail=queue.tail
  await tick()
  queue.clear()
  assert.ok(signal.aborted)
  queue.enqueue('mới')
  old.resolve(reply('cũ'))
  await Promise.all([queue.tail,oldTail])
  assert.deepEqual(called,['cũ','mới'])
  assert.deepEqual(queue.rows.map(t=>t.r.text),['mới'])
})
