#!/usr/bin/env bash
set -e
F=/tmp/web-cham-cong/index.html
[ -f "$F.goc" ] || cp "$F" "$F.goc"
cat > "$F" <<'HET_HTML'
<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chấm công khuôn mặt</title><link rel="icon" href="data:,">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font:16px system-ui,sans-serif;color:#e8f1f8;background:radial-gradient(circle at 20% 0%,#14324a,#07111c 60%);min-height:100vh;padding:14px 24px}
header{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;gap:12px}
h1{font-size:22px}#server{font-size:13px;color:#8aa3b8}#clock{font-size:22px;font-variant-numeric:tabular-nums}
nav button,.seg button{background:#ffffff10;border:1px solid #ffffff20;color:inherit;padding:9px 20px;border-radius:999px;cursor:pointer;font:inherit}
nav button.on,.seg button.on{background:#19d3b5;color:#04221d;border-color:#19d3b5;font-weight:700}
main{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:18px;max-width:1280px;margin:auto}
.stage{position:relative;border-radius:22px;overflow:hidden;background:#000;aspect-ratio:16/9;align-self:start}
video,#overlay{position:absolute;inset:0;width:100%;height:100%;transform:scaleX(-1)}
#hint{position:absolute;left:50%;bottom:14px;transform:translateX(-50%);background:#06121ddd;padding:12px 24px;border-radius:999px;font-size:22px;font-weight:700;white-space:nowrap}
aside{display:flex;flex-direction:column;gap:12px}
.card{background:#ffffff0c;border:1px solid #ffffff18;border-radius:18px;padding:16px}
.lights{display:flex;gap:8px;flex-wrap:wrap}.lights span{font-size:13px;padding:5px 10px;border-radius:999px;background:#ffffff12;color:#8aa3b8}
.lights span.ok{background:#19d3b530;color:#5ff0d8}
#result{min-height:150px;text-align:center}#result b{display:block;font-size:28px;margin:8px 0}
#result.good{background:#12b76a30;border-color:#12b76a}#result.bad{background:#f7900930;border-color:#f79009}
input{width:100%;margin:5px 0;padding:10px;border-radius:10px;border:1px solid #ffffff25;background:#0b1a28;color:inherit;font:inherit}
.main-btn{width:100%;margin-top:8px;padding:12px;border:0;border-radius:12px;background:#19d3b5;color:#04221d;font:700 16px system-ui;cursor:pointer}
ul{list-style:none;font-size:14px}li{padding:5px 0;border-bottom:1px solid #ffffff14}
label{font-size:13px;color:#a9bfd1;display:block;margin-top:8px}label input{width:auto;margin-right:6px}
[hidden]{display:none!important}
@media(max-width:900px){main{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>Chấm công khuôn mặt</h1><div id="server">Đang kết nối...</div></div>
<nav><button id="tabK" class="on">Chấm công</button> <button id="tabE">Đăng ký</button></nav><div id="clock"></div></header>
<main>
<div class="stage"><video id="video" autoplay muted playsinline></video><canvas id="overlay"></canvas><div id="hint">Đang tải mô hình...</div></div>
<aside>
 <div class="card lights"><span id="lLight">Ánh sáng</span><span id="lPos">Vị trí</span><span id="lSharp">Độ nét</span><span id="lLive">Người thật</span></div>
 <section id="kiosk">
  <div class="seg card"><button id="bIn" class="on">Vào</button> <button id="bOut">Ra</button>
   <label><input type="checkbox" id="live" checked>Kiểm tra người thật</label></div>
  <div class="card" id="result" style="margin-top:12px">Đưa mặt vào camera để chấm công</div>
  <div class="card" style="margin-top:12px"><ul id="history"><li>Chưa có lượt nào</li></ul></div>
 </section>
 <section id="enroll" hidden><div class="card">
  <input id="key" type="password" placeholder="Khóa quản trị" autocomplete="off">
  <input id="code" placeholder="Mã nhân viên, ví dụ NV001"><input id="name" placeholder="Họ và tên">
  <label><input type="checkbox" id="agree">Tôi đồng ý cho hệ thống lưu đặc trưng khuôn mặt. Ảnh gốc không được lưu.</label>
  <button class="main-btn" id="start">Bắt đầu quét đăng ký</button>
  <p id="enrollMsg" style="margin-top:10px"></p></div></section>
</aside></main>
<script type="module">
const V='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0';
const MODEL='https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task';
// Ngưỡng chỉnh được
const C={ratio:1.3,minFace:.18,maxFace:.6,offCenter:.18,dark:60,bright:215,blur:6,front:.09,turn:.17};
const $=id=>document.getElementById(id);
const video=$('video'),overlay=$('overlay'),octx=overlay.getContext('2d');
const small=Object.assign(document.createElement('canvas'),{width:96,height:96});
const sctx=small.getContext('2d',{willReadFrequently:true});
let landmarker,mode='kiosk',action='in',state='idle',steps=[],stepStart=0,blink={},tries=0,holdFrom=0,goneFrom=0,shots=[],enrollStep=-1,epoch=0,lastT=-1,last={},prev=null;

setInterval(()=>$('clock').textContent=new Date().toLocaleTimeString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',hour12:false}),500);
async function ping(){try{const r=await fetch('/ready');const d=await r.json();$('server').textContent=r.ok?'Máy chủ sẵn sàng · '+d.recognizer:d.detail}catch{$('server').textContent='Không kết nối được máy chủ'}}
ping();setInterval(ping,10000);

const hint=t=>{if($('hint').textContent!==t)$('hint').textContent=t};
const light=(id,ok)=>$(id).classList.toggle('ok',!!ok);
function reset(){state='idle';steps=[];holdFrom=0;tries=0;light('lLive',false)}
function setMode(m){mode=m;epoch++;reset();shots=[];enrollStep=-1;$('kiosk').hidden=m!=='kiosk';$('enroll').hidden=m!=='enroll';
 $('tabK').classList.toggle('on',m==='kiosk');$('tabE').classList.toggle('on',m==='enroll');$('enrollMsg').textContent=''}
$('tabK').onclick=()=>setMode('kiosk');$('tabE').onclick=()=>setMode('enroll');
for(const [id,a] of [['bIn','in'],['bOut','out']])$(id).onclick=()=>{action=a;epoch++;reset();$('bIn').classList.toggle('on',a==='in');$('bOut').classList.toggle('on',a==='out')};

function analyse(res){
 const faces=res.faceLandmarks||[];
 if(!faces.length)return{count:0,msg:'Đưa khuôn mặt vào camera'};
 if(faces.length>1&&mode==='enroll')return{count:faces.length,msg:'Đăng ký chỉ cho một người đứng trước camera'};
 // Chọn khuôn mặt có diện tích lớn nhất (người đứng gần camera nhất)
 const all=faces.map((f,i)=>{let a=1,b=1,c=0,d=0;for(const q of f){a=Math.min(a,q.x);b=Math.min(b,q.y);c=Math.max(c,q.x);d=Math.max(d,q.y)}
  a=Math.max(0,a);b=Math.max(0,b);c=Math.min(1,c);d=Math.min(1,d);return{i,box:[a,b,c,d],area:(c-a)*(d-b)}}).sort((m,n)=>n.area-m.area);
 if(all[1]&&all[0].area<C.ratio*all[1].area)return{count:faces.length,near:all[0].box[2]-all[0].box[0]>=C.minFace,msg:'Một người hãy đứng gần camera hơn'};
 const idx=all[0].i,p=faces[idx],[x0,y0,x1,y1]=all[0].box,others=all.slice(1).map(f=>f.box);
 const W=video.videoWidth,H=video.videoHeight;
 sctx.drawImage(video,x0*W,y0*H,Math.max(1,(x1-x0)*W),Math.max(1,(y1-y0)*H),0,0,96,96);
 const d=sctx.getImageData(0,0,96,96).data,g=new Float32Array(9216);let sum=0;
 for(let i=0;i<9216;i++){g[i]=.299*d[i*4]+.587*d[i*4+1]+.114*d[i*4+2];sum+=g[i]}
 const bright=sum/9216;let s=0,s2=0,n=0;
 for(let y=1;y<95;y++)for(let x=1;x<95;x++){const i=y*96+x,l=4*g[i]-g[i-1]-g[i+1]-g[i-96]-g[i+96];s+=l;s2+=l*l;n++}
 const sharp=s2/n-(s/n)**2;
 // yaw > 0: người dùng quay sang TRÁI của họ
 const yaw=(p[1].x-(p[33].x+p[263].x)/2)/Math.abs(p[263].x-p[33].x);
 const bs=Object.fromEntries((res.faceBlendshapes?.[idx]?.categories||[]).map(c=>[c.categoryName,c.score]));
 const eyes=((bs.eyeBlinkLeft||0)+(bs.eyeBlinkRight||0))/2;
 const w=x1-x0,cx=(x0+x1)/2,cy=(y0+y1)/2;
 const okLight=bright>=C.dark&&bright<=C.bright;
 const okPos=w>=C.minFace&&w<=C.maxFace&&Math.abs(cx-.5)<C.offCenter&&Math.abs(cy-.5)<C.offCenter+.08;
 const okSharp=sharp>=C.blur;
 let msg='';
 if(w<C.minFace)msg='Lại gần hơn';else if(w>C.maxFace)msg='Lùi ra một chút';else if(!okPos)msg='Đưa mặt vào giữa khung';
 else if(bright<C.dark)msg='Hơi tối, hãy ra chỗ sáng hơn';else if(bright>C.bright)msg='Quá chói';else if(!okSharp)msg='Giữ yên một chút';
 return{count:1,near:w>=C.minFace,others,p,box:[x0,y0,x1,y1],yaw,eyes,sharp,okLight,okPos,okSharp,ok:okLight&&okPos&&okSharp,msg}
}
function draw(a){
 const W=overlay.width=video.videoWidth,H=overlay.height=video.videoHeight;
 if(!a.box)return;
 const [x0,y0,x1,y1]=a.box,color=a.ok?'#19d3b5':'#fbbf24';
 octx.fillStyle=color+'88';for(let i=0;i<a.p.length;i+=4)octx.fillRect(a.p[i].x*W,a.p[i].y*H,2,2);
 octx.strokeStyle=color;octx.lineWidth=5;octx.shadowColor=color;octx.shadowBlur=18;
 octx.beginPath();octx.ellipse((x0+x1)/2*W,(y0+y1)/2*H,(x1-x0)*W*.68,(y1-y0)*H*.68,0,0,7);octx.stroke()
}
function grab(){const c=document.createElement('canvas');const W=c.width=video.videoWidth,H=c.height=video.videoHeight,g=c.getContext('2d');g.drawImage(video,0,0);
 // Che mặt người khác, rồi vẽ lại mặt được chọn đè lên
 if(last.others?.length){const grow=([a,b,d,e],k)=>{const w=(d-a)*k,h=(e-b)*k;a=Math.max(0,a-w);b=Math.max(0,b-h);return[a*W,b*H,(Math.min(1,d+w)-a)*W,(Math.min(1,e+h)-b)*H]};
  g.fillStyle='#808080';for(const o of last.others)g.fillRect(...grow(o,.25));
  const r=grow(last.box,.1);g.drawImage(video,...r,...r)}
 return new Promise(r=>c.toBlob(r,'image/jpeg',.92))}

const LABEL={blink:'Hãy chớp mắt',left:'Quay mặt sang TRÁI của bạn',right:'Quay mặt sang PHẢI của bạn'};
function newSteps(){steps=Object.keys(LABEL).sort(()=>Math.random()-.5).slice(0,2);stepStart=performance.now();blink={base:1,closed:false}}
function passed(a){
 const s=steps[0];
 if(s==='left')return a.yaw>C.turn;
 if(s==='right')return a.yaw<-C.turn;
 blink.base=Math.min(blink.base,a.eyes);
 if(a.eyes>blink.base+.3)blink.closed=true;
 return blink.closed&&a.eyes<blink.base+.15
}
function kiosk(a,now){
 if(state==='busy')return;
 if(state==='wait'){ // chờ người vừa chấm rời khỏi khung
  if(a.count===0||!a.near){goneFrom||=now;if(now-goneFrom>1500){reset();$('result').className='card';$('result').textContent='Đưa mặt vào camera để chấm công'}}else goneFrom=0;
  return hint('Xong. Mời rời khỏi khung hình')}
 if(a.count!==1){reset();return hint(a.msg)}
 // Người được chọn đổi giữa chừng thì làm lại từ đầu
 const cx=(a.box[0]+a.box[2])/2,w=a.box[2]-a.box[0];
 if(state!=='idle'&&prev&&(Math.abs(cx-prev.cx)>.15||Math.abs(w/prev.w-1)>.35)){reset();prev=null;return hint('Làm lại, một người đứng yên trước camera')}
 prev={cx,w};
 if(state==='idle'){
  if(!a.ok)return hint(a.msg);
  if($('live').checked){newSteps();state='live'}else state='shoot'}
 if(state==='live'){
  if(now-stepStart>8000){reset();return hint('Hết giờ, làm lại nhé')}
  if(passed(a)){steps.shift();stepStart=now;blink={base:1,closed:false};if(!steps.length)state='shoot'}
  else return hint(LABEL[steps[0]])}
 if(state==='shoot'){
  light('lLive',$('live').checked);
  if(!a.ok){holdFrom=0;return hint(a.msg)}
  if(Math.abs(a.yaw)>C.front){holdFrom=0;return hint('Nhìn thẳng vào camera')}
  holdFrom||=now;if(now-holdFrom<600)return hint('Giữ yên...');
  send()}
}
async function send(){
 state='busy';hint('Đang nhận diện...');const at=epoch,act=action;tries++;
 try{
  const f=new FormData();f.set('action',act);f.set('image',await grab(),'frame.jpg');
  const r=await fetch('/api/v1/attendance/check',{method:'POST',body:f,signal:AbortSignal.timeout(20000)});
  if(!r.ok)throw new Error('Máy chủ trả lỗi '+r.status);
  const d=await r.json();if(at!==epoch)return;
  if((d.reason==='unknown'||d.reason==='no_face')&&tries<3){state='shoot';holdFrom=performance.now()+900;return}
  show(d);state='wait';goneFrom=0
 }catch(e){if(at!==epoch)return;show({accepted:false,message:e.message});state='wait';goneFrom=0}
}
function show(d){
 const box=$('result');box.className='card '+(d.accepted?'good':'bad');box.textContent='';
 const add=(tag,t)=>{const e=document.createElement(tag);e.textContent=t;box.append(e)};
 add('div',d.accepted?'✓ Đã ghi công':'Không ghi công');
 add('b',d.employee_name||'Người lạ');add('div',d.message);
 if(d.score!=null)add('div','Điểm tương đồng: '+d.score.toFixed(2));
 const h=$('history');if(h.textContent==='Chưa có lượt nào')h.textContent='';
 const li=document.createElement('li');li.textContent=new Date().toLocaleTimeString('vi-VN',{hour12:false})+' · '+(d.employee_name||'Người lạ')+' · '+d.message;
 h.prepend(li);while(h.children.length>5)h.lastChild.remove()
}

const POSES=[['Nhìn thẳng',y=>Math.abs(y)<C.front],['Quay nhẹ sang TRÁI của bạn',y=>y>C.front&&y<.4],['Quay nhẹ sang PHẢI của bạn',y=>y<-C.front&&y>-.4]];
$('start').onclick=()=>{
 if(!$('key').value||!$('code').value.trim()||!$('name').value.trim()||!$('agree').checked)return $('enrollMsg').textContent='Hãy điền đủ 3 ô và đánh dấu đồng ý.';
 shots=[];enrollStep=0;holdFrom=0;$('enrollMsg').textContent='Đang quét, làm theo chữ trên camera.'};
function enroll(a,now){
 if(enrollStep<0)return hint('Điền thông tin rồi bấm Bắt đầu');
 if(enrollStep>=POSES.length)return;
 if(a.count!==1||!a.ok){holdFrom=0;return hint(a.msg)}
 const [text,test]=POSES[enrollStep];
 if(!test(a.yaw)){holdFrom=0;return hint(`${enrollStep+1}/3 · ${text}`)}
 holdFrom||=now;if(now-holdFrom<700)return hint(`${enrollStep+1}/3 · Giữ yên...`);
 holdFrom=0;const i=enrollStep,at=epoch;enrollStep=99;
 grab().then(b=>{if(at!==epoch)return;shots.push(b);enrollStep=i+1;if(enrollStep===3)upload()})
}
async function api(path,opt={}){
 const r=await fetch('/api/v1'+path,{...opt,headers:{'X-Admin-Key':$('key').value,...opt.headers}});
 const d=await r.json().catch(()=>({}));
 if(!r.ok){const e=new Error(typeof d.detail==='string'?d.detail:'Máy chủ trả lỗi '+r.status);e.status=r.status;throw e}
 return d
}
async function upload(){
 const code=$('code').value.trim();hint('Đang lưu...');
 try{
  let emp;
  try{emp=await api('/employees',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,full_name:$('name').value.trim()})})}
  catch(e){if(e.status!==409)throw e;emp=(await api('/employees')).find(x=>x.code===code);
   if(!confirm(`Mã ${code} đã có (${emp.full_name}). Đăng ký khuôn mặt cho người này?`))throw new Error('Đã hủy')}
  const f=new FormData();shots.forEach((b,i)=>f.append('images',b,`face-${i+1}.jpg`));
  await api(`/employees/${emp.id}/face`,{method:'POST',body:f});
  $('enrollMsg').textContent=`Đăng ký xong cho ${emp.full_name}. Sang tab Chấm công để thử.`
 }catch(e){$('enrollMsg').textContent='Lỗi: '+e.message}
 shots=[];enrollStep=-1
}
function loop(){
 if(video.readyState>=2&&video.currentTime!==lastT){
  lastT=video.currentTime;const now=performance.now();
  const a=analyse(landmarker.detectForVideo(video,now));last=a;
  draw(a);light('lLight',a.okLight);light('lPos',a.okPos);light('lSharp',a.okSharp);
  (mode==='kiosk'?kiosk:enroll)(a,now)}
 requestAnimationFrame(loop)
}
try{
 video.srcObject=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280},height:{ideal:720},facingMode:'user'}});
 const {FaceLandmarker,FilesetResolver}=await import(V+'/vision_bundle.mjs');
 const files=await FilesetResolver.forVisionTasks(V+'/wasm');
 const opt=delegate=>({baseOptions:{modelAssetPath:MODEL,delegate},runningMode:'VIDEO',numFaces:4,outputFaceBlendshapes:true});
 landmarker=await FaceLandmarker.createFromOptions(files,opt('GPU')).catch(()=>FaceLandmarker.createFromOptions(files,opt('CPU')));
 loop()
}catch(e){hint(e.name==='NotAllowedError'?'Hãy cho phép camera rồi tải lại trang':e.name==='NotReadableError'?'Camera đang bị app khác dùng':'Lỗi: '+e.message)}
</script></body></html>
HET_HTML
docker restart web >/dev/null
echo "XONG. Tai lai trang cham cong."
