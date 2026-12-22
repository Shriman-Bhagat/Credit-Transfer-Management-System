"""Black-box acceptance suite for disposable demo CTMS, using actual PostgreSQL."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo
import uuid
import httpx

BASE=os.getenv("CTMS_BASE_URL","http://localhost:5173").rstrip("/")+"/api"
if os.getenv("CTMS_TEST_ALLOW_REMOTE")!="1" and not BASE.startswith(("http://localhost:","http://127.0.0.1:")):
    raise SystemExit("Only local demo targets allowed by default")
client=httpx.Client(base_url=BASE,timeout=30,trust_env=False)
n=0

def call(method,path,expected=200,token=None,**kwargs):
    global n
    headers={"Authorization":"Bearer "+token} if token else {}
    r=client.request(method,path,headers=headers,**kwargs)
    assert r.status_code==expected,(method,path,expected,r.status_code,r.text[:500])
    n+=1
    print(f"PASS {method} {path} -> {expected}")
    return r.json() if "application/json" in r.headers.get("content-type","") else r.content

def login(role,password):
    return call("POST","/auth/login",json={"email":role+"@ctms.example.com","password":password})["access_token"]
def post(path,token,payload=None,expected=200):
    return call("POST",path,expected,token,json=payload or {})
def newstudent(department="CSE"):
    email=f"test-{uuid.uuid4().hex[:16]}@ctms.example.com"
    data={"email":email,"name":"Acceptance Student","password":"Test12345!","department":department}
    u=post("/auth/register",None,data,201)
    t=call("POST","/auth/login",json={"email":email,"password":data["password"]})["access_token"]
    return u,t
def form(code):
    return {"source_institution":"Test University","source_course_code":code,"source_course_title":"Test Algorithms","source_credits":4,"request_type":"EXCHANGE"}
def upload(token,code,expected=201,path="/requests",files=True):
    return call("POST",path,expected,token,data=form(code),files={"documents":("test.pdf",b"%PDF-1.4\n%%EOF\n","application/pdf")} if files else None)
def decision(r,token,stage,decision="APPROVE",comment=None,expected=200):
    return post(f"/staff/requests/{r}/{stage}-decision",token,{"decision":decision,"comment":comment},expected)

def main():
    call("GET","/requests",401)
    call("POST","/auth/login",401,json={"email":"student@ctms.example.com","password":"wrong"})
    coord=login("coordinator","Coordinator123!")
    dean=login("dean","Dean123!")
    office=login("office","Office123!")
    admin=login("admin","Admin123!")
    u,student=newstudent()
    _,other=newstudent()
    _,unroutable=newstudent("NO-COORDINATOR")
    course=call("GET","/staff/courses",token=coord)[0]
    unique=uuid.uuid4().hex[:10]
    # FR6-8, BR1/5/9, AC1-7
    upload(unroutable,"NO-"+unique,409)
    upload(coord,"NOT-STUDENT-"+unique,403)
    upload(student,"MISSING-"+unique,422,files=False)
    call("POST","/requests",415,student,data=form("BAD-"+unique),files={"documents":("test.pdf",b"not pdf","application/pdf")})
    draft=call("POST","/requests?draft=true",201,student,data={"source_course_code":"D-"+unique})
    assert draft["current_status"]=="DRAFT" and draft["current_stage"] is None
    draft_id=draft["id"]
    call("POST","/requests?draft=true&draft_id="+draft_id,404,other,data=form("steal"))
    r=upload(student,"A-"+unique,path="/requests?draft_id="+draft_id)
    rid=r["id"];assert rid==draft_id and r["current_stage"]=="COORDINATOR_REVIEW"
    upload(student,"A-"+unique,409)
    call("GET","/requests/"+rid,404,other)
    detail=call("GET","/requests/"+rid,token=student);doc=detail["documents"][0]["id"]
    call("GET","/staff/documents/"+doc,403,other)
    call("GET","/staff/documents/"+doc,403,dean)
    call("GET","/staff/documents/"+doc,403,admin)
    call("GET","/staff/documents/"+doc,200,coord)
    call("GET","/staff/requests/"+rid,403,office)
    decision(rid,dean,"final",expected=409)
    decision(rid,admin,"coordinator",expected=403)
    decision(rid,coord,"coordinator",expected=422)
    decision(rid,coord,"coordinator","REJECT",expected=422)
    post("/staff/requests/"+rid+"/mapping",coord,{"course_id":course["id"],"comparison_note":"Equivalent"},200)
    decision(rid,coord,"coordinator")
    decision(rid,coord,"coordinator",expected=409)
    detail=call("GET","/staff/requests/"+rid,token=dean);assert detail["history"] and detail["mappings"]
    call("GET","/staff/documents/"+doc,200,dean)
    decision(rid,dean,"final","REJECT",expected=422)
    # Both concurrent decisions target the same locked row, exactly one succeeds.
    def attempt():
        return httpx.post(BASE+"/staff/requests/"+rid+"/final-decision",headers={"Authorization":"Bearer "+dean},json={"decision":"APPROVE"},timeout=30,trust_env=False).status_code
    with ThreadPoolExecutor(max_workers=2) as ex:
        codes=sorted(ex.map(lambda _:attempt(),range(2)))
    assert codes==[200,409],codes
    print("PASS concurrent final decision -> exactly one approval")
    profile=call("GET","/academic-records",token=student)
    assert len(profile)==1 and profile[0]["accepted_credits"]==course["credits"] and profile[0]["request_id"]==rid
    assert not call("GET","/academic-records",token=other)
    rec=profile[0]["id"]
    post("/academic-records/"+rec+"/confirm",admin,{},403)
    post("/academic-records/"+rec+"/confirm",office,{"note":"Verified"})
    post("/academic-records/"+rec+"/confirm",office,{},409)
    call("PATCH","/academic-records/"+rec,403,student,json={"accepted_credits":1,"confirmation_note":"bad"})
    call("PATCH","/academic-records/"+rec,200,office,json={"accepted_credits":3,"confirmation_note":"Authorized correction"})
    assert call("GET","/academic-records",token=student)[0]["accepted_credits"]==3
    notices=call("GET","/notifications",token=student)
    assert len(notices)>=4
    post("/notifications/"+notices[0]["id"]+"/read",other,expected=404)
    post("/notifications/"+notices[0]["id"]+"/read",student)
    detail=call("GET","/requests/"+rid,token=student);assert detail["current_status"]=="FINAL_APPROVED" and all(h["actor"] for h in detail["history"])
    today=datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    results=call("GET",f"/staff/search?q=A-{unique}&department=CSE&status=FINAL_APPROVED&start_date={today}&end_date={today}",token=office)
    assert any(x["id"]==rid for x in results)
    report=call("GET",f"/staff/reports?start_date={today}&end_date={today}",token=office);assert report["approved"]>=1
    call("GET","/staff/reports",403,student)
    # rejection at both stages and withdrawal; terminal states cannot be modified
    a=upload(student,"R1-"+unique)["id"]
    decision(a,coord,"coordinator","REJECT","Not equivalent")
    decision(a,dean,"final",expected=409)
    b=upload(student,"R2-"+unique)["id"]
    post("/staff/requests/"+b+"/mapping",coord,{"course_id":course["id"]})
    decision(b,coord,"coordinator")
    decision(b,dean,"final","REJECT","Policy mismatch")
    w=upload(student,"W-"+unique)["id"]
    post("/requests/"+w+"/withdraw",student)
    decision(w,coord,"coordinator",expected=409)
    # duplicate pending requests: database partial unique index decides the race.
    def concurrent_submit():
        return httpx.post(BASE+"/requests",headers={"Authorization":"Bearer "+student},
            data=form("RACE-"+unique),files={"documents":("test.pdf",b"%PDF-1.4\n%%EOF\n","application/pdf")},timeout=30,trust_env=False).status_code
    with ThreadPoolExecutor(max_workers=2) as ex:
        duplicate_codes=sorted(ex.map(lambda _:concurrent_submit(),range(2)))
    assert duplicate_codes==[201,409],duplicate_codes
    print("PASS simultaneous duplicate submission")
    # reference data and role administration
    c=post("/admin/courses",admin,{"code":"TEST-"+unique,"title":"Synthetic course","credits":3,"department":"CSE"})
    call("PATCH","/admin/courses/"+c["id"],200,admin,json={"title":"Updated synthetic course","credits":4,"department":"CSE","is_active":False})
    assert all(x["id"]!=c["id"] for x in call("GET","/staff/courses",token=coord))
    call("PATCH","/admin/users/"+u["id"],200,admin,json={"role":"STUDENT","department":"CSE","is_active":False})
    call("GET","/auth/me",401,student)
    post("/auth/logout",other)
    call("GET","/auth/me",401,other)
    print(f"PASS: {n} HTTP assertions + concurrent decision assertion")

if __name__=="__main__": main()
