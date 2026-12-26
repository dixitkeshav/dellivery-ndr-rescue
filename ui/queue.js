const brands=()=>[...new Set(rows.map(r=>r.brand))].sort()
let filters={},sortKey='created',order=-1,pageNo=0,chosen=new Set(),hidden=local('columns')||[],queueTab='All'
const columns={awb:'Shipment',brand:'Brand',reason:'NDR reason',lang:'Language',state:'Recovery status',owner:'Owner',created:'Age',priority:'Priority'}
const owner=r=>r.state==='Human'?'Operator':openCase(r)?'Agent':'Closed'
function queueRows(){
 return rows.filter(r=>(queueTab==='All'||queueTab==='Open'&&openCase(r)||queueTab==='Resolved'&&handled(r)||queueTab==='Needs review'&&['Human','Pending','Failed'].includes(r.state))&&Object.entries(filters).every(([k,v])=>!v||(k==='q'?[r.awb,r.brand].join(' ').toLowerCase().includes(v.toLowerCase()):k==='age'?r.created>=now()-Number(v)*86400:k==='from'||k==='to'?(k==='from'?r.created>=Date.parse(v)/1000:r.created<Date.parse(v)/1000+86400):({lang:langs[r.lang],reason:reasons[r.reason],owner:owner(r),state:state(r.state),priority:priority(r)}[k]||r[k])===v))).sort((a,b)=>String(value(a,sortKey)).localeCompare(String(value(b,sortKey)),undefined,{numeric:true})*order||a.awb.localeCompare(b.awb))
}
function value(r,k){return ({reason:reasons[r.reason],owner:owner(r),priority:priority(r),lang:langs[r.lang],state:state(r.state)})[k]||r[k]||'—'}
const download=(list,keys)=>{
 const content=[keys.map(k=>columns[k]),...list.map(r=>keys.map(k=>k==='created'?new Date(r.created*1000).toISOString():value(r,k)))].map(row=>row.map(v=>'"'+String(v).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\n')
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type:'text/csv'}));a.download='rescue-shipments.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),500)
}
const visible=()=>Object.keys(columns).filter(k=>!hidden.includes(k))
function queueTable(){
 const list=queueRows(),keys=visible(),pages=Math.max(1,Math.ceil(list.length/10))
 pageNo=Math.min(pageNo,pages-1)
 const batch=list.slice(pageNo*10,pageNo*10+10)
 return '<div class="tablebox"><table><thead><tr><th><input type="checkbox" aria-label="Select page" id="bulk" '+(batch.length&&batch.every(r=>chosen.has(r.id))?'checked':'')+'></th>'+keys.map(k=>'<th>'+btn('sort',columns[k],sortKey===k?(order>0?'chevron-right':'chevron-down'):'arrow-up-down','',k)+'</th>').join('')+'<th>Details</th></tr></thead><tbody>'+batch.map(r=>'<tr class="link '+(chosen.has(r.id)?'selected':'')+'" data-act="peek" data-val="'+r.id+'"><td><input aria-label="Select '+r.awb+'" type="checkbox" data-pick="'+r.id+'" '+(chosen.has(r.id)?'checked':'')+'></td>'+keys.map(k=>'<td>'+({awb:link('shipments/'+r.awb,r.awb,'','num textlink')+(demo?'<small style="display:block">'+(r.sample?'Sample':'Interactive')+'</small>':''),state:status(r),created:age(r.created),priority:badge(priority(r),priority(r)==='High'?'red':priority(r)==='Medium'?'amber':'muted')}[k]||esc(value(r,k)))+'</td>').join('')+'<td>'+ib('peek','chevron-right','Preview '+r.awb,r.id)+'</td></tr>').join('')+'</tbody></table></div>'+(!batch.length?empty('No shipments match these filters'):'')+'<div class="bar pad"><small>'+list.length+' shipments · '+list.filter(r=>chosen.has(r.id)).length+' selected</small><div class="flex">'+ib('prev','chevron-left','Previous page').replace('<button','<button '+(!pageNo?'disabled':''))+'Page '+(pageNo+1)+' of '+pages+ib('next','chevron-right','Next page').replace('<button','<button '+(pageNo===pages-1?'disabled':''))+'</div></div>'
}
function queue(){
 return heading('Shipments','Review failed deliveries and open a shipment for its full history.',ib('refresh','refresh-cw','Refresh queue')+btn('export','Export CSV','download','primary'))+'<div class="stack">'+tabs('queueTab',['All','Open','Needs review','Resolved'],queueTab)+'<section class="card"><div class="flex pad wrap"><input id="filter" class="grow" style="min-width:160px" aria-label="Search AWB or brand" placeholder="Search AWB or brand" value="'+esc(filters.q)+'">'+btn('filter','Filters','list-filter')+btn('columns','Columns','columns-3')+(Object.values(filters).some(Boolean)?btn('clear','Clear','x','ghost'):'')+'</div><div id="table">'+queueTable()+'</div></section></div>'
}
function filterDialog(){
 const sets={brand:brands(),reason:Object.values(reasons),lang:Object.values(langs),state:Object.keys(tones).map(state),owner:['Agent','Operator','Closed'],priority:['High','Medium','Normal'],age:[1,7,30,90]}
 dialog('Filter shipments','<form class="stack" id="filters"><div class="fields">'+Object.entries(sets).map(([k,vs])=>'<label>'+(columns[k]||'Within days')+'<select name="'+k+'"><option value="">Any</option>'+options(vs,filters[k])+'</select></label>').join('')+['from','to'].map(k=>'<label>'+k+' (UTC)<input type="date" name="'+k+'" value="'+esc(filters[k])+'"></label>').join('')+'</div><button class="primary">Apply filters</button></form>')
}
function timeline(r,inspect=false){
 return '<div class="stack">'+events(r).map(([t,k,v])=>'<div class="trace"><span class="avatar">'+icon(k==='Verified'?'check':k==='Error'?'triangle-alert':'dot',15)+'</span><details><summary><b>'+esc(({Intent:'Action',Attempt:'Delivery system',System:'Update'}[k]||k))+'</b> · '+esc(inspect&&['Customer','Desk','Rescue'].includes(k)?'Message hidden':eventLabel(k,v))+'</summary><small>'+date(t)+' · '+clock(t)+'</small>'+(inspect?'<pre>'+esc(JSON.stringify({event:k,shipment:r.awb,detail:['Customer','Rescue','Desk'].includes(k)?'[redacted]':v},null,2))+'</pre>':'')+'</details></div>').join('')+'</div>'
}
function controls(r){
 if(r.sample)return badge('Read-only sample','muted')
 if(r.state==='Pending')return btn('retry','Reconcile write','refresh-cw','primary',r.id)
 if(!['Human','Waiting','Confirming','Failed'].includes(r.state))return status(r)
 return btn('toggle',r.state==='Human'?'Return to agent':'Take over','headset','primary',r.id)
}
function context(r){
 let latest=events(r).filter(e=>e[1]==='Customer').at(-1)
 return '<div class="stack"><div class="bar"><b>'+esc(r.brand)+'</b>'+status(r)+'</div>'+fields({'Tracking ID':r.awb,'Language':langs[r.lang],'Failure reason':reasons[r.reason],Owner:owner(r),'Recovery action':actions[r.action]||events(r).filter(e=>e[1]==='Intent').at(-1)?.[2]||'Not confirmed','Last update':age(events(r).at(-1)?.[0]||r.created)})+'<hr><div><small>Latest customer reply</small><p style="overflow-wrap:anywhere">'+esc(latest?.[2]||'No reply yet')+'</p></div></div>'
}
function detail(r,inspect=false){
 return heading(inspect?'Execution trace':r.awb,r.brand+' · '+(r.sample?'Simulated history':reasons[r.reason]),ib('copy','copy','Copy AWB',r.awb)+link('conversations/'+r.id,'Conversation','messages-square')+controls(r))+'<div class="split"><section class="card pad stack"><h2>'+(inspect?'Event inspector':'Shipment timeline')+'</h2>'+timeline(r,inspect)+'</section><div class="stack"><section class="card pad stack"><h2>Recovery summary</h2>'+context(r)+'</section><section class="card pad stack"><h2>Delivery details</h2>'+fields({'Customer':'••••','Phone':'••••••••••','City':r.city||'Not shared','PIN':r.pin||'Not shared','Order value':r.amount?money(r.amount):'Not shared','Last attempt':r.attempted?new Date(r.attempted).toLocaleString():'Not shared'})+'</section>'+link((inspect?'shipments/':'agent-activity/')+(inspect?r.awb:r.id),inspect?'View shipment':'Inspect execution','arrow-up-right')+'</div></div>'
}
function activityPage(){
 return heading('Agent activity','Inspect decisions, write attempts and confirmation history.',ib('refresh','refresh-cw','Refresh activity'))+'<section class="card">'+rows.map(r=>'<a class="line link" href="#/agent-activity/'+r.id+'">'+icon('activity')+'<div class="grow"><b>'+r.awb+' · '+esc(r.brand)+'</b><small>'+esc(langs[r.lang]+' · '+(actions[r.action]||reasons[r.reason]))+'</small></div>'+status(r)+'<time>'+age(r.created)+'</time>'+icon('chevron-right')+'</a>').join('')+'</section>'
}
