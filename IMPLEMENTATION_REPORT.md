# گزارش پیاده‌سازی — کاتالوگ مشترک آگهی‌های جمع‌آوری‌شده (Eskanban)

**Baseline:** `master` @ `7baa886` — همهٔ چک‌ها روی همین کامیت اجرا شده‌اند.
**Patch:** [`eskanban-collected-catalogue.patch`](eskanban-collected-catalogue.patch) (git-apply، ۲۶ فایل، ۱۸۵۳ افزودن / ۱۳۰ حذف).

## نحوهٔ اعمال

```
git apply --check eskanban-collected-catalogue.patch   # بررسی
git apply eskanban-collected-catalogue.patch
```

پچ روی کلون تازهٔ `7baa886` با `git apply --check` تأیید شده است. بعد از اعمال، مایگریشن و تست‌ها را locally اجرا کنید (دستورها پایین)، بعد commit/push.

## فایل‌های تغییر‌یافته

**بک‌اند**
- `apps/api/app/db/models/property.py` — ستون `source_listing_id` (nullable، FK به `source_listings.id`، `ondelete RESTRICT`) + قید یکتای `uq_properties_owner_source (owner_user_id, source_listing_id)`.
- `apps/api/app/db/models/listing.py` — مدل `SourceListingPin` (جدا از `ListingInboxPin`، یکتا روی `(source_listing_id, user_id)`).
- `apps/api/app/db/models/__init__.py` — صادرات مدل جدید.
- `apps/api/alembic/versions/0014_property_source_and_source_listing_pins.py` — مایگریشن 0014 (up/down کامل، بدون دست‌زدن به مایگریشن‌های تاریخی).
- `apps/api/app/core/errors.py` — خطاهای `listing_already_added` (409) و `missing_property_values` (422).
- `apps/api/app/api/errors.py` — نگاشت وضعیت HTTP.
- `apps/api/app/schemas/listings.py` — `is_pinned` / `already_added` / `property_id` در `CollectedListingOut`؛ اسکیمای `AddToPropertyIn` (فقط `city_id` و `deal_type`) و `AddToPropertyOut`.
- `apps/api/app/services/listings.py` — اصلاح کوئری کاتالوگ (join صندوق محدود به آژانس کاربر جاری → بدون تکرار و بدون نشت وضعیت آژانس دیگر)، تابع وضعیت شخصی (`collected_personal_state`)، `set_collected_pin` (idempotent)، `add_collected_listing_to_property` (پیش‌چک + گرفتن IntegrityError و تبدیل به 409؛ فقط مقادیر ضروریِ جاافتاده پذیرفته می‌شود؛ مسیر `create_property` و ثبت event حفظ شده؛ هیچ تغییری در `ListingInbox` نمی‌دهد).
- `apps/api/app/api/v1/listings.py` — endpointهای جدید `pin` / `unpin` / `add-to-property` و پر شدن فیلدهای شخصی در `GET /collected`.
- `apps/api/tests/test_collected_personal_actions.py` — ۱۴ تست جدید.

**فرانت‌اند / BFF**
- مسیر اشتباه hide اصلاح شد: `collected/[id]/adopt/hide/route.ts` → `collected/[id]/hide/route.ts` (هیچ caller دیگری به مسیر قدیمی وابسته نبود).
- BFF routeهای جدید: `collected/[id]/pin`، `collected/[id]/unpin`، `collected/[id]/add-to-property` (الگوی session/origin مشابه بقیه).
- صفحهٔ جدید کاتالوگ: `src/app/[locale]/listings/collected/page.tsx` — فیلتر منبع/جست‌وجو/محله/نوع معامله، اندازه صفحهٔ ۸/۱۰/۲۰، صفحه‌بندی، حالت خالی واقعی.
- کامپوننت `CollectedCatalogue.tsx` — سنجاق/برداشتن سنجاق، حذف از فهرست من (hide)، افزودن به پرونده با فرم city/deal_type وقتی داده جاافتاده، وضعیت «قبلاً اضافه شده» با لینک پرونده، مدیریت 409 (تب دوم) به‌صورت همان وضعیت.
- `lib/listingDetail.ts` — جداسازی `detailGroups` از `ListingsTable` برای استفادهٔ مشترک در نمای جزئیات.
- `IngestionStatusPanel.tsx` — کارت‌های منبع حالا به `/listings/collected?source=...` می‌روند (تست‌هایش هم به‌روز شد).
- i18n (`en.ts`, `fa.ts`, `types.ts`)، `collectedListingTypes.ts`، `errorText.ts`.

## قراردادهای API

| Endpoint | بدنه/پاسخ |
|---|---|
| `POST /api/v1/listings/collected/{id}/pin` | پاسخ `{"pinned": true}`، idempotent |
| `POST /api/v1/listings/collected/{id}/unpin` | پاسخ `{"pinned": false}`، idempotent |
| `POST /api/v1/listings/collected/{id}/add-to-property` | بدنهٔ اختیاری `{"city_id?": int, "deal_type?": str}` → 201 با `property_id, deal_type, city_id, district, source, source_url`؛ 409 `listing_already_added`؛ 422 `missing_property_values` |
| `GET /api/v1/listings/collected` | `is_pinned` / `already_added` / `property_id` فقط برای کاربر جاری |

`/adopt` و همهٔ endpointهای صندوق آژانس بدون تغییر معنایی ماندند.

## نتایج تست‌ها (اجرا‌شده در sandbox)

| گیت | دستور | نتیجه |
|---|---|---|
| بک‌اند | `pytest` با Postgres واقعی (`ESKANBAN_TEST_DATABASE_URL`) | **550 passed, 1 xfailed** (شامل ۱۴ تست جدید؛ مایگریشن واقعی در هر اجرا از base تا head اعمال می‌شود) |
| مایگریشن | `alembic upgrade head` → `downgrade 0013` → `upgrade head` | موفق؛ ستون و قید یکتا بعد از re-upgrade موجود |
| فرانت‌اند تست | `npx vitest run` | **55 فایل / 477 تست passed** |
| تایپ‌چک | `npx tsc --noEmit` | بدون خطا |
| بیلد پروداکشن | `npm run build` | موفق؛ همهٔ routeهای BFF در مسیر درست رجیستر شدند |

## محدودیت‌ها و تصمیم‌های گرفته‌شده

- بیلد Docker/Compose در sandbox قابل اجرا نبود (docker ندارد) — بعد از اعمال پچ، `docker compose build` سمت خودتان یک بار اجرا کنید.
- endpoint «unhide» اضافه نشد؛ طبق spec، UI فعلی فقط hide دارد و جریان بی‌ربطی اختراع نشد.
- اگر فایل ساخته‌شده از یک آگهی soft-delete شود، کاربر نمی‌تواند دوباره از همان آگهی فایل بسازد (قید یکتای DB جلویش را می‌گیرد و UI همان «قبلاً اضافه شده» را نشان می‌دهد)؛ این یک تصمیم محصولی است و در صورت نیاز بعداً قابل تغییر است.
- فیلتر شهر در UI کاتالوگ با autocomplete نیامده (محله/نوع معامله/منبع/جست‌وجو هست)؛ API همچنان `city_id` را می‌پذیرد.
- تماس‌های آگهی مثل قبل فقط برای مدیر یا مشاور مسئولِ همان آژانس نمایش داده می‌شود (تست‌های فعلی حفظ شدند).
