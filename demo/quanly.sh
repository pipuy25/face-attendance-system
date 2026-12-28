#!/usr/bin/env bash
set -e
cat > /tmp/quanly.html <<'HET_HTML'
<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quản lý công</title><link rel="icon" href="data:,">
<style>
body{font:15px system-ui,sans-serif;background:#07111c;color:#e8f1f8;margin:0;padding:24px;max-width:1100px;margin:auto}
a{color:#19d3b5}.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:end;background:#ffffff0c;padding:14px;border-radius:14px}
label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:#a9bfd1}
input,button{font:inherit;padding:8px 10px;border-radius:8px;border:1px solid #ffffff25;background:#0b1a28;color:inherit;color-scheme:dark}
button{background:#19d3b5;color:#04221d;font-weight:700;border:0;cursor:pointer}
table{width:100%;border-collapse:collapse;margin-top:16px}th,td{padding:9px;border-bottom:1px solid #ffffff18;text-align:left}
th{color:#8aa3b8;font-size:13px}.ok{color:#5ff0d8}.warn{color:#fbbf24}#msg{margin-top:12px}
</style></head><body>
<h1>Quản lý công</h1><p><a href="/">← Về trang chấm công</a></p>
<div class="bar">
<label>Khóa quản trị<input id="key" type="password" autocomplete="off"></label>
<label>Từ ngày<input id="from" type="date"></label><label>Đến ngày<input id="to" type="date"></label>
<label>Giờ vào ca<input id="start" type="time" value="08:00"></label><label>Giờ tan ca<input id="end" type="time" value="17:00"></label>
<label>Cho trễ (phút)<input id="grace" type="number" min="0" value="10" style="width:80px"></label>
<button id="load">Xem</button><button id="csv">Xuất Excel</button></div>
<div id="msg"></div>
<table><thead><tr><th>Ngày</th><th>Mã</th><th>Họ tên</th><th>Giờ vào</th><th>Giờ ra</th><th>Tổng giờ</th><th>Trạng thái</th></tr></thead><tbody id="rows"></tbody></table>
<p style="color:#8aa3b8;font-size:13px">Trạng thái tính trên giao diện theo ca nhập ở trên. Vắng = nhân viên đang làm nhưng không có lượt chấm trong ngày. Chưa hỗ trợ ca qua đêm và nghỉ phép.</p>
<script>
const $=id=>document.getElementById(id),TZ='Asia/Ho_Chi_Minh';
const today=()=>new Date().toLocaleDateString('en-CA',{timeZone:TZ});
$('from').value=$('to').value=today();
let data=[];
const hm=t=>t?new Date(t).toLocaleTimeString('en-GB',{timeZone:TZ,hour:'2-digit',minute:'2-digit'}):'';
const mins=s=>{const[h,m]=s.split(':').map(Number);return h*60+m};
function row(d){
 if(d.absent)return[d.work_date,d.employee_code,d.employee_name,'','','','Vắng'];
 const i=hm(d.check_in_at),o=hm(d.check_out_at),st=[];
 if(i&&mins(i)>mins($('start').value)+Number($('grace').value))st.push('Đi muộn '+(mins(i)-mins($('start').value))+' phút');
 if(o&&mins(o)<mins($('end').value))st.push('Về sớm '+(mins($('end').value)-mins(o))+' phút');
 if(!o)st.push(d.work_date<today()?'Quên chấm ra':'Chưa chấm ra');
 const h=d.check_in_at&&d.check_out_at?((new Date(d.check_out_at)-new Date(d.check_in_at))/36e5).toFixed(2):'';
 return[d.work_date,d.employee_code,d.employee_name,i,o,h,st.join(', ')||'Đúng giờ']
}
function render(){
 $('rows').replaceChildren(...data.map(d=>{const tr=document.createElement('tr');row(d).forEach((v,k)=>{const td=document.createElement('td');td.textContent=v||'—';if(k===6)td.className=v==='Đúng giờ'?'ok':'warn';tr.append(td)});return tr}));
}
$('load').onclick=async()=>{
 $('msg').textContent='Đang tải...';
 try{
  const r=await fetch(`/api/v1/attendance/history?date_from=${$('from').value}&date_to=${$('to').value}`,{headers:{'X-Admin-Key':$('key').value}});
  if(r.status===401||r.status===403)throw new Error('Sai khóa quản trị');
  if(!r.ok)throw new Error('Máy chủ trả lỗi '+r.status);
  data=await r.json();let note='';
  const day=$('from').value;
  if(day===$('to').value&&day<=today()){
   const e=await fetch('/api/v1/employees?active_only=true',{headers:{'X-Admin-Key':$('key').value}});
   if(!e.ok)throw new Error('Không lấy được danh sách nhân viên');
   const came=new Set(data.filter(d=>d.check_in_at).map(d=>d.employee_code)),had=new Set(data.map(d=>d.employee_code));
   const absent=(await e.json()).filter(p=>!had.has(p.code)).map(p=>({absent:true,work_date:day,employee_code:p.code,employee_name:p.full_name}));
   data=data.concat(absent);note=` · Đã chấm vào: ${came.size} · Vắng: ${absent.length}`
  }else note=' · Chọn cùng một ngày ở hai ô để xem người vắng';
  render();$('msg').textContent=data.length+' dòng'+note
 }catch(e){data=[];render();$('msg').textContent=e.message}
};
for(const id of['start','end','grace'])$(id).onchange=render;
$('csv').onclick=()=>{
 if(!data.length)return $('msg').textContent='Bấm Xem trước, khi có dữ liệu mới xuất được';
 const cell=v=>{v=String(v??'');if(/^[=+\-@]/.test(v))v="'"+v;return'"'+v.replace(/"/g,'""')+'"'};
 const lines=[['Ngày','Mã','Họ tên','Giờ vào','Giờ ra','Tổng giờ','Trạng thái'],...data.map(row)].map(r=>r.map(cell).join(','));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.join('\r\n')],{type:'text/csv'}));
 a.download='bang-cong.csv';a.click();URL.revokeObjectURL(a.href)
};
</script></body></html>
HET_HTML
docker cp /tmp/quanly.html web:/usr/share/nginx/html/quanly.html
docker exec web chmod 644 /usr/share/nginx/html/quanly.html
echo "XONG. Mo trang cham cong roi them /quanly.html vao cuoi dia chi."
