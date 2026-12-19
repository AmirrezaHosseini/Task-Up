# Click Up | Tasks and sprints

An independent task manager built with Nuxt, Django REST Framework and PostgreSQL. Plan sprints, assign work, move cards, leave comments and link tasks to versioned documents. This project is unaffiliated with ClickUp.

English is the default. Choose **EN / فارسی** on the sign-in screen or in the top bar to switch languages. Use the moon or sun icon to change themes. Both settings are saved in your browser. Persian uses a right-to-left layout and the Persian calendar. Switching languages preserves your own content.

![English board in dark mode with sample data](docs/board-dark.png)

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
- این سرور برای استفادهٔ محلی است. پیش از میزبانی تیمی، انتشار با HTTPS، تنظیم میزبان و کوکی امن، کاربر محدود پایگاه، نسخهٔ به‌روز PostgreSQL، حساب‌های واقعی با رمزهای مجزا، پشتیبان‌گیری و تمرین بازیابی، پایش و آزمون بار لازم است. سرور توسعه و حساب‌های نمایشی را در اینترنت قرار ندهید.
