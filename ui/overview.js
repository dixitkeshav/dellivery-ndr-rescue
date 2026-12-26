function metrics(list){
 const s=stats(list),previous=rows.filter(r=>r.created<=now()-period*86400&&r.created>now()-period*172800),prior=stats(previous)
 function compare(n){
  if(prior.contact<10||s.contact<10||n===0)return ''
  const val=x=>[x.open,x.contact,x.res,parseFloat(x.rate),x.count*175,parseFloat(x.avg)][n]
  let delta=Math.round(10*(val(s)-val(prior)))/10
  if(!Number.isFinite(delta))return ''
  return '<small style="margin-top:4px" title="Change from preceding '+period+' days">'+(delta>0?'+':'')+(n===4?money(delta):delta)+(n===3?' pp':n===5?'m':'')+' vs prior '+period+'d</small>'
 }
 return '<div class="cards">'+[['Open NDRs',s.open,'package','Awaiting resolution'],['Contacted',s.contact,'messages-square','Openers recorded'],['Resolved',s.res,'circle-check','Confirmed outcomes'],['Rescue rate',s.rate,'target',s.count+' recovery actions'],['Est. RTO saved',s.cost,'indian-rupee','At ₹175 per rescue'],['Avg. resolution',s.avg,'clock-3','Median '+s.median]].map(([l,v,i,d],n)=>'<section class="kpi"><div class="bar">'+l+icon(i,16)+'</div><strong class="'+([3,4].includes(n)?'green':'')+'">'+v+'</strong><small>'+d+'</small>'+compare(n)+'</section>').join('')+'</div>'
}
function performanceChart(list){
 const count=period===7?7:period===30?10:15,step=period/count,rate=series==='Rate'
 const points=Array.from({length:count},(_,i)=>{
 let end=now()-(count-1-i)*step*86400,start=end-step*86400,subset=list.filter(r=>r.created>start&&r.created<=end),s=stats(subset)
 return {x:36+i*552/(count-1),label:date(end),range:step===1?date(end):date(start)+' – '+date(end),created:subset.length,resolved:s.res,rate:s.contact?100*s.count/s.contact:0}
 })
 let max=rate?100:Math.max(4,4*Math.ceil(Math.max(...points.map(p=>p.created))/4)),y=n=>190-166*n/max
 const colors=rate?['var(--purple)']:['var(--blue)','var(--green)']
 const keys=rate?['rate']:['created','resolved']
 let svg='<defs>'+colors.map((c,i)=>'<linearGradient id="fill'+i+'" x2="0" y2="1"><stop stop-color="'+c+'" stop-opacity=".2"/><stop offset="1" stop-color="'+c+'" stop-opacity="0"/></linearGradient>').join('')+'</defs>'
 for(let i=0;i<=4;i++)svg+='<path d="M36 '+y(i*max/4)+'H588" stroke="var(--line)" stroke-dasharray="4 4"/><text x="26" text-anchor="end" y="'+(y(i*max/4)+4)+'">'+i*max/4+(rate?'%':'')+'</text>'
 points.forEach((p,i)=>{if(i===0||i===points.length-1||i%(innerWidth<650?3:2)===0&&i<points.length-2)svg+='<text x="'+p.x+'" text-anchor="'+(i===0?'start':i===points.length-1?'end':'middle')+'" y="214">'+p.label+'</text>'})
 keys.forEach((key,j)=>{
 let line='M36 '+y(points[0][key])
 points.slice(1).forEach((p,i)=>{let q=points[i],mid=(p.x+q.x)/2;line+=' C'+mid+' '+y(q[key])+' '+mid+' '+y(p[key])+' '+p.x+' '+y(p[key])})
 svg+='<path d="'+line+'V190H36Z" fill="url(#fill'+j+')"/><path d="'+line+'" fill="none" stroke="'+colors[j]+'" stroke-width="2.4" vector-effect="non-scaling-stroke"/>'+points.map(p=>'<circle cx="'+p.x+'" cy="'+y(p[key])+'" r="3.3" fill="'+colors[j]+'" stroke="var(--card)" stroke-width="1.6"/>').join('')
 })
 return '<section class="card">'+head('Recovery performance',tabs('period',['7D','30D','90D'],period+'D'))+'<div class="legend" style="margin:0 20px 12px">'+[['Volume','NDRs created','blue'],['Volume','Resolved','green'],['Rate','Rescue rate %','purple']].map(([k,s,c])=>'<button data-act="series" data-val="'+k+'" style="opacity:'+(series===k?1:.72)+'"><i class="dot '+c+'"></i>'+s+'</button>').join('')+'</div><div class="chart"><svg role="img" aria-label="Shipment cohorts by creation date" viewBox="0 0 600 222" preserveAspectRatio="none">'+svg+'</svg><div class="plot">'+points.map(p=>'<button data-tip="'+p.range+' · '+p.created+' created · '+p.resolved+' resolved · '+Math.round(p.rate)+'% rescued" aria-label="'+p.range+', '+p.created+' created, '+p.resolved+' resolved"></button>').join('')+'</div></div></section>'
}
function breakdown(list){
 let parts=[['Rescheduled','green','reattempt'],['Address corrected','blue','address'],['Prepaid requested','purple','payment-mode'],['Return to origin','amber','rto'],['Human review','red','human']].map(([s,c,k])=>[s,c,list.filter(r=>k==='human'?r.state==='Human':handled(r)&&r.action===k).length])
 let total=parts.reduce((n,p)=>n+p[2],0),off=0
 let arcs=parts.map(([,c,n])=>{let v=n/(total||1)*100,s='<circle cx="80" cy="80" r="68" pathLength="100" stroke="var(--'+c+')" stroke-width="16" fill="none" stroke-dasharray="'+Math.max(0,v-0.7)+' 100" stroke-dashoffset="-'+off+'" transform="rotate(-90 80 80)"/>';off+=v;return s}).join('')
 return '<section class="card">'+head('Resolution breakdown',link('analytics','Details','arrow-up-right','textlink flex'))+'<div class="ring"><svg viewBox="0 0 160 160"><circle cx="80" cy="80" r="68" stroke="var(--soft)" stroke-width="16" fill="none"/>'+arcs+'</svg><div class="center"><b>'+total+'</b><small>Cases</small></div></div><div class="breakdown">'+parts.map(([s,c,n])=>'<div class="flex"><i class="dot '+c+'"></i><span class="grow">'+s+'</span><b>'+n+'</b><time>'+pct(n,total)+'</time></div>').join('')+'</div></section>'
}
function alerts(list){
 return list.map(r=>'<a class="line link" href="#/shipments/'+r.awb+'"><span class="avatar '+(priority(r)==='High'?'red':'amber')+'" style="color:var(--'+(priority(r)==='High'?'red':'amber')+')">'+icon(r.state==='Human'?'headset':r.state==='Waiting'?'clock-3':'triangle-alert',16)+'</span><div class="grow"><b>'+issue(r)+'</b><small>'+esc(r.awb+' · '+r.brand)+'</small></div>'+badge(priority(r),priority(r)==='High'?'red':'amber')+'<time>'+age(events(r).at(-1)?.[0]||r.created)+'</time>'+icon('chevron-right',15)+'</a>').join('')||empty('No outstanding cases')
}
function activity(list){
 let seen=new Set();return list.map(r=>{let e=events(r).at(-1),title=e?({Verified:'TMS verified · '+actions[r.action],Review:issue(r),Rescue:'Agent sent a message',Desk:'Operator replied',Customer:'Customer replied',Simulation:'Demo change recorded'}[e[1]]||e[2]):'Conversation started';return [r,title,e?.[0]||r.created]}).sort((a,b)=>b[2]-a[2]).filter(([,s])=>!seen.has(s)&&seen.add(s)).slice(0,5).map(([r,s,t])=>'<a class="feedline flex link" href="#/agent-activity/'+r.id+'"><span class="'+(tones[r.state]||'blue')+'">'+icon(handled(r)?'circle-check':r.state==='Human'?'headset':'message-square')+'</span><span class="grow clip">'+esc(s)+'<br><small>'+esc(r.brand+' · '+r.awb)+'</small></span><time>'+age(t)+'</time></a>').join('')||empty('No activity yet')
}
function overview(analytics=false){
 const list=rows.filter(r=>r.created>now()-period*86400),needs=attention().slice(0,5)
 return heading(analytics?'Recovery analytics':'Delivery Recovery Overview',analytics?'Compare recovery across brands, languages and failure reasons.':'Monitor failed deliveries, customer conversations, and verified reattempts.',(demo?badge('Demo data','amber'):'')+btn('date','Last '+period+' days','calendar-days')+ib('refresh','refresh-cw','Refresh data'))+'<div class="stack">'+(demo?'<div class="bar card pad"><div><b>'+(prefs.history?'5 interactive cases + 45 fictional examples':'Interactive demo · 5 simulated shipments')+'</b><p>Demo outcomes are separate from live sandbox data.</p></div><div class="flex wrap">'+btn('samples',prefs.history?'Hide examples':'Show examples','boxes')+link('evidence','Sandbox feed','database','btn primary')+'</div></div>':'')+metrics(list)+'<div class="split">'+performanceChart(list)+breakdown(list)+'</div>'+(analytics?analyticsPanels(list):'<div class="split"><section class="card">'+head('Needs attention <COUNT>',link('shipments','View queue','arrow-right','textlink flex')).replace('&lt;COUNT&gt;','<span class="tag amber">'+attention().length+'</span>')+alerts(needs)+'</section><section class="card">'+head('Recent activity',link('agent-activity','View all','','textlink'))+activity(rows)+'</section></div>')+'<section class="card pad">'+fields({'Agent service':health?'Worker online':'Unavailable','TMS connection':demo?'Simulation':'No connection telemetry','Pending writes':String(rows.filter(r=>r.state==='Pending').length),'Last queue refresh':clock(last)})+'</section><small>Rescue rate counts confirmed reattempts per contact. Savings are estimates, not final deliveries. '+(demo?'Simulation only. See the sandbox feed for TMS data.':'Final delivery requires courier confirmation.')+'</small></div>'
}
