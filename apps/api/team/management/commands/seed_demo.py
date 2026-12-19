from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.timezone import localdate
from config.settings import secret
from team.models import Workspace, Member
from team.services import new_project, change_task


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **kwargs):
        if User.objects.filter(username="sara@example.test").exists():
            self.stdout.write("Demo already exists")
            return
        users = []
        for login, name in [("sara", "Sara"), ("reza", "Reza"), ("nima", "Nima"), ("leila", "Leila")]:
            email = login + "@example.test"
            users.append(User.objects.create_user(username=email, email=email, password=secret("DEMO_PASSWORD"), first_name=name))
        sara, reza, nima, leila = users
        ws = Workspace.objects.create(name="Product team", owner=sara)
        project = new_project(ws, "Checkout experience", "SHOP")
        project.role = "owner"
        for user in users[1:]:
            Member.objects.create(project=project, user=user, role="member")
        today = localdate()
        sprint = project.sprints.create(name="Sprint 12", goal="Simplify checkout and payments",
            start=today-timedelta(days=5), end=today+timedelta(days=8), state="active")
        project.sprints.create(name="Sprint 13", start=today+timedelta(days=9), end=today+timedelta(days=22))
        stages = list(project.stages.all())
        project.serial = 37
        tasks = []
        for title, column, who, label, priority, points, days, kind in [
            ("Track checkout starts", 3, 1, "Analytics", "normal", 2, -2, "task"),
            ("Confirm the address before payment", 3, 0, "Design", "high", 3, -1, "story"),
            ("Validate discount codes", 2, 2, "Backend", "high", 3, 1, "task"),
            ("Test payments with wallet credit", 2, 3, "QA", "normal", 2, 2, "task"),
            ("Prevent duplicate orders", 1, 1, "Payments", "urgent", 3, 0, "bug"),
            ("Design the address form", 1, 0, "Design", "normal", 5, 3, "story"),
            ("Adapt checkout for mobile", 1, 2, "Frontend", "high", 5, 2, "task"),
            ("Rewrite payment error messages", 0, 3, "Content", "normal", 2, 4, "task"),
            ("Show estimated delivery dates", 0, 2, "Frontend", "high", 3, 5, "story"),
            ("Show shipping costs in the cart", 0, 1, "Backend", "low", None, 10, "task"),
            ("Design the empty cart", 0, 0, "Design", "normal", 3, 7, "story"),
        ]:
            tasks.append(change_task(project, sara, dict(title=title, stage=stages[column].pk,
                assignees=[users[who].pk], label=label, priority=priority, points=points, kind=kind,
                description="Tapping Pay twice should create only one order." if kind=="bug" else "",
                due=str(today+timedelta(days=days)), sprint=sprint.pk if days <= 8 else None)))
        tasks[4].entries.create(user=sara, comment=True, text="@Reza This happens on mobile too.")
        tasks[4].entries.create(user=reza, comment=True, text="I reproduced it and will add a test for duplicate requests.")
        tasks[2].entries.create(user=nima, comment=True, text="The expiration test is ready for review.")
        for title, content, task in [
            ("Payment rules", "Each cart can generate only one order. Disable the Pay button until the bank responds.", tasks[4]),
            ("Store design guide", "Keep form messages short and explain what the shopper should do next.", tasks[5])
        ]:
            doc = project.documents.create(title=title)
            doc.tasks.add(task)
            doc.history.create(author=sara, title=title, version=1, body={"type":"doc", "content":[
                {"type":"heading", "attrs":{"level":2}, "content":[{"type":"text","text":"Acceptance criteria"}]},
                {"type":"paragraph", "content":[{"type":"text", "text":content}]}]})
        self.stdout.write("Created local demo")
