from django.http import FileResponse, Http404
from django.urls import include, path, re_path
from django.conf import settings
from django.views.static import serve
from team import access, views, documents
from team.telegram_webhook import webhook

project = [
    path("", views.board),
    path("members", access.manage),
    path("tasks", views.task_edit),
    path("tasks/<int:pk>", views.task_edit),
    path("tasks/<int:pk>/entries", views.entries),
    path("tasks/<int:pk>/documents/<int:doc_id>", documents.link),
    path("sprints", views.sprint),
    path("documents", documents.documents),
    path("documents/<int:pk>", documents.documents),
]
api = [
    path("session", access.session),
    path("telegram", access.telegram),
    path("telegram/webhook", webhook),
    path("login", access.sign_in),
    path("logout", access.sign_out),
    path("notices", access.read_notices),
    path("projects", access.create_project),
    path("projects/<int:pid>/", include(project)),
]
public = settings.ROOT / "apps/web/.output/public"


def home(request):
    if not (public / "index.html").exists():
        raise Http404
    return FileResponse((public / "index.html").open("rb"), content_type="text/html; charset=utf-8")


urlpatterns = [
    path("api/v1/", include(api)),
    path("", home),
    path("tasks", home),
    path("tasks/", home),
    re_path(r"^(?P<path>_nuxt/.+|favicon.svg)$", serve, {"document_root": public}),
]
