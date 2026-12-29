import React,{useEffect,useState,useRef} from 'react'
import QRCode from 'qrcode'
import jsQR from 'jsqr'
import {QrCode, Camera, Printer, Volume2, Download} from 'lucide-react'
import {graphKey} from './navigation'
export function Scan({graph,start,from}){
 const [code,image]=useState(null),[msg,say]=useState(''),[camera,show]=useState(false),video=useRef()
 const key=graphKey(graph)
 useEffect(()=>{let mounted=true;image(null);if(from)QRCode.toDataURL(key+from,{margin:3,width:288}).then(x=>{if(mounted)image(x)});return ()=>{mounted=false}},[key,from])
 function read(img,w,h){
  const factor=Math.min(1,1050/Math.max(w,h)),canvas=document.createElement('canvas')
  canvas.width=Math.round(w*factor);canvas.height=Math.round(h*factor)
  const ctx=canvas.getContext('2d',{willReadFrequently:true})
  ctx.drawImage(img,0,0,canvas.width,canvas.height)
  const result=jsQR(ctx.getImageData(0,0,canvas.width,canvas.height).data,canvas.width,canvas.height)
  if(!result)return false
  const node=graph.nodes.find(n=>key+n.id===result.data)
  show(false)
  if(!node)say('QR không thuộc sơ đồ đang mở. Hãy kiểm tra lại điểm xuất phát.')
  else{start(node.id);say('Đã chọn '+node.label)}
  return true
 }
 useEffect(()=>{
  if(!camera)return
  let stop=false,media,clock
  async function run(){
    try{
     media=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'}}})
     if(stop){media.getTracks().forEach(t=>t.stop());return}
     video.current.srcObject=media
     await video.current.play()
     if(!stop)clock=setInterval(()=>{let v=video.current;if(v?.videoWidth)read(v,v.videoWidth,v.videoHeight)},500)
    }catch{if(!stop){show(false);say('Không mở được camera. Có thể chọn ảnh mã QR.')}}
  }
  run()
  return ()=>{stop=true;clearInterval(clock);media?.getTracks().forEach(t=>t.stop())}
 },[camera,key])
 async function upload(e){
  const file=e.target.files[0];if(!file)return
  e.target.value='';show(false)
  try{
   if(file.size>8000000)throw Error()
   let img=await createImageBitmap(file)
   if(!read(img,img.width,img.height))say('Không đọc được QR. Vui lòng thử ảnh rõ hơn.')
   img.close()
  }catch{say('Dùng ảnh PNG hoặc JPEG dưới 8 MB.')}
 }
 return <details className="doc" onToggle={e=>{if(!e.target.open)show(false)}}><summary><b>Quét và in QR điểm xuất phát</b><QrCode size={18}/></summary>
 <p>Chỉ dùng QR định vị của sơ đồ đang mở. Ảnh được đọc trong trình duyệt.</p>
 <div className="wrap"><button className="outline" onClick={()=>show(!camera)}><Camera size={16}/>{camera?'Tắt camera':'Quét camera'}</button>
 <label className="outline">Đọc ảnh QR<input hidden type="file" accept="image/png,image/jpeg" onChange={upload}/></label></div>
 {camera&&<video muted playsInline ref={video} style={{maxWidth:'100%'}}/>}
 {msg&&<p role="status">{msg}</p>}
 {from&&code&&<div className="qr printQR"><img width={172} src={code} alt="QR định vị"/><b>{graph.nodes.find(n=>n.id===from)?.label}</b><small>{graph.name} · Chỉ thử nghiệm</small>
 <div className="wrap"><a href={code} className="outline" download={'QR-'+from+'.png'}><Download size={16}/>Tải QR</a><button className="outline" onClick={()=>window.print()}><Printer size={16}/>In mã</button></div></div>}
 </details>
}
