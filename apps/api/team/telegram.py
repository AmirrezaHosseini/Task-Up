"""Private-chat UI. No external I/O inside database transactions."""
from django.conf import settings
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Count, Q
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import APIException
from .access import digest
from .models import TelegramLink, Task, Entry, Project
from .services import project_for, change_task, require, Conflict
from .views import record_comment


def button(text, data):
    return {"text": text[:60], "callback_data": data}


def app_button(url, label="Open Task Up"):
    return {"text": label, "web_app": {"url": url}}


def screen(text, rows=()):
    return {"text": text[:3500], "reply_markup": {"inline_keyboard": list(rows)},
            "link_preview_options": {"is_disabled": True}}


def page(query, number, prefix, render):
    require(0 <= number < 100000)
    items = list(query[number * 8:number * 8 + 9])
    rows = [[render(item)] for item in items[:8]]
    nav = []
    if number:
        nav.append(button("‹ Previous", f"{prefix}:{number-1}"))
    if len(items) > 8:
        nav.append(button("Next ›", f"{prefix}:{number+1}"))
    if nav:
        rows.append(nav)
    return rows


def valid(link):
    return link and link.user.is_active and link.session_hash == link.user.get_session_auth_hash()


def task_button(t):
    return button(f"{t.project.code}-{t.number} · {t.stage.title} · {t.title}", f"task:{t.pk}")


def card(user, tid, url):
    task = Task.objects.select_related("stage", "project", "sprint").get(
        pk=tid, project__members__user=user, archived=False)
    p = project_for(user, task.project_id)
    names = ", ".join(task.assignees.values_list("first_name", flat=True))
    text = (f"{p.code}-{task.number} · {task.title}\n{task.stage.title} · {task.priority}"
            f" · {task.due or 'No deadline'}\n👤 {names or 'Unassigned'}"
            f"\n{task.sprint.name if task.sprint else 'Backlog'}\n{task.description[:800]}")
    if task.blocker:
        text += f"\n⛔ {task.blocker}"
    for e in reversed(list(task.entries.filter(comment=True).select_related("user").order_by("-id")[:3])):
        text += f"\n💬 {e.user.first_name}: {e.text[:240]}"
    rows = []
    if p.role != "viewer":
        text += f"\n\n/note {tid} Your comment"
        for stage in p.stages.exclude(pk=task.stage_id):
            rows.append([button(("✅ " if stage.done else "→ ") + stage.title,
                                f"move:{tid}:{task.version}:{stage.pk}")])
        rows.append([button("👤 Assign", f"people:{tid}:0"), button("Priority", f"priority:{tid}")])
    rows += [[button("↻ Refresh", f"task:{tid}"), button("Board", f"board:{p.pk}")],
             [app_button(f"{url}?p={p.pk}&task={tid}", "Open task ↗")]]
    return screen(text, rows)


