import importlib, os
from pathlib import Path
TEST_DB=Path("/tmp/fx_saas_isolation_20260728.db")
if TEST_DB.exists(): TEST_DB.unlink()
os.environ["DATABASE_URL"]=f"sqlite:///{TEST_DB}"
appmod=importlib.import_module("app")
from fastapi.testclient import TestClient

def token(c, page="/signup"):
    c.get(page); return c.cookies.get("fx_csrf")

def signup(c,b,e): return c.post("/signup",data={"business_name":b,"name":"Owner","email":e,"password":"SafePass123","_csrf":token(c)},follow_redirects=False)

def test_saas_isolation_receipt_and_login():
    a,b=TestClient(appmod.app),TestClient(appmod.app)
    assert signup(a,"Alpha Exchange","alpha@example.com").status_code==303
    assert signup(b,"Beta Exchange","beta@example.com").status_code==303
    assert "Alpha Exchange" in a.get("/app").text and "Alpha Exchange" not in b.get("/app").text
    with appmod.SessionLocal() as db:
        ua=db.scalar(appmod.select(appmod.User).where(appmod.User.email=="alpha@example.com")); ub=db.scalar(appmod.select(appmod.User).where(appmod.User.email=="beta@example.com")); ba=appmod.branch_ids(db,ua)[0]; bb=appmod.branch_ids(db,ub)[0]
    payload={"_csrf":a.cookies.get("fx_csrf"),"branch_id":ba,"contact_name":"Alice","kind":"BUY","currency":"USD","foreign_amount":"1000","buy_rate":"4.20","sell_rate":"0","paid_amount":"2000","phone":"","notes":"SaaS test"}
    assert a.post("/deals",data=payload,follow_redirects=False).status_code==303
    payload["contact_name"]="Intruder"; assert b.post("/deals",data=payload).status_code==403
    assert "Alice" in a.get("/app").text and "Alice" not in b.get("/app").text
    with appmod.SessionLocal() as db:
        deal=db.scalar(appmod.select(appmod.Deal).where(appmod.Deal.branch_id==ba)); receipt=db.scalar(appmod.select(appmod.Receipt).where(appmod.Receipt.deal_id==deal.id))
    assert b.get(f"/r/{receipt.public_token}").status_code==200
    assert b.get(f"/receipts/{deal.id}").status_code==404 and ba!=bb
    guest=TestClient(appmod.app)
    landing=guest.get("/",follow_redirects=False)
    assert landing.status_code==200 and "Start free" in landing.text
    assert guest.get("/app",follow_redirects=False).status_code==303
    csrf=token(guest,"/login")
    login=guest.post("/login",data={"email":"alpha@example.com","password":"SafePass123","_csrf":csrf},follow_redirects=False)
    assert login.status_code==303 and login.headers.get("location","").endswith("/app") and guest.get("/team").status_code==200
    assert guest.get("/register").status_code==200 or guest.get("/register",follow_redirects=False).status_code in {200,303}
