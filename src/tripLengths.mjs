// Tổng được làm tròn đến mét. Hiển thị từng chặng theo chiều dài hình học
// để cùng một buồng thang luôn có cùng cao độ, kể cả khi đảo chiều.
const format=new Intl.NumberFormat('vi-VN',{maximumFractionDigits:1})
export const metersText=value=>format.format(value)
export function lengthOf(step){
  if(!step.points?.length)return step.meters
  return step.points.slice(1).reduce((s,[x,z,y=0],i)=>{
    const [a,b,h=0]=step.points[i]
    return s+Math.hypot(x-a,z-b,y-h)
  },0)
}

export function modelLengths(route){
  const lengths=route.steps.map(lengthOf)
  const sum=fn=>lengths.reduce((n,x,i)=>n+(fn(route.steps[i])?x:0),0)
  return {
    lengths,
    outside:sum(s=>s.kind==='outside'),
    model:sum(s=>s.kind!=='outside'),
    lift:sum(s=>s.kind==='lift')
  }
}
