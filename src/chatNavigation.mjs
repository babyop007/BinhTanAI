// Chuyển hai mã địa điểm giữa câu trả lời, danh mục và bản đồ.
// Không lưu vị trí, câu hỏi hay ngữ cảnh hội thoại trong bộ nhớ lâu dài.
export function selectionFor(reply) {
  if (!reply) return null
  const {route,ctx}=reply
  const trip=ctx?.trip
  if (!trip&&!route&&!ctx?.dept) return null
  const from=route?.from||trip?.start||''
  const to=route?.to||trip?.goal||(ctx?.dept?'khoa:'+ctx.dept:'')
  const wheelchair=!!(route?.wheelchair??trip?.wheelchair)
  // Không dùng lại kết quả tra một nơi nếu đã có đủ hai mốc.
  if (route&&route.from===from&&route.to===to&&route.wheelchair===wheelchair) return route
  return {from,to,wheelchair}
}

export function openSelection(requested,reply) {
  const known=selectionFor(reply)
  if (!requested) return reply?.route||reply?.ctx?.trip?known:null
  // Từ danh mục chỉ chuyển tới một khoa mới. Giữ điểm đi của lượt gần nhất.
  if (!requested.from&&requested.to&&known?.from&&!requested.atlas) {
    return {from:known.from,to:requested.to,wheelchair:requested.wheelchair??known.wheelchair}
  }
  return requested
}

// Phiên cũ chỉ truyền các mã trên bản đồ nội bộ qua phần sau dấu #.
// Trình duyệt không gửi phần này cho máy chủ. Xóa ngay sau khi đọc.
const isNode=id=>typeof id==='string'&&/^(?:khoa:)?[a-zA-Z][a-zA-Z0-9-]{0,45}$/.test(id)
export function mapLink(selection,kiosk=false) {
  const url=new URL('http://127.0.0.1:8768/?view=map')
  if(kiosk)url.searchParams.set('kiosk','1')
  const ids=new URLSearchParams()
  if(isNode(selection?.from))ids.set('from',selection.from)
  if(isNode(selection?.to))ids.set('to',selection.to)
  if(ids.size&&selection?.wheelchair===true)ids.set('wheel','1')
  url.hash=ids.toString()
  return url.href
}

export function takeSelection(location,history) {
  if(!location.hash||new URLSearchParams(location.search).get('view')!=='map')return null
  const ids=new URLSearchParams(location.hash.slice(1))
  if(!ids.has('from')&&!ids.has('to'))return null
  history.replaceState(history.state,'',location.pathname+location.search)
  const node=key=>isNode(ids.get(key))?ids.get(key):''
  return {from:node('from'),to:node('to'),wheelchair:ids.get('wheel')==='1'}
}

// Các phiên máy chủ cũ chưa biết cách viết tắt “t ở” và “cổng số một”.
// Chỉ đổi cách viết điểm đi, không gửi lại một câu hỏi thứ hai.
export function navigationQuestion(q,ctx={}) {
  const text=q.normalize('NFC').replace(/[\u200b\u2060\ufeff]/gu,'')
  // Gấp dấu từng ký tự sau NFC để chỉ số khớp với văn bản gốc.
  const folded=text.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d')
  if(folded.length!==text.length)return q
  const origin=/^(?:(?:hien tai|bay gio)\s+)?(?:(?:t|toi|tui|minh|em|chau)\s+)?(?:dang\s+)?(?:dung\s+|ngoi\s+)?(?:(?:o|tai|tu)\s+)?cong\s+(?:chinh|chanh|(?:so\s+)?(?:mot|01|1))\b/.exec(folded)
  if(!origin||/\b(?:khong phai|hoac|hay la|la gi)\b/.test(folded))return q
  const tail=folded.slice(origin[0].length)
  const alone=/^(?:\s+(?:ne|a|nhe))?[.! ]*$/.test(tail)
  if(alone&&ctx.trip&&/^cong\s/.test(folded))return q
  if(!alone&&!/^[\s,.]*(?:(?:t|toi|minh|em)\s+)?(?:muon|can|den|toi|sang|qua|di|xin chi|chi duong)\b/.test(tail))return q
  let sent='Tôi đang ở cổng chính'+text.slice(origin[0].length)
  if(/\bkhoa\s+.+\s+de kham benh[.!? ]*$/.test(tail))
    sent=sent.replace(/\s+(?:để|de) (?:khám|kham) (?:bệnh|benh)[.!? ]*$/iu,'')
  return sent.length<=400?sent:q
}
