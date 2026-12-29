// Dữ liệu của một cửa sổ trò chuyện chỉ nằm trong bộ nhớ của trang.
const personal = /(?:\d[\s.-]?){9,}|[\w.+-]+@[\w.-]+\.\w+/
const urgent = /\b(?:cap cuu|khan cap|nguy hiem tinh mang|kho tho|khong tho duoc|ngung tho|bat tinh|dau nguc|chay mau (?:nhieu|khong cam)|dot quy|ngat xiu|co giat|tu tu)\b/

function needsPriority(text) {
  // Chỉ quyết định thứ tự gửi. Máy chủ vẫn kiểm tra nguyên văn mọi câu hỏi.
  return urgent.test(text.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
    .replaceAll('đ','d').replace(/[^a-z0-9]+/g,' '))
}

export const isPending = turn => turn.status === 'waiting' || turn.status === 'sending'

export class ChatQueue {
  constructor(request, publish, timeout = 25000) {
    this.request = request
    this.publish = publish
    this.timeout = timeout
    this.nextId = 0
    this.version = 0
    this.active = new Set()
    this.rows = []
    this.tail = Promise.resolve({})
  }

  clear() {
    this.version++
    this.tail = Promise.resolve({})
    this.active.forEach(controller => controller.abort())
    this.rows = []
    this.publish(this.rows)
  }

  update(id, changes) {
    this.rows = this.rows.map(row => row.id === id ? {...row, ...changes} : row)
    this.publish(this.rows)
  }

  enqueue(value, progress = {}) {
    const q = value?.trim()
    if (!q) return
    const id = ++this.nextId
    const version = this.version
    const hidden = personal.test(q)
    const text = hidden ? '[Đã ẩn thông tin]' : q
    // Chỉ thu gọn lịch sử giữa các đợt gửi, không loại một lượt đang chờ.
    if (!this.rows.some(isPending)) this.rows = this.rows.slice(-29)
    this.rows = [...this.rows, {id, text, hidden, status:'waiting'}]
    this.publish(this.rows)

    const previous = this.tail
    if (needsPriority(q)) {
      // Gửi ngay nhưng vẫn gắn kết quả với đúng câu, kể cả khi đến trước.
      const priority = this.run(id, q, {}, version)
      this.tail = Promise.all([previous, priority]).then(([,ctx]) => ctx)
    } else {
      this.tail = previous.then(ctx => {
        if (version !== this.version) return {}
        return this.run(id, q, {...ctx, done:progress[ctx.flow] || []}, version)
      })
    }
    return id
  }

  retry(id) {
    const row = this.rows.find(item => item.id === id)
    if (!row || row.status !== 'failed' || row.hidden) return
    const again = this.run(id, row.text, row.retryContext, this.version)
    // Gửi lại một lượt cũ không được làm thay đổi chủ đề của các lượt mới.
    if (this.rows.at(-1).id === id) this.tail = Promise.all([this.tail, again]).then(([,ctx]) => ctx)
  }

  async run(id, q, ctx, version) {
    this.update(id, {status:'sending', error:null, retryContext:null})
    const controller = new AbortController()
    const {signal} = controller
    this.active.add(controller)
    const timer = setTimeout(() => controller.abort(), this.timeout)
    try {
      const cancelled = new Promise((_, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason), {once:true})
      })
      const r = await Promise.race([this.request({q, ctx}, signal), cancelled])
      if (version !== this.version) return {}
      if (!r || typeof r.text !== 'string') throw new Error('Phản hồi không hợp lệ')
      const redact = r.intent === 'private' ? {text:'[Đã ẩn thông tin]', hidden:true} : {}
      this.update(id, {status:'answered', r, ...redact})
      return r.ctx || {}
    } catch {
      if (version === this.version) {
        const error = signal.aborted ? 'Đã quá thời gian chờ.' : 'Chưa nhận được phản hồi.'
        this.update(id, {status:'failed', error, retryContext:ctx})
      }
      return {}
    } finally {
      clearTimeout(timer)
      this.active.delete(controller)
    }
  }
}
