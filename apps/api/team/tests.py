from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from team.models import Workspace, Member, Task
from team.services import new_project


class ProductTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.member, cls.outside, cls.viewer = [
            User.objects.create_user(username=n+"@test.local", password="random-test", first_name=n)
            for n in ("sara", "reza", "guest", "viewer")]
        cls.p = new_project(Workspace.objects.create(owner=cls.owner, name="Team"), "Shop", "SH")
        Member.objects.create(project=cls.p, user=cls.member)
        Member.objects.create(project=cls.p, user=cls.viewer, role="viewer")
        cls.url = f"/api/v1/projects/{cls.p.id}/"
        cls.todo, cls.doing, cls.review, cls.done = cls.p.stages.all()

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.owner)

    def send(self, path, status=200, method="post", **payload):
        result = getattr(self.client, method)(self.url+path, payload, format="json")
        self.assertEqual(result.status_code, status, result.content)
        return result.json()

    def create(self, **kw):
        return self.send("tasks", 201, title="checkout", stage=self.todo.pk, **kw)

    def board(self):
        return self.client.get(self.url).json()

    def test_auth_csrf(self):
        c = APIClient(enforce_csrf_checks=True)
        self.assertIsNone(c.get("/api/v1/session").json()["user"])
        data = {"email": self.owner.username, "password": "random-test"}
        self.assertEqual(c.post("/api/v1/login", data, format="json").status_code, 403)
        self.assertEqual(c.post("/api/v1/login", data, format="json", HTTP_X_CSRFTOKEN=c.cookies["cu_csrf"].value).status_code, 200)
        self.assertEqual(c.get(self.url).status_code, 200)
        self.assertEqual(c.post(self.url+"tasks", {}).status_code, 403)

    def test_assignment_comment_conflict_and_order(self):
        a = self.create(assignees=[self.member.id])
        b = self.create()
        self.client.force_login(self.member)
        self.assertEqual(self.member.notices.count(), 1)
        path = "tasks/"+str(a["id"])
        self.send(path+"/entries", text="Hi @sara")
        self.assertEqual(self.owner.notices.count(), 1)
        self.send(path, method="patch", version=1, stage=self.doing.id)
        self.send(path, 409, "patch", version=1, stage=self.review.id)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url+path+"/entries").json()[1]["text"], "Hi @sara")
        self.send(path, method="patch", version=2, stage=self.todo.id, before=b["id"])
        self.assertEqual(self.board()["tasks"][0]["id"], a["id"])
        self.send(path, method="patch", version=3, stage=self.todo.id, before=None)
        self.assertEqual(self.board()["tasks"][0]["id"], b["id"])

    def test_permissions(self):
        t = self.create()
        self.send("tasks", 400, title="invalid", stage=self.todo.id, assignees=[self.outside.id])
        self.client.force_login(self.viewer)
        self.send("tasks", 403, title="x", stage=self.todo.id)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.send(f"tasks/{t['id']}/entries", 404, text="x")

    def test_sprint_history(self):
        def new(name):
            return self.send("sprints", action="create", name=name, start="2026-03-01", end="2026-03-10")["id"]
        s1, s2 = new("A"), new("B")
        self.send("sprints", action="start", id=s1)
        self.send("sprints", 400, action="start", id=s2)
        a = self.create(sprint=s1, points=3)
        b = self.create(sprint=s1)
        self.send(f"tasks/{b['id']}", method="patch", version=1, stage=self.done.id)
        self.send("sprints", 409, action="complete", id=s1, revision=0)
        self.send("sprints", action="complete", id=s1, destination=s2, revision=self.board()["revision"])
        row = Task.objects.get(pk=a["id"])
        self.assertEqual(row.sprint_id, s2)
        self.send(f"tasks/{row.id}", method="patch", version=row.version, points=8, stage=self.done.id)
        self.assertEqual(self.p.sprints.get(pk=s1).report[0]["points"], 3)
        self.assertFalse(self.p.sprints.get(pk=s1).report[0]["stage__done"])

    def test_docs(self):
        d = self.send("documents", title="Rules")
        path = "documents/"+str(d["id"])
        self.send(path, method="patch", title="New", version=1)
        self.send(path, 409, "patch", title="Stale", version=1)
        self.assertEqual(self.client.get(self.url+path+"?version=1").json()["title"], "Rules")
        t = self.create()
        self.send(f"tasks/{t['id']}/"+path, method="put")
        self.assertEqual(self.board()["tasks"][0]["documents"], [d["id"]])
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(self.url+path).status_code, 404)

    def test_invite_and_removal(self):
        token = self.send("members", action="invite")["token"]
        c = APIClient()
        c.force_login(self.outside)
        self.assertEqual(c.post("/api/v1/login", {"token":token}, format="json").status_code, 200)
        self.assertEqual(c.post("/api/v1/login", {"token":token}, format="json").status_code, 404)
        self.create(assignees=[self.outside.id])
        self.send("members", action="remove", id=self.outside.id)
        self.assertEqual(self.board()["tasks"][0]["assignees"], [])
        self.assertEqual(c.get(self.url).status_code, 404)

    def test_subtask(self):
        a = self.create()
        self.create(parent=a["id"])
        self.send(f"tasks/{a['id']}", 400, "patch", version=1, stage=self.done.pk)
