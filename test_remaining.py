import os,json,time,hmac,hashlib,tempfile
path=tempfile.mktemp(suffix=".db")
os.environ.update(DATABASE_URL="sqlite:///"+path,APP_ENCRYPTION_KEY="-YDE5zZJUgmGcXz_JBQePZ76uGycqMhJu8KZhmcczDc=",STRIPE_WEBHOOK_SECRET="testsecret",SUPERADMIN_EMAIL="owner@test.local")
from fastapi.testclient import TestClient
import app
c=TestClient(app.app)
r=c.get("/signup"); csrf=r.cookies["fx_csrf"]
r=c.post("/signup",data={"_csrf":csrf,"business_name":"Test FX","name":"Owner","email":"owner@test.local","password":"Password123"},cookies={"fx_csrf":csrf},follow_redirects=False); assert r.status_code==303,r.text
cookies=dict(r.cookies); cookies["fx_csrf"]=csrf
assert c.get("/billing",cookies=cookies).status_code==200
assert c.get("/platform",cookies=cookies).status_code==200
with app.SessionLocal() as db: sub=db.scalar(app.select(app.Subscription)); oid=sub.organization_id; branch=db.scalar(app.select(app.Branch))
event={"id":"evt_1","type":"checkout.session.completed","data":{"object":{"client_reference_id":str(oid),"customer":"cus_1","subscription":"sub_1","metadata":{"plan":"PRO"}}}}
raw=json.dumps(event,separators=(",",":")).encode(); ts=int(time.time()); signature=hmac.new(b"testsecret",str(ts).encode()+b"."+raw,hashlib.sha256).hexdigest(); headers={"stripe-signature":f"t={ts},v1={signature}"}
assert c.post("/webhooks/stripe",content=raw,headers=headers).status_code==200
assert c.post("/webhooks/stripe",content=raw,headers=headers).json()["duplicate"]
with app.SessionLocal() as db: sub=db.scalar(app.select(app.Subscription)); assert (sub.plan,sub.status)==("PRO","ACTIVE")
r=c.get("/integrations/whatsapp",cookies=cookies); assert r.status_code==200,r.text
r=c.post("/integrations/whatsapp",data={"_csrf":csrf,"branch_id":branch.id,"phone_number_id":"pid-test","business_phone":"6012","access_token":"token"},cookies=cookies,follow_redirects=False); assert r.status_code==303,r.text
payload={"entry":[{"changes":[{"value":{"metadata":{"phone_number_id":"pid-test"},"messages":[{"id":"wamid-1","from":"60123","type":"text","text":{"body":"BUY USD 100 @ 4.20 FROM Ali PAID 100"}}]}}]}]}
assert c.post("/webhooks/whatsapp",json=payload).status_code==200
with app.SessionLocal() as db: assert db.scalar(app.select(app.TenantInboxMessage)).status=="IMPORTED"; assert db.scalar(app.select(app.Deal).where(app.Deal.external_id=="wamid-1"))
assert c.get("/health").headers["x-content-type-options"]=="nosniff"
print("remaining SaaS flows: PASS")
