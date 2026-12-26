const $=id=>document.getElementById(id),esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const reasons={CUSTOMER_NOT_REACHABLE:'Customer unreachable',ADDRESS_ISSUE:'Incorrect address',FUTURE_DELIVERY_REQUESTED:'Delivery postponed',CUSTOMER_REFUSED:'Delivery refused',COD_NOT_READY:'Cash unavailable'}
const langs={en:'English',hi:'Hindi',hinglish:'Hinglish',ta:'Tamil'},actions={reattempt:'Rescheduled',address:'Address corrected','payment-mode':'Prepaid requested',rto:'Return to origin','opt-out':'Opted out',suppressed:'Suppressed'}
const tones={Human:'amber',Pending:'amber',Failed:'red',Closed:'muted',Stopped:'muted',Resolved:'green',Confirming:'purple',Waiting:'blue'}
const state=s=>({Pending:'Verification pending',Human:'Human review',Waiting:'Waiting for reply',Confirming:'Confirming',Stopped:'Opted out'}[s]||s)
const now=()=>Math.floor(Date.now()/1000),age=t=>{let m=Math.max(0,Math.floor((now()-t)/60));return m<1?'Just now':m<60?m+'m ago':m<1440?Math.floor(m/60)+'h ago':Math.floor(m/1440)+'d ago'}
const date=t=>new Date(t*1000).toLocaleDateString('en-GB',{day:'numeric',month:'short'}),clock=t=>new Date(t*1000).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})
let rows=[],cache={},demo=false,token=sessionStorage.ops||'demo',last=0,health=false,period=30,series='Volume',active='',view='',param='',epoch=0
const local=key=>JSON.parse(localStorage.getItem('rescue:'+key)||'null'),put=(key,v)=>localStorage.setItem('rescue:'+key,JSON.stringify(v))
let prefs=local('prefs')||{theme:'Dark',name:'Desk Operator',alerts:true,language:'English',history:false}
if(!local('newMetrics')){prefs.history=false;put('prefs',prefs);put('newMetrics',true)}
if(!sessionStorage.visitor)sessionStorage.visitor=Array.from(crypto.getRandomValues(new Uint8Array(24)),v=>v.toString(16).padStart(2,'0')).join('')
async function api(path,data={}){
 let res=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Ops':path==='chat'?'':token,'X-Visitor':path==='chat'?'':sessionStorage.visitor},body:JSON.stringify(data)})
 if(!res.ok)throw Error(res.status===403?'Check your operator token':res.status===429?'Request limit reached. Try again shortly.':'Request failed. Check the shipment and try again.')
 return res.json()
}
const seedTime=Number(sessionStorage.seedTime||=now())
function fixtures(){
 const brands=['Wakefit','Plum','boAt','Snitch','Bewakoof'],days=[0,0,0,0,1,2,3,4,5,6,6,6,7,7,8,8,9,10,11,12,12,13,13,13,14,15,16,17,18,18,18,19,19,20,20,21,22,23,24,24,25,26,27,42,64]
 return days.map((day,i)=>{
 let created=seedTime-day*86400-([12,16,24,50,75][i%5])*60
 let status=['Pending','Human','Failed','Resolved','Human','Confirming','Resolved','Waiting','Stopped','Resolved','Resolved','Human','Resolved','Closed'][i]||([18,22,24,30,31,35,38,41].includes(i)?'Closed':'Resolved')
 if(i===3)created=seedTime-29*60
 let action=status==='Stopped'?'opt-out':status==='Resolved'?i===3?'reattempt':['reattempt','address','reattempt','rto','payment-mode','reattempt','address'][i%7]:null
 const reason=({reattempt:0,address:1,rto:3,'payment-mode':4}[action]??[1,0,2,3,4][i%5])
 return {id:'sample'+i,sample:true,awb:'DLV'+(8482215603-i*371),brand:brands[i%5],lang:['en','hi','ta','hinglish','en','hi','en'][i%7],reason:Object.keys(reasons)[reason],state:status,action,created,done:action?created+Math.min(36,5+(i*13)%42)*60:0,city:['Pune','Delhi','Chennai','Mumbai','Bengaluru'][i%5],pin:['411021','110016','600020','400021','560038'][i%5],amount:499+(i%6)*200}
 })
}
function sampleLog(r){
 let t=r.created,reply={en:'Can we change the delivery time?',hi:'कल सुबह भेज दीजिए।',ta:'நாளை மாலை வாருங்கள்.',hinglish:'Kal shaam ko bhej do'}[r.lang]
 let a=r.action||({ADDRESS_ISSUE:'address',CUSTOMER_REFUSED:'rto',COD_NOT_READY:'payment-mode'}[r.reason]||'reattempt')
 let log=[[t,'System',reasons[r.reason]],[t+10,'Rescue',r.brand+' · '+({en:'May we help with your delivery?',ta:'டெலிவரிக்கு உதவி வேண்டுமா?',hi:'डिलीवरी में मदद चाहिए?',hinglish:'Delivery mein help chahiye?'}[r.lang])]]
 if(r.state==='Waiting')return log
 log.push([t+60,'Customer',r.state==='Closed'?'Please close this conversation.':r.state==='Stopped'?'STOP':r.state==='Human'?'Please connect me to an operator.':({address:'Please correct my address. PIN '+r.pin,rto:'Please return this order.','payment-mode':'Can I pay online?'}[a]||reply)])
 if(r.state==='Human')log.push([t+70,'System','Human review requested'])
 else if(r.state==='Stopped')log.push([t+70,'Verified','opt-out'])
 else if(r.state==='Closed')log.push([t+70,'System','Conversation closed'])
 else{
 log.push([t+90,'Rescue','Please confirm this change · '+actions[a]])
 if(r.state!=='Confirming'){
 log.push([t+108,'Customer','Yes, correct'],[t+110,'System','Confirmed by customer'],[t+111,'Intent',a],[t+114,'Attempt',a+' 1'])
 if(r.state==='Resolved')log.push([r.done,'Verified',a])
 else log.push([t+125,'Error',r.state==='Failed'?'422 · Update rejected':'No response from TMS'],[t+130,'Review',state(r.state)])
 }}
 return log
}
function eventLabel(k,v){
 if(k==='System'&&reasons[v.split(' ')[0]])return reasons[v.split(' ')[0]]
 if(k==='Intent')return 'Requested change · '+(actions[v]||v)
 if(k==='Attempt'){let [a,n]=v.split(' ');return 'Sending to TMS · '+(actions[a]||a)+' · Try '+n}
 if(k==='Verified'||k==='Simulation')return (k==='Verified'?'Verified':'Simulated')+' · '+(actions[v]||v)
 return v
}
const events=r=>r.sample?sampleLog(r):cache[r.id]||[],find=id=>rows.find(r=>r.id===id||r.awb===id),handled=r=>r.state==='Resolved',saved=r=>handled(r)&&r.action==='reattempt',openCase=r=>['Waiting','Confirming','Human','Failed','Pending'].includes(r.state)
const priority=r=>['Failed','Pending'].includes(r.state)?'High':r.state==='Human'?'Medium':'Normal'
const issue=r=>r.address_verified&&r.state==='Waiting'?'Address saved · select a slot':({Pending:'Unverified TMS write',Failed:'TMS update failed',Human:'Human takeover requested',Confirming:'Awaiting confirmation',Waiting:'Awaiting customer reply'}[r.state]||state(r.state))
const attention=()=>rows.filter(openCase).sort((a,b)=>['Pending','Failed','Human','Confirming','Waiting'].indexOf(a.state)-['Pending','Failed','Human','Confirming','Waiting'].indexOf(b.state)||a.created-b.created)
const pct=(n,d)=>d?+(100*n/d).toFixed(1)+'%':'—',money=n=>'₹'+n.toLocaleString('en-IN')
function stats(list){
 let contacted=list.filter(r=>!r.archived),resolved=contacted.filter(handled),count=contacted.filter(saved).length
 let mins=resolved.map(r=>(r.done-r.created)/60).sort((a,b)=>a-b),n=mins.length
 return {open:list.filter(openCase).length,contact:contacted.length,res:n,count,rate:pct(count,contacted.length),cost:money(count*175),avg:n?Math.round(mins.reduce((a,b)=>a+b,0)/n)+'m':'—',median:n?Math.round((mins[Math.floor(n/2)]+mins[Math.floor((n-1)/2)])/2)+'m':'—'}
}
async function sync(){
 const raw=await api('list')
 demo=token==='demo'&&raw.length>0&&raw.every(r=>r.awb.startsWith('DEMO'))
 rows=[...raw,...(demo&&prefs.history?fixtures():[])].sort((a,b)=>b.created-a.created||a.awb.localeCompare(b.awb))
 last=now()
}
