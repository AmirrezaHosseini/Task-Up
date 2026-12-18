from urllib.parse import urlsplit
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .access import text_field
from .services import project_for, require, Conflict, bump


def check_node(node, level=0):
    require(isinstance(node, dict) and level <= 25)
    require(node.get("type") in {
        "doc", "paragraph", "text", "heading", "bulletList", "orderedList", "listItem",
        "blockquote", "codeBlock", "hardBreak", "horizontalRule", "taskList", "taskItem"
    })
    if node["type"] == "text":
        require(isinstance(node.get("text"), str))
    if node["type"] == "heading":
        require(node.get("attrs", {}).get("level") in (1, 2, 3))
    for mark in node.get("marks", []):
        require(mark.get("type") in {"bold", "italic", "code", "strike", "underline", "link"})
        if mark["type"] == "link":
            url = mark.get("attrs", {}).get("href", "")
            require(isinstance(url, str) and urlsplit(url).scheme in {"https", "http"})
            mark["attrs"] = {"href": url}
    for child in node.get("content", []):
        check_node(child, level + 1)


@api_view(["GET", "POST", "PATCH"])
@transaction.atomic
def documents(request, pid, pk=None):
    p = project_for(request.user, pid, write=request.method != "GET")
    doc = get_object_or_404(p.documents, pk=pk) if pk else None
    if request.method == "GET":
        require(doc is not None)
        revision = get_object_or_404(doc.history, version=request.query_params.get("version", doc.version))
        return Response({"id": doc.id, "title": revision.title, "body": revision.body, "version": revision.version,
                         "history": list(doc.history.order_by("-version").values("version", "created", "author__first_name"))})
    data = request.data
    if doc:
        require(request.method == "PATCH")
        if data.get("version") != doc.version:
            raise Conflict()
        if "archived" in data:
            require(p.role in ("owner", "admin") and isinstance(data["archived"], bool))
            require(not p.documents.filter(parent=doc, archived=False).exists() and not (doc.parent and doc.parent.archived))
            doc.archived = data["archived"]
            doc.save()
            bump(p)
            return Response({"id": doc.id})
        require(not doc.archived)
        doc.version += 1
    else:
        require(request.method == "POST")
        parent = get_object_or_404(p.documents, archived=False, id=data["parent"]) if data.get("parent") else None
        doc = p.documents.model(project=p, parent=parent)
    doc.title = text_field(data, "title", 120)
    body = data.get("body", {"type": "doc", "content": [{"type": "paragraph"}]})
    require(isinstance(body, dict) and body.get("type") == "doc")
    check_node(body)
    doc.save()
    doc.history.create(author=request.user, version=doc.version, body=body, title=doc.title)
    bump(p)
    return Response({"id": doc.id, "version": doc.version})


@api_view(["PUT", "DELETE"])
@transaction.atomic
def link(request, pid, pk, doc_id):
    p = project_for(request.user, pid, write=True)
    task = get_object_or_404(p.tasks, archived=False, pk=pk)
    doc = get_object_or_404(p.documents, archived=False, pk=doc_id)
    if request.method == "PUT":
        doc.tasks.add(task)
    else:
        doc.tasks.remove(task)
    bump(p)
    return Response({"ok": True})
