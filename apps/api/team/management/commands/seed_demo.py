from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.timezone import localdate
from config.settings import secret
from team.models import Workspace, Member
from team.services import new_project, change_task


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **kwargs):
        if User.objects.filter(username="sara@example.test").exists():
            self.stdout.write("Demo already exists")
            return
        users = []
        for login, name in [("sara", "سارا"), ("reza", "رضا"), ("nima", "نیما"), ("leila", "لیلا")]:
            email = login + "@example.test"
            users.append(User.objects.create_user(username=email, email=email, password=secret("DEMO_PASSWORD"), first_name=name))
        sara, reza, nima, leila = users
        ws = Workspace.objects.create(name="تیم محصول", owner=sara)
        project = new_project(ws, "تجربهٔ خرید", "SHOP")
        project.role = "owner"
        for user in users[1:]:
            Member.objects.create(project=project, user=user, role="member")
        today = localdate()
        sprint = project.sprints.create(name="اسپرینت ۱۲", goal="ساده‌تر شدن مسیر خرید و پرداخت",
            start=today-timedelta(days=5), end=today+timedelta(days=8), state="active")
        project.sprints.create(name="اسپرینت ۱۳", start=today+timedelta(days=9), end=today+timedelta(days=22))
        stages = list(project.stages.all())
        project.serial = 37
        tasks = []
        for title, column, who, label, priority, points, days, kind in [
            ("ثبت رویداد شروع خرید", 3, 1, "تحلیل داده", "normal", 2, -2, "task"),
            ("تأیید آدرس پیش از پرداخت", 3, 0, "طراحی", "high", 3, -1, "story"),
            ("اعتبارسنجی کد تخفیف", 2, 2, "بک‌اند", "high", 3, 1, "task"),
            ("آزمون خرید با اعتبار کیف پول", 2, 3, "تست", "normal", 2, 2, "task"),
            ("رفع ثبت سفارش تکراری", 1, 1, "پرداخت", "urgent", 3, 0, "bug"),
            ("طراحی فرم انتخاب آدرس", 1, 0, "طراحی", "normal", 5, 3, "story"),
            ("سازگاری صفحهٔ تسویه با موبایل", 1, 2, "فرانت‌اند", "high", 5, 2, "task"),
            ("بازنویسی پیام خطای پرداخت", 0, 3, "محتوا", "normal", 2, 4, "task"),
            ("نمایش زمان تحویل سفارش", 0, 2, "فرانت‌اند", "high", 3, 5, "story"),
            ("نمایش هزینهٔ ارسال در سبد خرید", 0, 1, "بک‌اند", "low", None, 10, "task"),
            ("طراحی حالت خالی سبد خرید", 0, 0, "طراحی", "normal", 3, 7, "story"),
        ]:
            tasks.append(change_task(project, sara, dict(title=title, stage=stages[column].pk,
                assignees=[users[who].pk], label=label, priority=priority, points=points, kind=kind,
                description="با دو بار لمس دکمهٔ پرداخت فقط یک شمارهٔ سفارش ایجاد شود." if kind=="bug" else "",
                due=str(today+timedelta(days=days)), sprint=sprint.pk if days <= 8 else None)))
        tasks[4].entries.create(user=sara, comment=True, text="@رضا این مورد روی موبایل هم تکرار می‌شود.")
        tasks[4].entries.create(user=reza, comment=True, text="مشکل را بازتولید کردم. تست ارسال درخواست تکراری را هم اضافه می‌کنم.")
        tasks[2].entries.create(user=nima, comment=True, text="سناریوی انقضای کد برای بازبینی آماده است.")
        for title, content, task in [
            ("قواعد پرداخت", "برای هر سبد خرید فقط یک سفارش ثبت می‌شود. تا زمان دریافت پاسخ بانک، دکمهٔ پرداخت غیرفعال می‌ماند.", tasks[4]),
            ("راهنمای طراحی فروشگاه", "پیام‌های فرم باید کوتاه باشند و اقدام بعدی را به خریدار نشان دهند.", tasks[5])
        ]:
            doc = project.documents.create(title=title)
            doc.tasks.add(task)
            doc.history.create(author=sara, title=title, version=1, body={"type":"doc", "content":[
                {"type":"heading", "attrs":{"level":2}, "content":[{"type":"text","text":"معیار پذیرش"}]},
                {"type":"paragraph", "content":[{"type":"text", "text":content}]}]})
        self.stdout.write("Created local demo")