@transaction.atomic
def handle(chat, text, callback, url):
    cmd, _, arg = text.strip().partition(" ")
    cmd = cmd.lower().split("@")[0]
    links = TelegramLink.objects.select_for_update(of=("self",)).select_related("user")
    link = links.filter(chat_id=chat).first()
    if link and not valid(link):
        link.delete()
        link = None
    if cmd == "/unlink":
        if link:
            link.delete()
        return screen("Disconnected. Sign out separately in the Mini App.")
    if link and cmd == "/link":
        return screen("Already connected. Use /unlink before switching accounts.")
    if not link and cmd == "/link":
        link = links.filter(code_hash=digest(arg.strip()), chat_id=None, expires__gt=timezone.now()).first()
        if not valid(link):
            return screen("Invalid or expired code. Start again with /start.")
        link.chat_id, link.code_hash, link.expires = chat, None, None
        link.save()
    if not link:
        return screen("Task Up · Sign in inside the Mini App, then send the one-time /link command here. "
                      "Never send your password in chat.\nورود از داخل برنامه است. رمز را در چت نفرستید.",
                      [[app_button(url + "?telegram=1", "Connect · اتصال")]])
    user = link.user
    if cmd == "/alerts":
        if settings.TELEGRAM_WEBHOOK_SECRET:
            return screen("Automatic alerts require polling mode. Use /mine or refresh a card.")
        link.alerts = not link.alerts
        link.last_entry = Entry.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
        link.save()
        return screen("Assigned task alerts " + ("on" if link.alerts else "off"))
    if cmd in ("/new", "/note"):
        key, _, body = arg.strip().partition(" ")
        require(key.isdecimal() and 0 < len(key) <= 18 and body.strip())
        if cmd == "/new":
            p = project_for(user, int(key), write=True)
            task = change_task(p, user, {"stage": p.stages.first().pk, "title": body, "assignees": [user.pk]})
        else:
            task = Task.objects.get(pk=int(key), project__members__user=user, archived=False)
            p = project_for(user, task.project_id, write=True)
            task.refresh_from_db()
            require(not task.archived)
            entry = task.entries.create(user=user, comment=True, text=body.strip())
            record_comment(p, user, entry)
        return card(user, task.pk, url)

    action, *parts = (callback or {"/mine":"mine:0", "/board":"projects:0", "/today":"today:0",
                                  "/find":"find:0"}.get(cmd, "home")).split(":")
    require(all(x.isdecimal() and len(x) <= 18 for x in parts))
    ids = list(map(int, parts))
    tasks = Task.objects.filter(project__members__user=user, archived=False).select_related("project", "stage")
    if action == "projects":
        rows = page(Project.objects.filter(members__user=user).order_by("pk"), ids[0], action,
                    lambda p: button(f"{p.code} · {p.name}", f"board:{p.pk}"))
        return screen("Projects" if rows else "Create a project in Task Up.", rows + [[app_button(url)]])
    if action in ("mine", "today", "stage", "find"):
        prefix = action
        if action == "stage":
            p = project_for(user, ids[0])
            stage = p.stages.get(pk=ids[1])
            tasks = tasks.filter(project=p, stage=stage)
            prefix = f"stage:{p.pk}:{stage.pk}"
            title = p.name + " · " + stage.title
        elif action == "find":
            require(arg.strip())
            title = "Search · first 8 matches"
            tasks = tasks.filter(title__icontains=arg.strip())
        else:
            title = "My open tasks" if action == "mine" else "Due today or overdue"
            tasks = tasks.filter(assignees=user, stage__done=False).order_by("due", "pk")
            if action == "today":
                tasks = tasks.filter(due__lte=timezone.localdate())
        rows = page(tasks, ids[-1], prefix, task_button)
        if action == "find":
            rows = rows[:8]
        if not rows:
            title += "\nNo tasks"
        if action == "stage":
            rows.append([button("‹ Board", f"board:{p.pk}")])
        rows.append([button("Projects", "projects:0"), button("My tasks", "mine:0")])
        return screen(title, rows)
    if action == "board":
        p = project_for(user, ids[0])
        stages = p.stages.annotate(total=Count("task", filter=Q(task__archived=False))).order_by("position")
        rows = [[button(f"{s.title} · {s.total}", f"stage:{p.pk}:{s.pk}:0")] for s in stages]
        rows += [[button("↻ Refresh", callback), button("Projects", "projects:0")],
                 [app_button(url + f"?p={p.pk}", "Open board ↗")]]
        return screen(p.name + (f"\n/new {p.pk} Task title" if p.role != "viewer" else ""), rows)
    if action == "task":
        return card(user, ids[0], url)
    if action in ("people", "priority", "move", "assign", "rank"):
        t = tasks.get(pk=ids[0])
        p = project_for(user, t.project_id, write=True)
        t.refresh_from_db()
        require(not t.archived)
        if action == "people":
            current = set(t.assignees.values_list("pk", flat=True))
            rows = page(p.members.exclude(role="viewer").select_related("user").order_by("id"),
                        ids[1], f"people:{t.pk}", lambda m: button(
                            ("✓ " if m.user_id in current else "+ ") + m.user.first_name,
                            f"assign:{t.pk}:{t.version}:{m.user_id}"))
            return screen("Add or remove an assignee", rows + [[button("‹ Task", f"task:{t.pk}")]])
        levels = ["low", "normal", "high", "urgent"]
        if action == "priority":
            return screen(t.title, [[button(level, f"rank:{t.pk}:{t.version}:{i}")]
                                    for i, level in enumerate(levels)])
        _, version, value = ids
        payload = {"version": version}
        if action == "assign":
            payload["assignees"] = list(set(t.assignees.values_list("pk", flat=True)) ^ {value})
        elif action == "rank":
            payload["priority"] = levels[value]
        else:
            payload["stage"] = value
        change_task(p, user, payload, t.pk)
        return card(user, t.pk, url)
    return screen(f"Task Up · {user.first_name}\n/board Projects · /mine My tasks · /today Deadlines"
                  "\n/find words · /new projectID title · /note taskID comment"
                  "\n/alerts Toggle updates · /unlink Disconnect",
                  [[button("My tasks", "mine:0"), button("Projects", "projects:0")],
                   [button("Today & overdue", "today:0")], [app_button(url)]])


def respond(chat, text, callback, url):
    try:
        return handle(chat, text, callback, url)
    except Conflict:
        return screen("This task changed. Review it before trying again.",
                      [[button("↻ Refresh", "task:" + callback.split(":")[1])]])
    except (APIException, Http404, ObjectDoesNotExist, IndexError, ValueError) as exc:
        if isinstance(exc, APIException) and isinstance(exc.detail, list):
            return screen(str(exc.detail[0]) + "\n/help")
        return screen("Unavailable or invalid action. Try /help.")


def process(update, url):
    query = update.get("callback_query", {})
    msg = query.get("message") or update.get("message", {})
    chat = msg.get("chat", {})
    sender = (query or msg).get("from", {})
    if chat.get("type") != "private" or chat.get("id") != sender.get("id") or sender.get("is_bot"):
        return
    text = "" if query else msg.get("text", "").replace("\x00", "").strip()
    result = respond(chat["id"], text, query.get("data", ""), url)
    return chat["id"], result, query.get("id"), msg["message_id"], text.lower().startswith("/link ")
