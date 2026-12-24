from datetime import timedelta
import hashlib
import re
import secrets

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as InvalidEmail
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from django.conf import settings
from .models import Workspace, Project, Invite, Member, Task, TelegramLink
from .services import new_project, project_for, require, bump


def text_field(data, key, size=80):
    text = data.get(key)
    require(isinstance(text, str) and 0 < len(text.strip()) <= size)
    return text.strip()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    u = request.user
    if not u.is_authenticated:
        return Response({"user": None})
    projects = Project.objects.filter(members__user=u).select_related("workspace").order_by("pk")
    return Response({
        "telegram": settings.TELEGRAM_USERNAME,
        "user": {"id": u.id, "name": u.first_name, "email": u.email},
        "projects": [{"id": p.id, "name": p.name, "code": p.code, "workspace": p.workspace.name,
                      "workspace_id": p.workspace_id, "owner": p.workspace.owner_id == u.id} for p in projects],
        "notices": list(u.notices.filter(entry__task__project__members__user=u, read=False)
                        .order_by("-id").values("id", "entry__task_id", "entry__task__title", "entry__task__project_id",
                                               "entry__user__first_name", "entry__text", "entry__comment")[:50])
    })


@api_view(["GET", "POST", "DELETE"])
@transaction.atomic
def telegram(request):
    require(bool(settings.TELEGRAM_USERNAME))
    user = User.objects.select_for_update().get(pk=request.user.pk)
    links = TelegramLink.objects.select_for_update().filter(user=user)
    link = links.first()
    if link and (request.method == "DELETE" or link.session_hash != user.get_session_auth_hash()):
        link.delete()
        link = None
    result = {"chat": link.chat_id if link else None}
    if request.method == "POST" and not result["chat"]:
        code = secrets.token_urlsafe(18)
        TelegramLink.objects.update_or_create(user=user, defaults={
            "code_hash": digest(code), "expires": timezone.now() + timedelta(minutes=5),
            "session_hash": user.get_session_auth_hash(),
        })
        result["code"] = code
    return Response(result, headers={"Cache-Control": "no-store"})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
@csrf_protect
@transaction.atomic
def sign_in(request):
    data = request.data
    token = data.get("token")
    u = request.user
    if not u.is_authenticated:
        email = text_field(data, "email", 150).lower()
        password = data.get("password", "")
        require(isinstance(password, str) and 0 < len(password) <= 256)
        if token and data.get("name"):
            try:
                validate_email(email)
            except InvalidEmail:
                require(False, "ایمیل معتبر نیست.")
            require(len(password) >= 10, "رمز باید دست‌کم ۱۰ کاراکتر باشد.")
            require(not User.objects.filter(username=email).exists(), "با حساب فعلی وارد شوید.")
            u = User.objects.create_user(username=email, email=email, password=password, first_name=text_field(data, "name", 50))
        else:
            u = authenticate(username=email, password=password)
            require(u is not None, "ایمیل یا رمز عبور اشتباه است.")
    if token:
        invite = get_object_or_404(Invite.objects.select_for_update(), digest=digest(token), expires__gt=timezone.now())
        p = Project.objects.select_for_update().get(pk=invite.project_id)
        Member.objects.get_or_create(project=p, user=u, defaults={"role": invite.role})
        invite.delete()
        bump(p)
    login(request, u)
    return Response({"ok": True})


@api_view(["POST"])
def sign_out(request):
    logout(request)
    return Response({"ok": True})


@api_view(["POST"])
def read_notices(request):
    request.user.notices.filter(id__in=request.data.get("ids", [])).update(read=True)
    return Response({"ok": True})


@api_view(["POST"])
@transaction.atomic
def create_project(request):
    data = request.data
    if data.get("workspace"):
        ws = get_object_or_404(Workspace.objects.select_for_update(), owner=request.user, pk=data["workspace"])
    else:
        ws = Workspace.objects.create(owner=request.user, name=text_field(data, "workspace_name"))
    code = text_field(data, "code", 8).upper()
    require(re.fullmatch("[A-Z][A-Z0-9]{1,7}", code), "کد پروژه باید ۲ تا ۸ حرف یا رقم انگلیسی باشد و با حرف شروع شود.")
    require(not ws.projects.filter(code=code).exists(), "کد پروژه تکراری است.")
    p = new_project(ws, text_field(data, "name"), code)
    return Response({"id": p.id}, status=201)


@api_view(["POST"])
@transaction.atomic
def manage(request, pid):
    p = project_for(request.user, pid, write=True, admin=True)
    data = request.data
    action = data.get("action")
    role = data.get("role", "member")
    require(role in ("admin", "member", "viewer"))
    if action == "invite":
        require(role != "admin" or p.role == "owner")
        token = secrets.token_urlsafe(32)
        Invite.objects.create(project=p, digest=digest(token), expires=timezone.now()+timedelta(days=2), role=role)
        return Response({"token": token})
    if action in ("remove", "role"):
        member = get_object_or_404(p.members.exclude(role="owner"), user_id=data.get("id"))
        require(p.role == "owner" or (member.role != "admin" and role != "admin"))
        if action == "remove" or role == "viewer":
            tasks = p.tasks.filter(assignees=member.user)
            ids = list(tasks.values_list("pk", flat=True))
            Task.assignees.through.objects.filter(task_id__in=ids, user_id=member.user_id).delete()
            p.tasks.filter(id__in=ids).update(version=F("version")+1)
            member.user.notices.filter(entry__task__project=p).delete()
        if action == "remove":
            member.delete()
        else:
            member.role = role
            member.save()
    elif action == "stages":
        stages = data.get("stages", [])
        require(len(stages) == p.stages.count() and set(t["id"] for t in stages) == set(p.stages.values_list("id", flat=True)))
        for pos, t in enumerate(stages):
            p.stages.filter(pk=t["id"]).update(position=pos, title=text_field(t, "title", 50))
    else:
        require(False)
    bump(p)
    return Response({"ok": True})
