from django.contrib.auth.models import User
from django.db import models as m
from django.db.models import Q


class TelegramLink(m.Model):
    user = m.OneToOneField(User, m.CASCADE)
    chat_id = m.BigIntegerField(unique=True, null=True)
    code_hash = m.CharField(max_length=64, unique=True, null=True)
    expires = m.DateTimeField(null=True)
    session_hash = m.CharField(max_length=128, blank=True)
    alerts = m.BooleanField(default=False)
    last_entry = m.BigIntegerField(default=0)


class TelegramCursor(m.Model):
    bot_id = m.BigIntegerField(primary_key=True)
    offset = m.BigIntegerField(default=0)
    updated = m.DateTimeField(auto_now=True)


class Workspace(m.Model):
    name = m.CharField(max_length=80)
    owner = m.ForeignKey(User, m.PROTECT)


class Project(m.Model):
    workspace = m.ForeignKey(Workspace, m.CASCADE, related_name="projects")
    name = m.CharField(max_length=80)
    code = m.CharField(max_length=8)
    serial = m.PositiveIntegerField(default=0)
    revision = m.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("workspace", "code")


class Member(m.Model):
    project = m.ForeignKey(Project, m.CASCADE, related_name="members")
    user = m.ForeignKey(User, m.CASCADE)
    role = m.CharField(max_length=12, default="member")

    class Meta:
        unique_together = ("project", "user")


class Invite(m.Model):
    project = m.ForeignKey(Project, m.CASCADE)
    digest = m.CharField(max_length=64, unique=True)
    role = m.CharField(max_length=12)
    expires = m.DateTimeField()


class Stage(m.Model):
    project = m.ForeignKey(Project, m.CASCADE, related_name="stages")
    title = m.CharField(max_length=50)
    done = m.BooleanField(default=False)
    position = m.PositiveIntegerField()

    class Meta:
        ordering = ["position", "id"]


class Sprint(m.Model):
    project = m.ForeignKey(Project, m.CASCADE, related_name="sprints")
    name = m.CharField(max_length=90)
    goal = m.CharField(max_length=500, blank=True)
    start = m.DateField()
    end = m.DateField()
    state = m.CharField(max_length=12, default="planned")
    report = m.JSONField(default=list)

    class Meta:
        constraints = [m.UniqueConstraint(fields=["project"], condition=Q(state="active"), name="one_active")]


class Task(m.Model):
    project = m.ForeignKey(Project, m.CASCADE, related_name="tasks")
    number = m.PositiveIntegerField()
    title = m.CharField(max_length=160)
    description = m.TextField(blank=True)
    stage = m.ForeignKey(Stage, m.PROTECT)
    rank = m.BigIntegerField(default=0)
    backlog_rank = m.BigIntegerField(default=0)
    assignees = m.ManyToManyField(User, blank=True)
    author = m.ForeignKey(User, m.PROTECT, related_name="created_tasks")
    sprint = m.ForeignKey(Sprint, m.SET_NULL, null=True)
    parent = m.ForeignKey("self", m.PROTECT, null=True, related_name="children")
    kind = m.CharField(max_length=12, default="task")
    priority = m.CharField(max_length=12, default="normal")
    due = m.DateField(null=True)
    points = m.PositiveSmallIntegerField(null=True)
    label = m.CharField(max_length=50, blank=True)
    blocker = m.CharField(max_length=250, blank=True)
    version = m.PositiveIntegerField(default=1)
    archived = m.BooleanField(default=False)
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("project", "number")
        ordering = ["rank", "id"]
        indexes = [m.Index(fields=["project", "stage", "rank"]), m.Index(fields=["project", "backlog_rank"])]


class Entry(m.Model):
    task = m.ForeignKey(Task, m.CASCADE, related_name="entries")
    user = m.ForeignKey(User, m.PROTECT)
    comment = m.BooleanField(default=False)
    text = m.TextField()
    created = m.DateTimeField(auto_now_add=True)
    edited = m.BooleanField(default=False)

    class Meta:
        ordering = ["created", "id"]


class Notice(m.Model):
    user = m.ForeignKey(User, m.CASCADE, related_name="notices")
    entry = m.ForeignKey(Entry, m.CASCADE)
    read = m.BooleanField(default=False)

    class Meta:
        unique_together = ("user", "entry")


class Document(m.Model):
    project = m.ForeignKey(Project, m.CASCADE, related_name="documents")
    parent = m.ForeignKey("self", m.PROTECT, null=True)
    title = m.CharField(max_length=120)
    tasks = m.ManyToManyField(Task, related_name="documents")
    version = m.PositiveIntegerField(default=1)
    archived = m.BooleanField(default=False)


class Revision(m.Model):
    document = m.ForeignKey(Document, m.CASCADE, related_name="history")
    version = m.PositiveIntegerField()
    author = m.ForeignKey(User, m.PROTECT)
    title = m.CharField(max_length=120)
    body = m.JSONField()
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("document", "version")
