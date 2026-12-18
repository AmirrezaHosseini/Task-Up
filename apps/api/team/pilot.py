"""Local pilot checks, run via manage.py test team.pilot on a disposable DB."""
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from statistics import quantiles
from tempfile import TemporaryDirectory
from time import perf_counter

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connections
from django.test import TransactionTestCase
from django.utils.timezone import localdate
from rest_framework.test import APIClient

from team.models import Workspace, Member, Task, Document
from team.services import new_project


class Pilot(TransactionTestCase):
    def test_parallel_board(self):
        users = [User.objects.create(username=f"test{i}", first_name=f"Test {i}") for i in range(10)]
        project = new_project(Workspace.objects.create(name="Pilot", owner=users[0]), "Test", "PIL")
        Member.objects.bulk_create([Member(user=u, project=project) for u in users[1:]])
        todo, doing, *_ = project.stages.all()
        active = project.sprints.create(name="Launch", start=localdate(), end=localdate(), state="active")
        tasks = Task.objects.bulk_create([
            Task(number=i+1, project=project, author=users[i % 10], stage=todo,
                 rank=(i+1)*1024, title=f"Task {i+1}", sprint=active if i<100 else None)
            for i in range(1000)
        ])
        Task.assignees.through.objects.bulk_create([
            Task.assignees.through(task_id=t.pk, user_id=users[i % 10].pk) for i, t in enumerate(tasks)
        ])
        url = f"/api/v1/projects/{project.pk}/"

        def run(i):
            client = APIClient()
            try:
                client.force_login(users[i])
                samples = []
                for j in range(2):
                    start = perf_counter()
                    response = client.get(url)
                    middle = perf_counter()
                    self.assertEqual(len(response.json()["tasks"]), 1000)
                    t = tasks[i+j*10]
                    edit_start = perf_counter()
                    result = client.patch(url+f"tasks/{t.pk}", {"version":1,"stage":doing.pk}, format="json")
                    end = perf_counter()
                    self.assertEqual(result.status_code, 200)
                    samples.append(((middle-start)*1000, (end-edit_start)*1000))
                return samples
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=10) as pool:
            samples = [s for rows in pool.map(run, range(10)) for s in rows]
        for name, data in zip(["GET board", "PATCH move"], zip(*samples)):
            print(name, "p95 in-process (ms):", round(quantiles(data, n=100, method="inclusive")[94]))
        self.assertEqual(project.tasks.filter(stage=doing).values("rank").distinct().order_by().count(), 20)

    def test_fixture_restore(self):
        call_command("seed_demo")
        sample = Task.objects.get(number=42)
        before = (sample.entries.count(), sample.documents.get().history.get().body)
        with TemporaryDirectory() as folder:
            filename = str(Path(folder) / "backup.json")
            with open(filename, "w", encoding="utf-8") as out:
                call_command("dumpdata", "auth.user", "team", stdout=out, verbosity=0)
            call_command("flush", interactive=False, verbosity=0, stdout=StringIO())
            self.assertFalse(Task.objects.exists())
            call_command("loaddata", filename, verbosity=0)
        restored = Task.objects.get(number=42)
        self.assertEqual(before, (restored.entries.count(), restored.documents.get().history.get().body))
        self.assertEqual(Document.objects.count(), 2)
