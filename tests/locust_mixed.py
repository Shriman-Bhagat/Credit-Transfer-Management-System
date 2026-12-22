"""300 total virtual users: 296 students plus one each of the four staff roles.
Run on a disposable local demo stack. Staff mutations are intentionally limited
to actual pending synthetic requests; run on a fresh isolated database.
"""
from locust import HttpUser, task, between
from locustfile import Student  # includes the account allocator and thresholds

class StaffBase(HttpUser):
    abstract=True
    wait_time=between(3,7)
    email=""
    password=""
    def on_start(self):
        response=self.client.post("/api/auth/login",json={"email":self.email+"@ctms.example.com","password":self.password},name="staff login")
        if response.status_code!=200:
            from locust.exception import StopUser
            raise StopUser()
        self.client.headers.update({"Authorization":"Bearer "+response.json()["access_token"]})
    def on_stop(self):
        if self.client.headers.get("Authorization"):self.client.post("/api/auth/logout",name="staff logout")

class Coordinator(StaffBase):
    fixed_count=1
    email="coordinator"
    password="Coordinator123!"
    @task
    def review(self):
        r=self.client.get("/api/staff/requests",name="coordinator queue")
        if r.status_code!=200:return
        rows=[x for x in r.json() if x["source_institution"]=="Load Test University"]
        if not rows:return
        item=rows[0]
        courses=self.client.get("/api/staff/courses",name="course references")
        if courses.status_code!=200 or not courses.json():return
        response=self.client.post("/api/staff/requests/"+item["id"]+"/mapping",json={"course_id":courses.json()[0]["id"],"comparison_note":"Synthetic load test"},name="map synthetic request")
        if response.status_code==200:
            self.client.post("/api/staff/requests/"+item["id"]+"/coordinator-decision",json={"decision":"APPROVE"},name="coordinator approve")
class Dean(StaffBase):
    fixed_count=1
    email="dean"
    password="Dean123!"
    @task
    def review(self):
        r=self.client.get("/api/staff/requests",name="final review queue")
        if r.status_code!=200:return
        rows=[x for x in r.json() if x["source_institution"]=="Load Test University"]
        if rows:self.client.post("/api/staff/requests/"+rows[0]["id"]+"/final-decision",json={"decision":"APPROVE"},name="final approve")
class Office(StaffBase):
    fixed_count=1
    email="office"
    password="Office123!"
    @task
    def report(self):
        self.client.get("/api/staff/search?q=LT-",name="office search")
        self.client.get("/api/staff/reports",name="office report")
        self.client.get("/api/academic-records",name="office records")
class Admin(StaffBase):
    fixed_count=1
    email="admin"
    password="Admin123!"
    @task
    def monitor(self):
        self.client.get("/api/admin/users",name="admin users page")
        self.client.get("/api/staff/reports",name="admin report")
