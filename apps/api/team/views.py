from collections import defaultdict
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Task, Notice, Sprint
from .services import change_task, project_for, require, sprint_action, bump
from .access import text_field


def pack(task):
    return {
        "id": task.id, "title": task.title, "number": task.number, "project": task.project_id,
        "description": task.description, "stage": task.stage_id, "version": task.version,
        "assignees": [u.id for u in task.assignees.all()], "label": task.label,
        "due": task.due, "priority": task.priority, "kind": task.kind, "points": task.points,
        "sprint": task.sprint_id, "blocker": task.blocker, "parent": task.parent_id,
        "archived": task.archived, "author": task.author_id, "backlog_rank": task.backlog_rank,
        "comments": sum(1 for entry in task.entries.all() if entry.comment),
        "documents": [d.id for d in task.documents.all() if not d.archived],
    }


def board_tasks(project):
    # Fetch only board fields. Avoid materializing User objects, document bodies
    # or the full activity stream for every card on each board refresh.
    assigned = defaultdict(list)
    docs = defaultdict(list)
    for tid, uid in Task.assignees.through.objects.filter(task__project=project).values_list("task_id", "user_id"):
        assigned[tid].append(uid)
    for tid, did in project.documents.filter(archived=False, tasks__isnull=False).values_list("tasks", "id"):
        docs[tid].append(did)
    comments = dict(project.tasks.filter(entries__comment=True).order_by().values_list("id").annotate(n=Count("entries")))
    fields = ("id", "title", "number", "project", "description", "stage", "version", "label",
              "due", "priority", "kind", "points", "sprint", "blocker", "parent", "archived",
              "author", "backlog_rank")
    rows = list(project.tasks.values(*fields))
    for row in rows:
        pk = row["id"]
        row.update(assignees=assigned[pk], documents=docs[pk], comments=comments.get(pk, 0))
    return rows


@api_view(["GET"])
def board(request, pid):
    p = project_for(request.user, pid)
    if request.query_params.get("revision") == str(p.revision):
        return Response({"unchanged": True})
    return Response({
        "revision": p.revision, "role": p.role,
        "stages": list(p.stages.values("id", "title", "done")),
        "members": [{"id": m.user_id, "name": m.user.first_name, "role": m.role}
                    for m in p.members.select_related("user").order_by("id")],
        "tasks": board_tasks(p),
        "sprints": list(p.sprints.order_by("-pk").values()),
        "documents": list(p.documents.order_by("pk").values("id", "title", "version", "parent_id", "archived")),
    })


@api_view(["POST", "PATCH"])
def task_edit(request, pid, pk=None):
    require((request.method == "POST") == (pk is None))
    with transaction.atomic():
        p = project_for(request.user, pid, write=True)
        t = change_task(p, request.user, request.data, pk)
        if pk and set(request.data) <= {"version", "stage", "before", "backlog_before"}:
            return Response({"id": t.pk, "version": t.version, "stage": t.stage_id, "rank": t.rank})
    return Response(pack(t), status=200 if pk else 201)


@api_view(["GET", "POST", "PATCH"])
@transaction.atomic
def entries(request, pid, pk):
    p = project_for(request.user, pid, write=request.method != "GET")
    task = get_object_or_404(p.tasks, pk=pk)
    if request.method != "GET":
        require(not task.archived)
        text = text_field(request.data, "text", 5000)
        if request.method == "POST":
            entry = task.entries.create(comment=True, user=request.user, text=text)
        else:
            entry = get_object_or_404(task.entries, id=request.data.get("id"), user=request.user, comment=True)
            entry.text = text
            entry.edited = True
            entry.save()
        record_comment(p, request.user, entry)
    return Response(list(task.entries.values("id", "user_id", "user__first_name", "comment", "text", "created", "edited")))


def record_comment(project, user, entry):
    for member in project.members.select_related("user").exclude(user=user):
        if "@" + member.user.first_name in entry.text:
            Notice.objects.get_or_create(user=member.user, entry=entry)
    bump(project)


@api_view(["POST"])
@transaction.atomic
def sprint(request, pid):
    p = project_for(request.user, pid, write=True, admin=True)
    obj = sprint_action(p, request.data)
    return Response({"id": obj.id, "state": obj.state, "report": obj.report})
