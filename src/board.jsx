import React,{useState,useEffect} from 'react'
import {FileDown,Upload,CalendarRange} from 'lucide-react'
import {Source,fold,api} from './common'
export const types={lich:'Lịch khám',gia:'Bảng giá',tin:'Thông báo',lienhe:'Danh bạ'}
const day=s=>s.split('-').reverse().join('/')
export function Listings({rows,app}){
 const [max,set]=useState(8)
 return <div className="listings">{rows.slice(0,max).map((r,i)=><div className="doc" key={i}>
  <small>{types[r.loai]} · {app.data.places.find(x=>x.id===r.khoa)?.title}</small>
  <b>{r.ten}</b>{r.loai==='gia'&&<strong> · {Number(r.gia_vnd).toLocaleString('vi-VN')} đ</strong>}
  <div>{r.loai==='lich'?day(r.tu_ngay)+' · '+r.gio_bat_dau+' – '+r.gio_ket_thuc:day(r.tu_ngay)+' – '+day(r.den_ngay)}</div>
  <span>{r.vi_tri}</span><Source url={r.nguon}/></div>)}
 {rows.length>max&&<button className="outline" onClick={()=>set(max+8)}>Xem thêm</button>}</div>
}
export function Board({app,booking=false,dept,date}){
 const [type,choose]=useState('lich'),[q,write]=useState(''),[key,set]=useState(''),[day,when]=useState('')
 const list=(app.data.feed||[]).filter(r=>r.loai===(booking?'lich':type)&&(!(booking?dept:key)||r.khoa===(booking?dept:key))&&(!(booking?date:day)||r.tu_ngay<=(booking?date:day)&&r.den_ngay>=(booking?date:day))&&fold(r.ten+' '+r.vi_tri).includes(fold(q)))
 if(booking)return list.length?<><b>Lịch tham khảo, không thể hiện chỗ trống</b><Listings rows={list} app={app}/></>:null
 return <><h2>Lịch khám và dịch vụ</h2><p>Chỉ hiển thị dữ liệu đã được duyệt trên máy này. Lịch không thể hiện số chỗ còn trống.</p>
 <div className="wrap">{Object.entries(types).map(([id,t])=><button className={'chip '+(type===id?'active':'')} key={id} onClick={()=>{choose(id);write('');when('')}}>{t}</button>)}</div>
 <div className="fields"><label>Khoa, phòng<select value={key} onChange={e=>set(e.target.value)}><option value="">Tất cả</option>{app.data.places.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label><label>Ngày cần xem<input type="date" value={day} onChange={e=>when(e.target.value)}/></label></div>
 <input placeholder="Tìm bác sĩ, dịch vụ, vị trí…" value={q} onChange={e=>write(e.target.value)}/>
 {list.length?<Listings rows={list} app={app}/>:<div className="paper"><h3>Chưa có dữ liệu khớp</h3><p>Vui lòng kiểm tra trực tiếp với bệnh viện. Bạn có thể mở kênh liên quan bên dưới.</p>
 <div className="wrap">{type==='lich'&&<button className="solid" onClick={()=>app.go('booking')}>Hướng dẫn đặt lịch</button>}{type==='gia'&&<a className="solid" href="https://bvbinhtan.vn/danh-muc/15" target="_blank" rel="noreferrer">Công khai giá của bệnh viện</a>}<a className="outline" href="tel:02866796256">CSKH · 028 6679 6256</a></div></div>}</>
}
export function FeedAdmin({app}){
 const [state,set]=useState(null),[msg,say]=useState('')
 async function refresh(){try{set(await api('feed'))}catch(e){say(e.message)}}
 useEffect(()=>{refresh()},[])
 async function upload(e){
   const f=e.target.files[0];if(!f)return
   let data=new FormData();data.append('file',f);e.target.value=''
   try{await api('feed-check',data);await refresh();say('Đã kiểm tra định dạng. Hãy đối chiếu từng dòng và nguồn trước khi duyệt.')}catch(e){say(e.message)}
 }
 async function commit(mode){
   if(!confirm(mode==='publish'?'Thay toàn bộ bảng đang hiển thị bằng bản đã kiểm tra?':'Ẩn tất cả dòng của bảng đang hiển thị?'))return
   try{await api('feed-'+mode,{rows:state.pending});say('Đã cập nhật trên máy này.');await refresh();app.reload()}catch(e){say(e.message)}
 }
 return <details className="doc"><summary><b>Nhập lịch bác sĩ, giá và thông báo</b><CalendarRange size={18}/></summary>
 <p>Chỉ dùng dữ liệu công khai. CSV UTF-8, tối đa 300 dòng. Không dùng bản xuất có dữ liệu người bệnh. Mỗi lần duyệt thay toàn bộ bảng trước.</p>
 <div className="wrap"><a className="outline" href="/api/template"><FileDown size={16}/>Tải mẫu CSV</a><label className="outline"><Upload size={16}/>Kiểm tra CSV<input type="file" hidden accept=".csv" onChange={upload}/></label></div>
 <small>Loại gồm lich, gia, tin, lienhe. Ngày YYYY-MM-DD. Lịch có ngày bắt đầu và kết thúc giống nhau, giờ HH:MM. Giá là số nguyên đồng. Tên và nguồn bắt buộc.</small>
 <details><summary>Mã khoa dùng trong tệp</summary>{app.data.places.map(p=><small key={p.id}>{p.id} · {p.title}</small>)}</details>
 {msg&&<p role="status">{msg}</p>}
 {state&&<><h4>Đang lưu · {state.published.length} dòng</h4>{state.published.length>0&&<button className="outline" onClick={()=>commit('withdraw')}>Thu hồi bảng</button>}
 {state.pending.length>0&&<><h4>Bản nháp · {state.pending.length} dòng</h4><Listings app={app} rows={state.pending}/><button className="solid" onClick={()=>commit('publish')}>Duyệt thay thế bảng</button></>}</>}</details>
}
