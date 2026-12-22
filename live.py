import os,json,urllib.request as u,sys
from datetime import timedelta
import rescue as r
key=open(sys.argv[1]).read().strip()
def post(path,b):
 return json.load(u.urlopen(u.Request('http://127.0.0.1:8041/api/eval/conversations'+path,json.dumps(b).encode(),{'Content-Type':'application/json'})))
for i,(msg,action) in enumerate([('tomorrow morning','reattempt'),('Cancel it','rto'),('pay online','payment-mode'),('STOP','opt-out'),('Flat 302, Lane 3, near SBI ATM, pin 110016','address')],int(sys.argv[2])):
 a=sys.argv[3]+str(i).zfill(3)
 x=post('',dict(awb=a,tms_api_key=key))
 assert set(x)=={'conversation_id','messages'} and list(x['messages'][0])==['text']
 for t in [msg,'Yes','Yes']:
  y=post('/'+x['conversation_id']+'/messages',dict(text=t))
  assert list(y)==['messages']
 s=r.api(key,'shipments/'+a)
 print(action,s['status'],s['payment_mode'],s['opted_out'],len(s['timeline']),flush=True)
 assert len(s['timeline'])==2
 assert {'reattempt':s['status']=='REATTEMPT_SCHEDULED','address':s['address']['pincode']=='110016','rto':s['status']=='RTO_CONFIRMED','payment-mode':s['payment_mode']=='PREPAID_PENDING','opt-out':s['opted_out']}[action]
 if action=='opt-out':assert y=={'messages':[]}
 else:assert y=={'messages':[]},y
