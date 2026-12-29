import {lengthOf,metersText} from './tripLengths.mjs'
// Giữ nguyên dữ liệu gốc cho trang kiểm chứng.
const footers = new Set([
  '(Nguồn dữ liệu mẫu — chưa được bệnh viện phê duyệt.)',
  'Từ điển tham khảo, chưa được bệnh viện phê duyệt.'
])
const sampleLabel = 'Dữ liệu mẫu (chưa được bệnh viện phê duyệt)'

export function replyView(reply) {
  if (reply.route&&!reply.route.atlas) return {...reply,text:'Phiên này còn dùng sơ đồ thử nghiệm. Mở phiên bản có dữ liệu khuôn viên để tra đường.'}
  if(reply.route?.reason==='simulation'){
    const r=reply.route
    const lines=r.steps.map((st,i)=>(i+1)+'. '+st.fromLabel+' → '+st.toLabel+' ('+metersText(lengthOf(st))+' m). '+st.instruction)
    return {...reply,text:[r.summary,...lines].join('\n')}
  }
  if (!reply.sample) return reply
  const lines = (reply.text || '').trimEnd().split(/\r?\n/)
  if (footers.has(lines.at(-1).trim())) lines.pop()
  const text = lines.join('\n').trimEnd().replaceAll('VNeID (mẫu)', 'VNeID')
  const source = reply.source === sampleLabel ? '' :
    reply.source?.replace(sampleLabel + ' · ', '')
  return {...reply, text, source}
}
