const icon=(name,n=17)=>'<svg aria-hidden="true" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'+(icons[name]||icons.package)+'</svg>'
const logo='<svg width="30" height="32" viewBox="0 0 32 32" fill="none"><path d="M3 9 16 2 29 9 16 16Z M3 13 14 19V31L3 24Z" fill="var(--green)"/><path d="M18 19 29 13V24L18 31Z" fill="var(--green)" opacity=".6"/></svg>'
const brand='<div class="brand">'+logo+'<span>Dellivery <span>Rescue</span></span></div>'
const btn=(a,str='',ic='',cls='',v='')=>'<button class="'+cls+'" data-act="'+a+'" data-val="'+esc(v)+'">'+(ic?icon(ic):'')+esc(str)+'</button>'
const ib=(a,ic,title,v='')=>'<button data-act="'+a+'" data-val="'+esc(v)+'" class="icon" title="'+esc(title)+'" aria-label="'+esc(title)+'">'+icon(ic,18)+'</button>'
const link=(href,s,ic='',cls='btn')=>'<a class="'+cls+'" href="#/'+href+'">'+(ic?icon(ic):'')+esc(s)+'</a>'
const badge=(label,tone='muted')=>'<span class="tag '+tone+'"><i class="dot"></i>'+esc(label)+'</span>'
const status=r=>badge(state(r.state),tones[r.state]),empty=s=>'<div class="empty">'+esc(s)+'</div>'
const options=(list,current)=>list.map(v=>'<option '+(String(v)===String(current)?'selected':'')+'>'+esc(v)+'</option>').join('')
const fields=obj=>'<div class="fields">'+Object.entries(obj).map(([k,v])=>'<div><small>'+esc(k)+'</small><b>'+esc(v||'—')+'</b></div>').join('')+'</div>'
const head=(title,right='')=>'<div class="bar cardhead"><h2>'+esc(title)+'</h2>'+right+'</div>'
const heading=(title,sub,controls='')=>'<div class="bar heading"><div><h1>'+esc(title)+'</h1><p>'+esc(sub)+'</p></div><div class="flex wrap">'+controls+'</div></div>'
const tabs=(a,list,v)=>'<div class="tabs">'+list.map(x=>btn(a,x,'',x===v?'active':'',x)).join('')+'</div>'
const pages={overview:['Overview','layout-dashboard'],shipments:['Shipments','package'],conversations:['Conversations','messages-square'],'agent-activity':['Agent activity','activity'],analytics:['Analytics','chart-no-axes-combined'],brands:['Brands','building-2'],evidence:['Sandbox feed','database'],settings:['Settings','settings'],demo:['Guided demo','circle-play']}
const initials=s=>s.split(' ').map(x=>x[0]).join('').slice(0,2).toUpperCase()
let timer
function toast(s){$('toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('toast').textContent='',3400)}
function dialog(title,body,drawer=false){
 let d=$('popup');d.className=drawer?'drawer':'';d.innerHTML='<div class="stack"><div class="bar"><h2>'+esc(title)+'</h2>'+ib('close','x','Close')+'</div>'+body+'</div>';if(!d.open)d.showModal();d.querySelector('[autofocus]')?.focus()
}
function shell(){
 document.body.classList.remove('open')
 const nav=Object.entries(pages).map(([id,[s,ic]])=>({overview:'<p>Workspace</p>',analytics:'<p>Intelligence</p>',settings:'<p>System</p>'}[id]||'')+'<a title="'+s+'" href="#/'+id+'" class="nav '+(view===id?'sel':'')+'">'+icon(ic,18)+'<span>'+s+'</span>'+(id==='shipments'?'<span class="count">'+stats(rows).open+'</span>':'')+'</a>').join('')
 $('root').innerHTML='<div id="shade" data-act="collapse"></div><aside>'+brand+'<button class="workspace" data-act="profile">'+icon('building-2')+'<span class="grow clip" style="text-align:left">'+(demo?'Demo workspace':'Operations desk')+'</span><span>'+icon('chevrons-up-down',14)+'</span></button><nav>'+nav+'</nav><a class="health flex" href="#/settings"><i class="dot '+(health?'green':'amber')+'"></i><span>'+(health?'System operational':'Health unavailable')+'</span></a><a href="https://github.com/dixitkeshav/dellivery-ndr-rescue" target="_blank" rel="noopener" class="nav" aria-label="GitHub repository">'+icon('external-link')+'<span>GitHub repository</span></a><div class="profile"><span class="avatar">'+esc(initials(prefs.name))+'</span><span class="grow clip">'+esc(prefs.name)+'<br><small>Operator</small></span>'+ib('profile','chevrons-up-down','Account menu')+'</div></aside><div class="body"><header class="bar"><div class="crumb">'+ib('collapse','panel-left','Toggle sidebar')+'<span>Workspace</span>'+icon('chevron-right',14)+'<b>'+pages[view][0]+'</b></div><div class="flex"><button class="quick" data-act="global" aria-label="Search workspace">'+icon('search')+'<span>Search workspace</span><span class="key">⌘ K</span></button><div id="live" class="live flex"><i class="dot"></i><span>Live</span></div>'+ib('theme',prefs.theme==='Dark'?'sun':'moon','Switch theme')+'<div class="'+(prefs.alerts&&attention().length?'bell':'')+'">'+ib('alerts','bell','Notifications')+'</div></div></header><main id="page"><div class="skeleton"></div></main></div>'
}
function profile(){
 dialog('Workspace','<div class="flex"><span class="avatar">'+esc(initials(prefs.name))+'</span><b>'+esc(prefs.name)+'</b>'+badge(demo?'Demo':'Operator','green')+'</div><p>'+(demo?'Interactive simulation. Open Sandbox feed for real TMS events.':'Connected to the configured operator account.')+'</p>'+link('settings','Workspace settings','settings')+btn('login','Switch account','user-round')+btn('logout','Sign out','log-out'))
}
function login(error=''){
 $('popup').close();$('root').innerHTML='<div class="center" style="min-height:100dvh;padding:16px"><form id="login" class="card pad stack" style="width:min(380px,90vw);text-align:left">'+brand+'<h1>Operations desk</h1><label>Operator token<input type="password" id="pass" required autocomplete="current-password"></label><button class="primary">Sign in</button>'+btn('enter','Explore demo','circle-play').replace('<button','<button type="button"')+'<small role="alert">'+esc(error||'Use fictional details in the demo workspace.')+'</small></form></div>'
}
function searchGlobal(q=''){
 q=q.trim().toLowerCase()
 $('results').innerHTML=[...Object.entries(pages).filter(([,p])=>p[0].toLowerCase().includes(q)).map(([k,p])=>link(k,p[0],p[1],'item')),...brands().filter(b=>b.toLowerCase().includes(q)).map(b=>link('brands/'+encodeURIComponent(b),b,'building-2','item')),...rows.filter(r=>[r.awb,r.brand,reasons[r.reason],state(r.state),langs[r.lang],r.id].join(' ').toLowerCase().includes(q)).slice(0,12).map(r=>'<div class="bar">'+link('shipments/'+r.awb,r.awb+' · '+r.brand,'package','ghost flex')+link('conversations/'+r.id,'Chat','messages-square','textlink flex')+'</div>')].join('')||empty('No results')
}
