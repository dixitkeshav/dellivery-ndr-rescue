let filterInbox='All',chatEvents=[],sending=false
function bubbles(log,customer=false){
 return log.map(([t,k,v])=>{
 if(!['Customer','Rescue','Desk'].includes(k))return customer?'':'<div class="center meta" style="margin-block:12px;overflow-wrap:anywhere">'+esc(eventLabel(k,v))+'</div>'
 return '<div class="message '+((k==='Customer')===customer?'mine':'')+'"><small>'+({Customer:customer?'You':'Customer',Desk:'Operator',Rescue:'Dellivery Support'}[k])+' · '+clock(t)+'</small>'+esc(v)+'</div>'
 }).join('')
}
function composer(){return '<form class="flex" id="compose"><input class="grow" required autocomplete="off" id="message" aria-label="Message" placeholder="Write a message…" maxlength="1500"><button class="primary" aria-label="Send message">'+icon('send')+'</button></form>'}
const inFilter=x=>filterInbox==='All'||(filterInbox==='Interactive'?!x.sample:filterInbox==='Agent'?owner(x)==='Agent':state(x.state)===filterInbox)
function inbox(r){
 const list=rows.filter(inFilter)
 return heading('Conversations','Follow the conversation or take over when a customer needs help.',r&&!r.sample?'<a class="btn" target="_blank" rel="noopener" href="#/chat/'+r.id+'">'+icon('external-link')+'Customer chat</a>':'')+'<div class="inbox card"><section><div class="pad"><select aria-label="Filter conversations" style="width:100%" id="inboxFilter">'+options(['All','Interactive','Agent','Waiting for reply','Human review','Resolved','Verification pending'],filterInbox)+'</select></div>'+list.map(x=>'<a class="line link '+(x.id===r?.id?'sel':'')+'" href="#/conversations/'+x.id+'"><div class="grow"><div class="bar"><b>'+esc(x.brand)+'</b><small>'+age(x.created)+'</small></div><small>'+x.awb+' · '+esc(langs[x.lang])+'</small><small class="clip">'+esc(events(x).filter(e=>['Customer','Desk','Rescue'].includes(e[1])).at(-1)?.[2]||state(x.state))+'</small></div></a>').join('')+(!list.length?empty('No matches'):'')+'</section>'+(r?'<section class="column"><div class="bar pad"><div><b>'+esc(r.brand)+'</b><br><small>'+r.awb+' · '+esc(langs[r.lang])+'</small></div>'+controls(r)+'</div><hr><div class="scroll pad" id="feed">'+bubbles(events(r))+'</div><hr><div class="pad">'+(!r.sample&&r.state==='Human'?composer():'<div class="bar"><small>'+esc(r.sample?'Read-only sample':openCase(r)?'Agent handling · '+state(r.state):state(r.state))+'</small>'+link('shipments/'+r.awb,'View shipment','','textlink')+'</div>')+'</div></section><section class="pad stack"><h2>Shipment context</h2>'+context(r)+link('agent-activity/'+r.id,'View trace','activity')+'</section>':empty('Choose a conversation'))+'</div>'
}
function customer(){
 $('root').innerHTML='<div class="chat column"><header class="flex">'+logo+'<div><b>Dellivery Support</b><br><small id="chatName">Shipment assistance</small></div></header><div class="scroll pad" id="feed" aria-live="polite"></div><footer class="stack"><div id="suggest" class="flex wrap"></div>'+composer()+'<small>Send STOP to opt out. Never share a password or payment code.</small></footer></div>'
}
async function readChat(){
 const id=param,log=await api('chat',{id})
 if(view!=='chat'||id!==param||JSON.stringify(log)===JSON.stringify(chatEvents))return
 chatEvents=log
 $('feed').innerHTML=bubbles(log,true)
 $('chatName').textContent=(log[0]?.[2]?.split(' · ')[0]||'Order')+' · Shipment assistance'
 if(/^stop$/i.test(log.at(-1)?.[2]?.trim())||sessionStorage.getItem('muted:'+id)){
 $('compose').style.display='none';$('suggest').textContent='You opted out of messages.';return
 }
 const tail=log.at(-1),confirmed=/Confirm with|पुष्टि करें|confirm karein|உறுதி செய்யவும்/.test(tail?.[2])
 let hints=confirmed?[/[ऀ-ॿ]/.test(tail[2])?'हाँ':/[஀-௿]/.test(tail[2])?'ஆம்':/karein/.test(tail[2])?'Haan':'Yes','No']:log.length===1?['Today evening','Pay online','Human agent']:[]
 $('suggest').innerHTML=hints.map(s=>btn('suggest',s,'','',s)).join('')
 $('feed').scrollTop=$('feed').scrollHeight
}
async function sendMessage(text){
 if(sending||!text.trim())return
 const input=$('message'),id=active,customerView=view==='chat'
 sending=true;input.disabled=true;input.placeholder='Sending…'
 try{
 if(customerView){const cid=param;await api('chat',{id:cid,text});if(cid!==param)return;await readChat();if(/^stop$/i.test(text.trim())){sessionStorage.setItem('muted:'+cid,'1');$('compose').style.display='none';$('suggest').textContent='You opted out of messages.'}}
 else {cache[id]=await api('reply',{id,text});await render()}
 input.value=''
 }finally{sending=false;input.disabled=false;input.placeholder='Write a message…';$('message')?.focus()}
}
