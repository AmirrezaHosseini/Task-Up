import os
from datetime import timedelta
from django.core.management import call_command
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from .management.commands.telegram_bot import notifications, deliver
from .telegram import process
from .models import Workspace, TelegramLink, Member, Task
from .services import new_project, change_task
from .telegram import respond


@override_settings(TELEGRAM_USERNAME="ExampleBot")
class BotTests(TestCase):
    url = "/api/v1/telegram"
    domain = "https://tasks.example.org/"

    def setUp(self):
        self.user = User.objects.create_user(username="owner", first_name="Owner")
        self.other = User.objects.create_user(username="other", first_name="Other")
        self.p = new_project(Workspace.objects.create(owner=self.user, name="Team"), "Shop", "SH")
        self.member = Member.objects.create(project=self.p, user=self.other)
        self.client.force_login(self.user)
        self.code = self.client.post(self.url).json()["code"]
        self.chat("/link " + self.code)

    def chat(self, text="", data=""):
        return respond(77, text, data, self.domain)

    def test_pairing(self):
        self.assertEqual(self.client.get(self.url).json()["chat"], 77)
        self.assertIn("expired", respond(78, "/link " + self.code, "", self.domain)["text"])
        self.assertNotIn("code", self.client.post(self.url).json())
        self.client.delete(self.url)
        self.assertFalse(TelegramLink.objects.exists())
        code = self.client.post(self.url).json()["code"]
        TelegramLink.objects.update(expires=timezone.now()-timedelta(seconds=1))
        self.assertIn("expired", self.chat("/link " + code)["text"])
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 403)

    def test_private_only(self):
        msg = {"chat":{"id":77,"type":"group"}, "from":{"id":77}, "message_id":2, "text":"/mine"}
        self.assertIsNone(process({"message":msg}, self.domain))
        msg["chat"]["type"] = "private"
        self.assertEqual(process({"message":msg}, self.domain)[0], 77)
        self.user.set_password("test-changed")
        self.user.save()
        self.assertIn("Sign in", self.chat("/mine")["text"])

    @override_settings(TELEGRAM_WEBHOOK_SECRET="test-only", TELEGRAM_BOT_ID=1234)
    def test_webhook_secret_retries_and_callback(self):
        url = self.url + "/webhook"
        headers = {"HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN": "test-only"}
        message = {"chat": {"type": "private", "id": 77}, "from": {"id": 77},
                   "message_id": 3, "text": f"/new {self.p.pk} From Telegram"}
        update = {"update_id": 5, "message": message}
        self.assertEqual(self.client.post(url, update, content_type="application/json").status_code, 403)
        self.assertFalse(Task.objects.exists())
        def send(body):
            return self.client.post(url, body, content_type="application/json", **headers)
        self.assertEqual(send(update).json()["method"], "sendMessage")
        self.assertEqual(send(update).content, b"")
        task = Task.objects.get()
        data = f"move:{task.pk}:{task.version}:{self.p.stages.last().pk}"
        query = {"message": message, "from": {"id": 77}, "data": data, "id": "test"}
        reply = send({"update_id": 6, "callback_query": query}).json()
        self.assertEqual(reply["method"], "editMessageText")
        self.assertEqual(reply["message_id"], 3)
        task.refresh_from_db()
        self.assertTrue(task.stage.done)
        self.assertIn("polling", self.chat("/alerts")["text"])

    def test_webhook_disabled(self):
        self.assertEqual(self.client.post(self.url + "/webhook").status_code, 404)

    @override_settings(TELEGRAM_WEBHOOK_SECRET="x"*64, TELEGRAM_BOT_ID=1234)
    @patch.dict(os.environ, TASKUP_DOMAIN="tasks.example.org", TELEGRAM_BOT_TOKEN="test-only")
    @patch("team.management.commands.telegram_bot.call")
    def test_register_webhook(self, call):
        endpoint = self.domain + "api/v1/telegram/webhook"
        call.side_effect = [{"username": "ExampleBot", "id": 1234}, {"url": ""},
                            True, True, True, {"url": endpoint}]
        call_command("telegram_bot", "--register-webhook")
        registration = call.call_args_list[4]
        self.assertEqual(registration.args, ("setWebhook",))
        self.assertEqual(registration.kwargs["url"], endpoint)
        self.assertEqual(registration.kwargs["max_connections"], 1)
        self.assertEqual(registration.kwargs["secret_token"], "x"*64)

    def test_round_trip(self):
        self.chat(f"/new {self.p.pk} Test card")
        t = Task.objects.get()
        self.assertIn("Test card", str(self.chat("/mine")))
        self.assertIn("Test card", str(self.chat("/find Test")))
        self.assertIn("Shop", str(self.chat(data=f"board:{self.p.pk}")))
        self.assertIn("Test card", str(self.chat(data=f"stage:{self.p.pk}:{t.stage_id}:0")))
        self.chat(f"/note {t.pk} Hi @Other")
        self.assertEqual(self.other.notices.count(), 1)
        self.chat(data=f"assign:{t.pk}:1:{self.other.pk}")
        self.assertEqual(t.assignees.count(), 2)
        self.chat(data=f"rank:{t.pk}:2:3")
        self.assertIn("changed", self.chat(data=f"move:{t.pk}:2:{t.stage_id}")["text"])
        self.chat(data=f"move:{t.pk}:3:{self.p.stages.last().pk}")
        t.refresh_from_db()
        self.assertTrue(t.stage.done)
        self.assertEqual(t.priority,"urgent")
        self.assertNotIn("Test card", str(self.chat("/mine")))
        self.assertIn("Hi @Other", str(self.chat(data=f"task:{t.pk}")))
        self.assertEqual(self.client.get(f"/api/v1/projects/{self.p.pk}/").json()["tasks"][0]["version"],4)

    def test_revocation_and_viewer(self):
        self.chat(f"/new {self.p.pk} Secret")
        t = Task.objects.get()
        m = self.p.members.get(user=self.user)
        m.role = "viewer"
        m.save()
        self.chat(data=f"move:{t.pk}:1:{self.p.stages.last().pk}")
        self.chat(f"/note {t.pk} denied")
        t.refresh_from_db()
        self.assertFalse(t.stage.done)
        self.assertFalse(t.entries.filter(comment=True).exists())
        m.delete()
        self.assertNotIn("Secret",str(self.chat(data=f"task:{t.pk}")))

    @patch("team.management.commands.telegram_bot.call")
    def test_alerts_and_buttons(self, call):
        self.chat("/alerts")
        t = change_task(self.p,self.other,{"title":"Website","assignees":[self.user.pk],
                                            "stage":self.p.stages.first().pk})
        notifications()
        notifications()
        self.assertEqual(call.call_count,1)
        self.assertIn("Website",str(call.call_args))
        query = {"message":{"chat":{"type":"private","id":77},"message_id":4},
                 "from":{"id":77},"data":f"task:{t.pk}","id":"abc"}
        deliver(*process({"callback_query":query},self.domain))
        self.assertEqual(call.call_args.args[0],"editMessageText")
