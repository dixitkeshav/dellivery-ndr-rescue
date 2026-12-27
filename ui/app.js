let temporarySessions=false,brandSettings=null,feedSnapshot=null
const pageMap={evidence:evidencePage,overview:()=>overview(),analytics:()=>overview(true),brands:brandPage,settings,demo:guide,shipments:queue,'agent-activity':activityPage}
function theme(){document.documentElement.classList.toggle('light',prefs.theme==='Light')}
function go(s){$('popup').close();if(location.hash==='#/'+s)render();else location.hash='/'+s}
function safe(f){return async e=>{try{await f(e)}catch(err){console.error(err);toast(err.message);if($('live'))$('live').textContent='Offline'}}}
async function render(){
 const n=++epoch
 const path=location.hash.slice(1)
 let [name,key]=path.startsWith('/')?path.slice(1).split('/'):path?['chat',path]:['overview']
 view=Object.hasOwn(pages,name)||name==='chat'?name:'overview';param=decodeURIComponent(key||'')
 theme();$('popup').close();document.title=(pages[view]?.[0]||'Delivery support')+' · Dellivery Rescue'
 if(view==='chat'){chatEvents=[];customer();await readChat();return}
 if(sessionStorage.signedOut){login();return}
 if(!last){
 $('root').innerHTML='<main class="stack">'+brand+'<div class="skeleton"></div><div class="skeleton"></div></main>'
 try{await sync()}catch(e){login(e.message);return}
 }
 if(n!==epoch)return
 shell()
 const r=param?find(param):(view==='conversations'&&find(active))||rows.find(r=>!r.sample&&openCase(r))||rows[0]
 active=r?.id||''
 if(view==='brands'&&param){const config=await api('brand',{brand:param});if(n!==epoch)return;brandSettings=config.tone?config:null}
 if(view==='evidence'){feedSnapshot=await api('feed');if(n!==epoch)return}
 let html
 if(view==='conversations'||(param&&['shipments','agent-activity'].includes(view))){
 if(r&&!r.sample){cache[r.id]=await api('detail',{id:r.id});if(n!==epoch)return}
 html=!r?empty('No matching shipment'):view==='conversations'?inbox(r):detail(r,view==='agent-activity')
 }else html=pageMap[view]()
 $('page').innerHTML=(temporarySessions?'<p role="status" class="card pad">Temporary demo · Sessions reset on restart. Use fictional details only.</p>':'')+html
 preview()
 if($('feed'))$('feed').scrollTop=$('feed').scrollHeight
}
async function boot(){
 theme()
 health=await fetch('/health').then(async r=>{temporarySessions=(await r.json()).temporary===true;return r.ok}).catch(()=>false)
 await render()
}
async function signIn(t){
 token=t;last=0;rows=[];cache={};chosen.clear();filters={};delete sessionStorage.signedOut
 try{await sync();sessionStorage.ops=token;go('overview')}catch(e){login(e.message)}
}
function confirmChange(a,r){
 const title=a==='retry'?'Retry the pending write?':r.state==='Human'?'Return to the agent?':'Take over this conversation?'
 dialog(title,'<p>'+r.awb+' · '+(a==='retry'?'This resends the confirmed request with its existing idempotency key.':r.state==='Human'?'Automated replies will resume.':'Automated replies will pause. You can reply from the inbox.')+'</p><div class="flex right">'+btn('close','Cancel')+btn('commit','Confirm','check','primary',a+'|'+r.id)+'</div>')
}
document.addEventListener('click',safe(async e=>{
 if(e.target.closest('input,select,summary'))return
 const a=e.target.closest('a')
 if(a){$('popup').close();document.body.classList.remove('open');return}
 let b=e.target.closest('[data-act]');if(!b)return
 const k=b.dataset.act,v=b.dataset.val,r=find(v)
 switch(k){
 case 'close':$('popup').close();break
 case 'samples':prefs.history=!prefs.history;put('prefs',prefs);await sync();await render();break
 case 'enter':await signIn('demo');break
 case 'collapse':document.body.classList.toggle(innerWidth<=960?'open':'compact');break
 case 'profile':profile();break
 case 'logout':case 'login':for(const key of ['ops','visitor','seedTime'])sessionStorage.removeItem(key);sessionStorage.signedOut='1';token='';last=0;rows=[];cache={};location.reload();break
 case 'theme':prefs.theme=prefs.theme==='Dark'?'Light':'Dark';put('prefs',prefs);theme();b.innerHTML=icon(prefs.theme==='Dark'?'sun':'moon');break
 case 'alerts':dialog('Notifications',alerts(attention().slice(0,12)));break
 case 'global':dialog('Search workspace','<input autofocus id="global" placeholder="Search AWB, brand, conversation or page" aria-label="Search"><div id="results"></div>');searchGlobal();break
 case 'date':dialog('Report range',tabs('period',['7D','30D','90D'],period+'D'));break
 case 'period':period=parseInt(v);await render();break
 case 'series':series=v;await render();break
 case 'refresh':await sync();await render();toast('Shipment data refreshed');break
 case 'queueTab':queueTab=v;pageNo=0;await render();break
 case 'prev':case 'next':pageNo+=k==='next'?1:-1;$('table').innerHTML=queueTable();break
 case 'filter':filterDialog();break
 case 'columns':dialog('Visible columns',Object.keys(columns).slice(1).map(c=>'<label class="flex"><input type="checkbox" data-column="'+c+'" '+(hidden.includes(c)?'':'checked')+'>'+columns[c]+'</label>').join(''));break
 case 'clear':filters={};pageNo=0;await render();break
 case 'sort':order=sortKey===v?-order:1;sortKey=v;pageNo=0;$('table').innerHTML=queueTable();break
 case 'export':{const list=queueRows(),picked=list.filter(x=>chosen.has(x.id));download(picked.length?picked:list,visible());break}
 case 'peek':if(!r.sample)cache[r.id]=await api('detail',{id:r.id});dialog(r.awb,context(r)+link('shipments/'+r.awb,'Full shipment','arrow-up-right','btn primary')+link('conversations/'+r.id,'Open conversation','messages-square'),true);break
 case 'copy':await navigator.clipboard.writeText(v);toast('Tracking ID copied');break
 case 'toggle':case 'retry':confirmChange(k,r);break
 case 'commit':{const [op,id]=v.split('|');b.disabled=true;try{await api(op,{id});await sync();await render();toast('Timeline updated')}finally{b.disabled=false}break}
 case 'suggest':await sendMessage(v);break
 case 'step':step=step===scenarios[scenario].length?1:step+1;await render();break
 case 'reset':step=0;await render();break
 }
}))
document.addEventListener('input',e=>{
 let t=e.target
 if(t.id==='global')searchGlobal(t.value)
 if(t.id==='filter'){filters.q=t.value;pageNo=0;$('table').innerHTML=queueTable()}
 if(t.closest('#brandForm'))preview()
})
document.addEventListener('change',safe(async e=>{
 let t=e.target
 if(t.dataset.column){hidden=t.checked?hidden.filter(k=>k!==t.dataset.column):hidden.concat(t.dataset.column);put('columns',hidden);$('table').innerHTML=queueTable()}
 if(t.id==='bulk'||t.dataset.pick){
 const ids=t.id==='bulk'?queueRows().slice(pageNo*10,pageNo*10+10).map(r=>r.id):[t.dataset.pick]
 for(let id of ids)t.checked?chosen.add(id):chosen.delete(id)
 $('table').innerHTML=queueTable()
 }
 if(t.id==='scenario'){scenario=t.value;step=0;await render()}
 if(t.id==='inboxFilter'){filterInbox=t.value;let match=rows.find(inFilter);if(match)go('conversations/'+match.id);else await render()}
}))
document.addEventListener('submit',safe(async e=>{
 e.preventDefault();const t=e.target,f=new FormData(t),o=Object.fromEntries(f)
 if(t.id==='login')await signIn($('pass').value)
 if(t.id==='compose')await sendMessage($('message').value)
 if(t.id==='filters'){filters={...o,q:filters.q||''};pageNo=0;await render()}
 if(t.id==='settingsForm'){prefs={...o,alerts:f.has('alerts'),history:f.has('history')};put('prefs',prefs);await sync();await render();toast('Preferences saved')}
 if(t.id==='brandForm'){await api('brand-save',{brand:param,settings:JSON.stringify({...o,actions:f.getAll('actions')})});cache={};toast('Server policy saved')}
 if(t.id==='auditForm'){
 $('auditResult').textContent='Checking…'
 try{const x=await api('audit',{id:o.id.trim()})
 $('auditResult').innerHTML='<div class="stack">'+fields({Outcome:actions[x.outcome]||state(x.state),Language:langs[x.language]})+x.events.map(([at,k,v])=>'<div class="line">'+clock(at)+' · '+esc(v?eventLabel(k,v):k)+'</div>').join('')+'</div>'}
 catch{$('auditResult').textContent='No accessible conversation. Check the ID.'}
 }
}))
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&$('page')){e.preventDefault();document.querySelector('[data-act=global]').click()}if(e.key==='Escape')document.body.classList.remove('open')})
for(let event of ['mouseover','focusin'])document.addEventListener(event,e=>{
 if(!e.target.dataset.tip)return
 $('hint')?.remove();let tip=document.createElement('div');tip.id='hint';tip.className='hint';tip.textContent=e.target.dataset.tip;let plot=e.target.parentElement;plot.append(tip);tip.style.left=Math.max(-24,Math.min(plot.clientWidth-tip.offsetWidth,e.target.offsetLeft-70))+'px'
})
for(let event of ['mouseout','focusout'])document.addEventListener(event,e=>{if(e.target.dataset.tip)$('hint')?.remove()})
addEventListener('hashchange',safe(async()=>{scrollTo(0,0);await render()}))
let polling=false
setInterval(async()=>{
 if(document.hidden||polling||sending||$('popup').open)return
 polling=true
 try{
 if(view==='chat')await readChat()
 else if($('page')){
 const previous=JSON.stringify(rows),id=active,version=epoch
 await sync()
 if(version!==epoch)return
 let changed=previous!==JSON.stringify(rows)
 if(['conversations','shipments','agent-activity'].includes(view)&&(param||view==='conversations')&&id&&!find(id)?.sample){
 let log=await api('detail',{id})
 if(version!==epoch)return
 changed ||= JSON.stringify(cache[id])!==JSON.stringify(log)
 }
 if(changed&&!document.activeElement.matches('input,select,textarea')&&!['brands','settings','demo'].includes(view))await render()
 if($('live'))$('live').innerHTML='<i class="dot"></i><span>Live</span>'
 }
 }catch{if($('live'))$('live').textContent='Offline'}finally{polling=false}
},5000)
safe(boot)()
