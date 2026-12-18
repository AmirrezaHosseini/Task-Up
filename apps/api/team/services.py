from django.db.models import F, Max, Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework import serializers as s
from .models import Project, Member, Stage, Task, Notice, Sprint


class Conflict(APIException):
    status_code = 409
    default_detail = "این مورد تغییر کرده است. آخرین نسخه را بررسی کنید."


def require(ok, message="اطلاعات واردشده معتبر نیست."):
    if not ok:
        raise ValidationError(message)


def project_for(user, pk, *, write=False, admin=False):
    projects = Project.objects
    if write:
        projects = projects.select_for_update(of=("self",))
    member_projects = projects.filter(members__user=user).annotate(role=F("members__role"))
    project = get_object_or_404(member_projects, pk=pk)
    role = project.role
    if (write and role == "viewer") or (admin and role not in ("owner", "admin")):
        raise PermissionDenied()
    project.role = role
    return project


def bump(p):
    Project.objects.filter(pk=p.pk).update(revision=F("revision") + 1)


def new_project(workspace, name, code):
    p = Project.objects.create(workspace=workspace, name=name, code=code)
    Member.objects.create(project=p, user=workspace.owner, role="owner")
    for pos, title in enumerate(["برای انجام", "در حال انجام", "در بررسی", "انجام‌شده"]):
        Stage.objects.create(project=p, title=title, position=pos, done=pos == 3)
    return p


class TaskInput(s.Serializer):
    title = s.CharField(max_length=160)
    description = s.CharField(max_length=15000, allow_blank=True, required=False)
    stage = s.IntegerField(min_value=1)
    assignees = s.ListField(child=s.IntegerField(min_value=1), required=False)
    kind = s.ChoiceField(["task", "bug", "story"], required=False)
    priority = s.ChoiceField(["normal", "low", "high", "urgent"], required=False)
    due = s.DateField(allow_null=True, required=False)
    label = s.CharField(max_length=50, allow_blank=True, required=False)
    blocker = s.CharField(max_length=250, allow_blank=True, required=False)
    points = s.IntegerField(min_value=0, max_value=999, allow_null=True, required=False)
    sprint = s.IntegerField(allow_null=True, required=False)
    parent = s.IntegerField(allow_null=True, required=False)
    before = s.IntegerField(allow_null=True, required=False)
    backlog_before = s.IntegerField(allow_null=True, required=False)
    version = s.IntegerField(required=False)
    archived = s.BooleanField(required=False)


def rank_at(query, before, key):
    if before is None:
        return (query.aggregate(top=Max(key))["top"] or 0) + 1024
    next_task = get_object_or_404(query, pk=before)
    high = getattr(next_task, key)
    low = query.filter(**{key + "__lt": high}).aggregate(value=Max(key))["value"] or 0
    if high - low <= 1:
        ordered = list(query.order_by(key, "pk"))
        for index, row in enumerate(ordered, 1):
            setattr(row, key, index * 1024)
        Task.objects.bulk_update(ordered, [key])
        return (ordered.index(next_task) + 1) * 1024 - 512
    return (high + low) // 2


