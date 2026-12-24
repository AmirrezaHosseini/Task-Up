"""Direct webhook replies for servers without outbound Telegram access."""
import json
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import TelegramCursor
from .telegram import process


@csrf_exempt
@require_POST
def webhook(request):
    secret = settings.TELEGRAM_WEBHOOK_SECRET
    supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not secret or not settings.TELEGRAM_BOT_ID:
        return HttpResponse(status=404)
    if not secrets.compare_digest(supplied.encode(), secret.encode()):
        return HttpResponse(status=403)
    try:
        update = json.loads(request.body)
        uid = update["update_id"]
        if type(uid) is not int or not 0 <= uid < 2**63 - 1:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return HttpResponse(status=400)

    # Register with max_connections=1 so a later update cannot overtake a retry.
    with transaction.atomic():
        cursor, _ = TelegramCursor.objects.select_for_update().get_or_create(
            bot_id=settings.TELEGRAM_BOT_ID)
        if uid < cursor.offset and timezone.now() - cursor.updated < timedelta(days=6):
            return HttpResponse(status=200)
        reply = process(update, request.build_absolute_uri("/"))
        cursor.offset = uid + 1
        cursor.save()
    if not reply:
        return HttpResponse(status=200)
    chat, result, callback, message, _ = reply
    if callback:
        return JsonResponse({"method": "editMessageText", "chat_id": chat,
                             "message_id": message, **result})
    return JsonResponse({"method": "sendMessage", "chat_id": chat, **result})
