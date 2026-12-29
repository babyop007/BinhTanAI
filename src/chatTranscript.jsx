import React from 'react'
import {Clock3, LoaderCircle, RotateCcw} from 'lucide-react'
import {Reply} from './common'

function Status({turn, queue}) {
  if (turn.status === 'failed') {
    return <div className="turnStatus failed" role="alert">
      <span>{turn.error}</span>
      {turn.hidden ? <span>Hãy nhập lại câu hỏi đã bỏ thông tin cá nhân.</span> :
        <button type="button" onClick={() => queue.retry(turn.id)}>
          <RotateCcw size={15}/>Gửi lại
        </button>}
    </div>
  }
  const sending = turn.status === 'sending'
  return <div className="turnStatus" role="status">
    {sending ? <LoaderCircle size={16} className="fetching"/> : <Clock3 size={15}/>}
    {sending ? 'Đang tra cứu…' : 'Đang chờ trả lời'}
  </div>
}

export function ChatTranscript({messages, app, queue}) {
  return <div className="content messages" role="log" aria-label="Cuộc trò chuyện" aria-live="polite">
    {messages.map(turn => <section key={turn.id} data-status={turn.status}>
      <div className="me">{turn.text}</div>
      {turn.r ? <>
        <Reply r={turn.r} app={app} query={turn.hidden ? '' : turn.text} active={turn.id===messages.at(-1)?.id}/>
        {turn.r.related?.map((item,i) => <Reply key={i} r={item} app={app}/>)}
      </> : <Status turn={turn} queue={queue}/>}
    </section>)}
  </div>
}