def change_task(project, user, payload, pk=None):
    form = TaskInput(data=payload, partial=pk is not None)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    log = []
    if pk:
        task = get_object_or_404(project.tasks.select_related("stage"), pk=pk)
        if data.pop("version", None) != task.version:
            raise Conflict()
        task.version += 1
        previous = set(task.assignees.values_list("pk", flat=True)) if "assignees" in data else set()
        require("parent" not in data or data["parent"] == task.parent_id)
        data.pop("parent", None)
        if task.archived:
            require(data.get("archived") is False, "تسک بایگانی شده است.")
        if data.get("archived", task.archived) != task.archived:
            if project.role not in ("owner", "admin") and not (task.author_id == user.id and not task.archived):
                raise PermissionDenied()
            require(not task.children.exists(), "ابتدا زیرتسک‌ها را بررسی کنید.")
            log.append("بایگانی شد" if data["archived"] else "بازیابی شد")
    else:
        project.serial += 1
        project.save(update_fields=["serial"])
        task = Task(project=project, author=user, number=project.serial)
        previous = set()
        if data.get("parent"):
            task.parent = get_object_or_404(project.tasks, pk=data["parent"], archived=False, parent=None)
        data.pop("parent", None)
        data.pop("version", None)
        data.pop("archived", None)
        log.append("تسک ساخته شد")
    assigned = set(data.pop("assignees", previous))
    people = dict(project.members.exclude(role="viewer").filter(user_id__in=assigned).values_list("user_id", "user__first_name"))
    require(assigned == set(people), "مسئول باید عضو فعال همین پروژه باشد.")
    if assigned != previous:
        log.append("مسئولان ← " + ("، ".join(people.values()) or "بدون مسئول"))
    stage_id = data.pop("stage", task.stage_id)
    stage = task.stage if pk and stage_id == task.stage_id else get_object_or_404(project.stages, pk=stage_id)
    if task.stage_id != stage.id or "before" in data:
        if task.stage_id and task.stage_id != stage.id:
            log.append(f"{task.stage.title} ← {stage.title}")
        task.rank = rank_at(project.tasks.filter(stage=stage).exclude(pk=pk), data.pop("before", None), "rank")
        task.stage = stage
    old_sprint = task.sprint_id
    target = data.pop("sprint", old_sprint)
    if task.parent_id:
        require(not task.parent.archived and (stage.done or not task.parent.stage.done), "ابتدا تسک والد را باز کنید.")
        task.sprint_id = task.parent.sprint_id
        data["points"] = None
    elif target != old_sprint:
        task.sprint = get_object_or_404(project.sprints.exclude(state="closed"), pk=target) if target else None
        log.append("انتقال به " + (task.sprint.name if task.sprint else "بک‌لاگ"))
        if pk:
            task.children.update(sprint=task.sprint, version=F("version") + 1)
    if not pk or "backlog_before" in data:
        task.backlog_rank = rank_at(project.tasks.exclude(pk=pk), data.pop("backlog_before", None), "backlog_rank")
    for key, value in data.items():
        setattr(task, key, value)
    if stage.done:
        require(not task.blocker, "ابتدا مانع تسک را بردارید.")
        require(not pk or not task.children.filter(archived=False, stage__done=False).exists(), "زیرتسک باز وجود دارد.")
    task.save()
    if assigned != previous:
        task.assignees.set(assigned)
    entry = task.entries.create(user=user, text=" · ".join(log) or "تسک به‌روزرسانی شد")
    Notice.objects.bulk_create([Notice(entry=entry, user_id=i) for i in assigned - previous - {user.id}])
    bump(project)
    return task


class SprintInput(s.ModelSerializer):
    class Meta:
        model = Sprint
        fields = ("name", "goal", "start", "end")


def sprint_action(p, data):
    if data.get("action") == "create":
        form = SprintInput(data=data)
        form.is_valid(raise_exception=True)
        require(form.validated_data["start"] <= form.validated_data["end"])
        sprint = form.save(project=p)
    else:
        sprint = get_object_or_404(p.sprints, id=data.get("id"))
        if data.get("action") == "start":
            require(sprint.state == "planned" and not p.sprints.filter(state="active").exists(), "فقط یک اسپرینت فعال مجاز است.")
            sprint.state = "active"
        else:
            require(data.get("action") == "complete")
            if sprint.state == "closed":
                return sprint
            require(sprint.state == "active")
            if data.get("revision") != p.revision:
                raise Conflict()
            destination = data.get("destination")
            if destination:
                get_object_or_404(p.sprints, id=destination, state="planned")
            rows = p.tasks.filter(sprint=sprint, parent=None)
            sprint.report = list(rows.filter(archived=False).values("number", "title", "points", "stage__done", "stage__title"))
            open_ids = list(rows.filter(stage__done=False, archived=False).values_list("id", flat=True))
            p.tasks.filter(Q(id__in=open_ids) | Q(parent_id__in=open_ids)).update(sprint_id=destination, version=F("version")+1)
            p.tasks.filter(sprint=sprint).update(sprint=None, version=F("version")+1)
            sprint.state = "closed"
        sprint.save()
    bump(p)
    return sprint
