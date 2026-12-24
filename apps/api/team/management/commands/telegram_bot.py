import json
import os
import time
from datetime import timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, transaction
from django.utils import timezone
from team.models import TelegramCursor, TelegramLink, Entry
from team.telegram import process, screen, task_button, valid


class TelegramError(Exception):
    pass


def call(method, **params):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{method}"
    req = Request(url, data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=25) as response:
            return json.load(response)["result"]
    except HTTPError as exc:
        # Never log the exception URL, which contains the token.
        if exc.code == 400 and b"message is not modified" in exc.read(2048):
            return True
        raise TelegramError(exc.code) from None
    except (OSError, ValueError, KeyError):
        raise TelegramError("network") from None


def deliver(chat, result, callback, message, remove_code):
    if callback or remove_code:
        try:
            if remove_code:
                call("deleteMessage", chat_id=chat, message_id=message)
            else:
                call("answerCallbackQuery", callback_query_id=callback)
        except TelegramError:
            pass
    if callback:
        try:
            call("editMessageText", chat_id=chat, message_id=message, **result)
            return
        except TelegramError as exc:
            if exc.args[0] != 400:
                raise
    call("sendMessage", chat_id=chat, **result)


def notifications():
    latest = Entry.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
    links = TelegramLink.objects.filter(alerts=True, last_entry__lt=latest).select_related("user")
    for link in links:
        if not valid(link):
            continue
        events = Entry.objects.filter(
            pk__gt=link.last_entry, pk__lte=latest, task__archived=False,
            task__project__members__user=link.user, task__assignees=link.user
        ).exclude(user=link.user).select_related("task__stage", "task__project").order_by("-pk")
        tasks = {e.task_id: e.task for e in events[:30]}
        current = TelegramLink.objects.filter(pk=link.pk, chat_id=link.chat_id, alerts=True)
        if tasks and current.exists():
            rows = [[task_button(t)] for t in list(tasks.values())[:6]]
            try:
                call("sendMessage", chat_id=link.chat_id, **screen("Task updates · /mine", rows))
            except TelegramError as exc:
                if exc.args[0] == 403:
                    current.update(alerts=False)
                continue
        current.update(last_entry=latest)


class Command(BaseCommand):
    help = "Run a single private Telegram long-polling worker."

    def add_arguments(self, parser):
        parser.add_argument("--register-webhook", action="store_true",
                            help="Register the configured HTTPS webhook and exit.")

    def handle(self, **options):
        register = options.get("register_webhook")
        if settings.TELEGRAM_WEBHOOK_SECRET and not register:
            raise CommandError("Disable webhook mode before starting polling.")
        if register and (len(settings.TELEGRAM_WEBHOOK_SECRET) < 32 or not settings.TELEGRAM_BOT_ID):
            raise CommandError("Set TELEGRAM_BOT_ID and a random TELEGRAM_WEBHOOK_SECRET.")
        token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        domain = os.getenv("TASKUP_DOMAIN")
        if not domain or not token or not settings.TELEGRAM_USERNAME:
            raise CommandError("Set TASKUP_DOMAIN, TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_USERNAME.")
        url = f"https://{domain}/"
        commands = {"start":"Task Up", "mine":"My tasks", "today":"Due and overdue", "board":"Projects",
                    "find":"Search titles", "new":"Create a task", "note":"Add a comment",
                    "alerts":"Toggle task alerts", "unlink":"Disconnect", "help":"Commands"}
        try:
            me = call("getMe")
            if me["username"].lower() != settings.TELEGRAM_USERNAME.lower():
                raise CommandError("Bot username mismatch")
            if register and me["id"] != settings.TELEGRAM_BOT_ID:
                raise CommandError("Bot ID mismatch")
            endpoint = url + "api/v1/telegram/webhook"
            existing = call("getWebhookInfo")["url"]
            if existing and (not register or existing != endpoint):
                raise CommandError("Another webhook is already registered.")
            if register:
                commands.pop("alerts")
            call("setMyCommands", commands=[{"command": k, "description": v} for k, v in commands.items()])
            call("setChatMenuButton", menu_button={"type":"web_app", "text":"Task Up", "web_app":{"url":url}})
            if register:
                call("setWebhook", url=endpoint, secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
                     max_connections=1, allowed_updates=["message", "callback_query"])
                if call("getWebhookInfo")["url"] != endpoint:
                    raise CommandError("Webhook registration could not be verified.")
                self.stdout.write("Webhook registered.")
                return
        except TelegramError as exc:
            raise CommandError(f"Telegram setup failed ({exc})") from None
        cursor, _ = TelegramCursor.objects.get_or_create(bot_id=me["id"])
        while True:
            try:
                close_old_connections()
                if timezone.now() - cursor.updated > timedelta(days=6):
                    cursor.offset = 0
                updates = call("getUpdates", offset=cursor.offset, timeout=6,
                               allowed_updates=["message", "callback_query"])
                for update in updates:
                    with transaction.atomic():
                        reply = process(update, url)
                        cursor.offset = update["update_id"] + 1
                        cursor.save()
                    if reply:
                        deliver(*reply)
                notifications()
            except TelegramError as exc:
                self.stderr.write(f"Telegram request failed ({exc})")
                time.sleep(5)
