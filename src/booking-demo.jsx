import React,{useState} from 'react'
import QRCode from 'qrcode'
import {CalendarDays} from 'lucide-react'
export function BookingDemo({dept,date,today,app}){
 const [slot,set]=useState('08:00'),[err,say]=useState(''),[qr,pic]=useState('')
 const schedule=['08:00','09:00','10:00','13:30','14:30']
 const old=app.booking
 async function reserve(){
   if(!date||date<today)return say('Chọn ngày dự kiến từ hôm nay trở đi ở đầu trang.')
   if(new Date(date+'T'+slot+':00+07:00').getTime()<Date.now())return say('Giờ mô phỏng này đã qua. Hãy chọn giờ hoặc ngày khác.')
   const id=old?.id||'DEMO-'+crypto.randomUUID().slice(0,8).toUpperCase()
   const item={date,dept,slot,id}
   const code=await QRCode.toDataURL('DEMO ONLY / KHÔNG CÓ GIÁ TRỊ KHÁM BỆNH / '+[id,dept,date,slot].join(' · '),{width:220,margin:2})
   app.updateBooking({...item,code})
   say(old?'Đã cập nhật giờ mô phỏng.':'Đã tạo phiếu thử trong tab này.')
 }
 return <details className="doc"><summary><b>Thử đặt, đổi và hủy lịch giả lập</b><CalendarDays size={18}/></summary>
 <div className="notice">Dữ liệu mô phỏng. Không gửi đến bệnh viện, không có giá trị khám bệnh. Phiếu sẽ mất khi tải lại trang hoặc bắt đầu cuộc trò chuyện mới.</div>
 <p>Chọn ngày ở đầu trang rồi chọn giờ mẫu cho {dept}.</p><div className="wrap">{schedule.map(x=><button className={'chip '+(x===slot?'active':'')} disabled={x==='10:00'} key={x} onClick={()=>set(x)}>{x}{x==='10:00'?' · Hết chỗ':''}</button>)}</div>
 <div className="wrap"><button className="outline" onClick={reserve}>{old?'Đổi lịch mẫu':'Tạo phiếu mẫu'}</button>{old&&<button className="outline" onClick={()=>{app.updateBooking(null);say('Đã hủy phiếu mô phỏng.')}}>Hủy phiếu mẫu</button>}</div>
 <p role="status">{err}</p>{old&&<div className="qr"><h4>{old.id} · {old.dept}</h4><p>{old.date.split('-').reverse().join('/')} · {old.slot}</p><img alt="Mã QR mô phỏng" src={old.code} width="175"/><small>PHIẾU MẪU · Không có giá trị khám bệnh</small></div>}</details>
}
