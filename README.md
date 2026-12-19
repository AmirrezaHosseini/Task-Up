# Task Up | Tasks and sprints

An independent task manager built with Nuxt, Django REST Framework and PostgreSQL. Plan sprints, assign work, move cards, leave comments and link tasks to versioned documents. This project is unaffiliated with ClickUp.

English is the default. Choose **EN / فارسی** on the sign-in screen or in the top bar to switch languages. Use the moon or sun icon to change themes. Both settings are saved in your browser. Persian uses a right-to-left layout and the Persian calendar. Switching languages preserves your own content.

[Deploy on Linux with Docker Compose](#server) · [اجرای روی سرور](#server) · [راه‌اندازی محلی در ویندوز](#setup)

![English board in dark mode with sample data](docs/board-dark.png)

<a id="server"></a>

## اجرای تسک آپ روی سرور لینوکس با Docker Compose

این راهنما برای یک سرور با دامنهٔ عمومی است. Caddy فایل‌های Nuxt را ارائه می‌کند، گواهی HTTPS می‌گیرد و درخواست‌های `/api/` را به Django و Gunicorn می‌فرستد. PostgreSQL روی شبکهٔ داخلی Docker است. فقط پورت‌های وب روی سرور منتشر می‌شوند.

### ۱. آماده‌سازی سرور

- [Docker Engine و افزونهٔ Compose](https://docs.docker.com/engine/install/ubuntu/) و OpenSSL را نصب کنید. با `docker compose version` و `openssl version` نصب را بررسی کنید.
- رکورد DNS نوع `A` دامنه را به IP سرور وصل کنید. اگر رکورد `AAAA` دارید، باید به IPv6 همین سرور اشاره کند. پورت‌های TCP شمارهٔ ۸۰ و ۴۴۳ باید آزاد و از اینترنت قابل دسترس باشند.
- کد پروژه را مثلاً در `/opt/task-up` قرار دهید. پوشه‌های `apps` و `infra` و فایل‌های `Dockerfile`، `compose.yaml`، `.dockerignore` و `.env.example` لازم‌اند. فایل `.env` و داده‌های محلی ویندوز در `.local` را منتقل نکنید. همهٔ فرمان‌های زیر را از ریشهٔ پروژه روی سرور اجرا کنید.

### ۲. تنظیم دامنه و رمزها

در اولین نصب، به جای `tasks.example.com` دامنهٔ خودتان را بدون `https://`، پورت یا مسیر بنویسید. این فرمان‌ها بر اساس [نمونهٔ تنظیمات](.env.example) سه مقدار تصادفی مستقل می‌سازند و فایل موجود را بازنویسی نمی‌کنند.

~~~bash
cd /opt/task-up
(
  set -euC
  umask 077
  domain=tasks.example.com
  key=$(openssl rand -hex 48)
  db_password=$(openssl rand -hex 32)
  admin_password=$(openssl rand -hex 32)
  printf '%s\n' "TASKUP_DOMAIN=$domain" "DJANGO_SECRET_KEY=$key" \
    "DB_PASSWORD=$db_password" "DB_ADMIN_PASSWORD=$admin_password" > .env
)
~~~

از `.env` یک نسخهٔ امن نگه دارید. PostgreSQL رمزهای اولیه را فقط هنگام ساخت پایگاه خالی اعمال می‌کند. تغییر رمزها در `.env` به‌تنهایی رمز کاربر موجود در پایگاه را عوض نمی‌کند.

### ۳. ساخت و اجرا

~~~bash
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS https://tasks.example.com/api/v1/session
~~~

در فرمان آخر هم دامنهٔ خود را جایگزین کنید. Django هنگام شروع، تغییرات ساختار پایگاه داده را خودکار اعمال می‌کند. صدور نخستین گواهی ممکن است چند دقیقه طول بکشد. پاسخ مورد انتظار پیش از ورود `{"user":null}` است. اگر سایت باز نشد، DNS و پورت‌ها را بررسی کنید و `docker compose logs --tail=100 web api db` را ببینید.

### ۴. ساخت حساب اول

نصب سرور حساب آزمایشی ندارد. فرمان زیر را یک‌بار در ترمینال تعاملی اجرا کنید. ایمیل، نام نمایشی و رمز را در پاسخ به پرسش‌ها وارد کنید. رمز در تاریخچهٔ فرمان‌ها ذخیره نمی‌شود.

~~~bash
docker compose exec api python manage.py shell -c '
from getpass import getpass
from django.contrib.auth.models import User
from django.core.validators import validate_email
email = input("Email: ").strip().lower()
validate_email(email)
name = input("Display name: ").strip()
password = getpass("Password: ")
if len(email) > 150 or not 1 <= len(name) <= 50:
    raise SystemExit("Check email and display name length.")
if not 12 <= len(password) <= 256 or password != getpass("Repeat password: "):
    raise SystemExit("Use 12 to 256 characters and enter the same password twice.")
User.objects.create_user(username=email, email=email, first_name=name, password=password)
print("Account created.")
'
~~~

در مرورگر به دامنهٔ خود با HTTPS بروید. با همین ایمیل و رمز وارد شوید، فضای کاری و اولین پروژه را بسازید و هم‌تیمی‌ها را با لینک دعوت اضافه کنید.

### ۵. پشتیبان‌گیری، به‌روزرسانی و توقف

پیش از به‌روزرسانی از پایگاه داده پشتیبان بگیرید. موفقیت فرمان را بررسی کنید و فایل را در محل امنی خارج از سرور نگه دارید.

~~~bash
umask 077
docker compose exec -T db pg_dump -U postgres -d taskup -Fc > "taskup-$(date +%Y%m%d-%H%M%S).dump"
~~~

برای به‌روزرسانی، نسخهٔ جدید کد را با حفظ `.env` در همان مسیر قرار دهید و دوباره `docker compose up -d --build --wait` را اجرا کنید. برای توقف از `docker compose down` استفاده کنید. داده‌های PostgreSQL و گواهی‌ها در volume باقی می‌مانند. **گزینهٔ `-v` این داده‌ها را حذف می‌کند.**

## Quick start on Windows x64

Install Python 3.13 and Node.js 22.18+ or 24 LTS. From the repository root in PowerShell, run the following commands.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
Push-Location infra
npm.cmd ci
Pop-Location
Push-Location apps/web
npm.cmd ci
Pop-Location
.\start.ps1 -Build
~~~

Open [the local app](http://127.0.0.1:8000/) and sign in as `sara@example.test` or `reza@example.test`. The first run creates a random demo password in `.local/DEMO_PASSWORD`. Keep the entire `.local` folder private. For subsequent runs use `.\start.ps1`. Rebuild after frontend changes. Existing workspaces keep their original data.

This is a local development setup. Do not expose the demo accounts or development server to the internet. Run `.\.venv\Scripts\python.exe apps/api/manage.py test team.tests team.browser` after building to exercise the API and Chrome workflows on a separate test database.

## راهنمای فارسی

زبان پیش‌فرض انگلیسی است. در صفحهٔ ورود یا نوار بالای برنامه می‌توانید فارسی و حالت تیره را انتخاب کنید. تنظیمات در مرورگر ذخیره می‌شوند. تغییر زبان، محتوای تسک‌ها یا اسناد شما را تغییر نمی‌دهد.

این مخزن شامل رابط فارسی راست‌به‌چپ Nuxt، سرویس Django REST Framework و طرح PostgreSQL است. نسخهٔ ایستای Nuxt و API از یک دامنه روی 127.0.0.1 سرو می‌شوند. [نیازمندی‌ها](docs/01-product.fa.md)، [طرح معماری](docs/02-architecture.fa.md) و [نقشهٔ راه](docs/03-roadmap.fa.md) تصمیم‌های مرحلهٔ طراحی را ثبت می‌کنند.

برای اولین اجرا، [راه‌اندازی روی ویندوز](#setup) را ببینید.

## اجرای دوباره روی ویندوز

در PowerShell از ریشهٔ پروژه اجرا کنید. اگر سرور از قبل باز است، مستقیم [فضای کاری](http://127.0.0.1:8000/) را باز کنید.

~~~powershell
.\start.ps1
~~~

برای بازسازی رابط پس از تغییرات، از ` .\start.ps1 -Build ` استفاده کنید. برای توقف سرور در پنجرهٔ اجرا Ctrl+C بزنید. PostgreSQL محلی جداگانه با فرمان زیر متوقف می‌شود.

~~~powershell
.\.venv\Scripts\python.exe infra/db.py stop
~~~

## ورود آزمایشی

چهار حساب نمایشی از رمز تصادفی مشترک همین نصب استفاده می‌کنند. اولین اجرای محلی فایل `.local/DEMO_PASSWORD` را می‌سازد. این فایل و سایر داده‌های پوشهٔ .local نباید منتشر شوند. در PowerShell می‌توانید رمز را به حافظهٔ کپی منتقل کنید.

~~~powershell
Get-Content -Raw -LiteralPath .local/DEMO_PASSWORD | Set-Clipboard
~~~

| ایمیل | نقش |
|---|---|
| sara@example.test | سارا، مالک |
| reza@example.test | رضا، عضو |
| nima@example.test | نیما، عضو |
| leila@example.test | لیلا، عضو |

سارا را در یک پنجره و رضا را در پنجرهٔ خصوصی وارد کنید. تسک جدید را به رضا بسپارید. پس از ذخیره، یادداشت بگذارید. رضا می‌تواند آن را در «کارهای من» همان پروژه ببیند و با کشیدن کارت یا انتخاب وضعیت، به مرحلهٔ بررسی منتقل کند. همگام‌سازی در بازگشت تمرکز یا هر ۱۰ ثانیه انجام می‌شود.

<a id="setup"></a>

## راه‌اندازی تازه روی Windows x64

Python 3.13، Node.js ترجیحاً 22.18 به بالا یا 24 LTS و npm نیاز است. مسیر اولین فرمان را با محل نصب مفسر تطبیق دهید.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
Push-Location infra
npm.cmd ci
Pop-Location
Push-Location apps/web
npm.cmd ci
Pop-Location
.\start.ps1 -Build
~~~

بستهٔ ویندوزی PostgreSQL فقط برای توسعه و روی پورت 55438 است. در اولین اجرا داده‌های محلی و کلیدها در .local ایجاد می‌شوند. برای PostgreSQL جداگانه متغیرهای PGDATABASE، PGHOST، PGPORT، PGUSER و PGPASSWORD را تنظیم کنید و از گزینهٔ -ExternalDatabase استفاده کنید. این گزینه دیتای آزمایشی ایجاد نمی‌کند. برای دادهٔ نمونه فقط روی پایگاه خالی مخصوص توسعه فرمان seed_demo را اجرا کنید.

## توسعه و آزمون

~~~powershell
.\.venv\Scripts\python.exe -m pytest apps/api -q
.\.venv\Scripts\python.exe apps/api/manage.py test team.browser
Push-Location apps/web
npm.cmd run check
npm.cmd run build
Pop-Location
~~~

آزمون مرورگر به Chrome و خروجی ساخته‌شدهٔ Nuxt نیاز دارد. آن را هم‌زمان با pytest اجرا نکنید چون Django به طور پیش‌فرض نام یکسانی برای دیتابیس تست انتخاب می‌کند. تصاویر آزمون در .local قرار می‌گیرند. برای توسعهٔ زنده با سرور Django روشن، فرمان npm.cmd run dev را در apps/web اجرا کنید.

### نتیجهٔ آزمون تحویل محلی

ساخت Nuxt و کنترل نوع TypeScript انجام شد. فرمان زیر ۷ آزمون رفتار API، دو آزمون پایلوت و یک مجموعهٔ مرورگر شامل دو سناریوی Playwright را در پایگاه موقت اجرا کرد. همه قبول شدند.

~~~powershell
.\.venv\Scripts\python.exe apps/api/manage.py test team.pilot team.tests team.browser
~~~

در آخرین اجرای داخلی با ۱۰۰۰ تسک، ۱۰۰ کار در اسپرینت و ۱۰ کاربر هم‌زمان، صدک ۹۵ خواندن برد ۴۶۴ میلی‌ثانیه و ثبت حرکت ۷۹۴ میلی‌ثانیه بود. اندازه‌گیری شامل ۲۰ درخواست از هر نوع در فرایند تست Django است و زمان شبکه و رندر مرورگر در آن حساب نشده است. زمان حرکت از هدف پیشنهادی ۵۰۰ میلی‌ثانیه بیشتر بود. بازآزمایی با حجم نمونهٔ بزرگ‌تر و بررسی زمان انتظار قفل پروژه در محیط پایلوت پیشنهاد می‌شود.

در آزمون بازیابی، دادهٔ نمونهٔ کاربران و پروژه با UTF-8 به‌صورت موقت صادر و دوباره وارد شد. متن فارسی، تاریخچهٔ تسک و پیوند سند بررسی شد. پشتیبان‌گیری خودکار محیط عملیاتی هنوز راه‌اندازی نشده است.

## ساختار و محدودیت‌ها

- apps/api/team شامل مدل‌ها، سرویس‌ها، دسترسی، اسناد و API است. برای نسخهٔ نخست این حوزه‌ها در یک اپ Django با فایل‌های جدا پیاده شده‌اند. مسیر اصلی /api/v1/ است. نمای پروژه با GET /api/v1/projects/{id}/ و revision به‌روزرسانی می‌شود. تغییر ترتیب، وضعیت، عضویت اسپرینت و آرشیو از PATCH /api/v1/projects/{id}/tasks/{id} با version استفاده می‌کند.
- apps/web/app شامل اجزای Vue، وضعیت مشترک در lib/store.ts و استایل‌های CSS و Tailwind است. متن اسناد Tiptap در JSONB نگهداری می‌شود. هر ذخیره نسخهٔ جداگانه می‌سازد. اگر ذخیره رد شد، پیش‌نویس تا زمانی که صفحه باز است در ویرایشگر باقی می‌ماند.
- شماره‌های داخلی عددی‌اند. برچسب متنی هر تسک فعلاً یکی است. نمای کارهای من و جست‌وجو در پروژهٔ جاری‌اند. تاریخ نمایش شمسی است و انتخابگر ورودی تاریخ از مرورگر استفاده می‌کند. پیوند دعوت در محیط localhost فقط روی همین رایانه باز می‌شود.
- برای میزبانی تیمی از [راهنمای اجرای روی سرور](#server) استفاده کنید. پشتیبان‌گیری دوره‌ای، تمرین بازیابی، پایش و آزمون بار را متناسب با نیاز تیم تنظیم کنید. سرور توسعهٔ ویندوز و حساب‌های نمایشی را در اینترنت قرار ندهید.
