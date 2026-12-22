"""Run only against your own disposable CTMS demo instance."""
import uuid
from locust import HttpUser, task, between, events
from locust.exception import StopUser

accounts=iter(range(1,301))
@events.test_start.add_listener
def reset(environment, **kwargs):
    global accounts
    accounts=iter(range(1,301))

class Student(HttpUser):
    wait_time=between(2,5)
    def on_start(self):
        try: n=next(accounts)
        except StopIteration: raise StopUser()
        with self.client.post("/api/auth/login",json={"email":f"load-{n:03}@ctms.example.com","password":"LoadOnly123!"},name="login",catch_response=True) as response:
            if response.status_code!=200:
                response.failure("Login failed"); raise StopUser()
            self.client.headers.update({"Authorization":"Bearer "+response.json()["access_token"]})
        self.request_id=None
    @task(4)
    def dashboard(self):
        self.client.get("/api/requests",name="student requests")
        self.client.get("/api/requests/summary",name="student summary")
    @task(3)
    def notifications(self):
        self.client.get("/api/notifications",name="notifications")
    @task(2)
    def profile_details(self):
        self.client.get("/api/academic-records",name="academic profile")
        if self.request_id:
            self.client.get("/api/requests/"+self.request_id,name="request details")
    @task(1)
    def submit(self):
        with self.client.post("/api/requests",data={"source_institution":"Load Test University","source_course_code":"LT-"+uuid.uuid4().hex[:16],"source_course_title":"Synthetic workload","source_credits":4,"request_type":"EXCHANGE"},files={"documents":("test.pdf",b"%PDF-1.4\n%%EOF\n","application/pdf")},name="submit multipart",catch_response=True) as r:
            if r.status_code==201:self.request_id=r.json()["id"]
            else:r.failure(f"Expected 201, got {r.status_code}")
    def on_stop(self):
        if self.client.headers.get("Authorization"): self.client.post("/api/auth/logout",name="logout")

@events.quitting.add_listener
def check_thresholds(environment,**kwargs):
    stats=environment.stats
    if (stats.total.num_requests==0 or stats.total.fail_ratio>0.01 or
        stats.total.get_response_time_percentile(.95)>2000):
        environment.process_exit_code=1
