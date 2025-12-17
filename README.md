# OCR Server with Groq AI

این پروژه یک سرور FastAPI است که امکان چت و پردازش تصاویر و اسناد (PDF, DOCX) را با استفاده از مدل‌های هوش مصنوعی Groq فراهم می‌کند.

## پیش‌نیازها

- Docker (برای اجرای کانتینری)
- Python 3.9+ (برای اجرای محلی)
- یک کلید API از [Groq Console](https://console.groq.com/)

## نصب و راه اندازی

### 1. تنظیم متغیرهای محیطی

ابتدا فایل `.env` را ایجاد کرده و کلید API خود را در آن قرار دهید (می‌توانید از فایل `.env` ایجاد شده استفاده کنید):

```env
GROQ_API_KEY=your_actual_api_key_here
```

### 2. اجرا با Docker (پیشنهادی)

برای ساخت و اجرای کانتینر، دستورات زیر را اجرا کنید:

```bash
# ساخت ایمیج
docker build -t ocr-server .

# اجرای کانتینر (با اتصال فایل .env)
docker run -d -p 8000:8000 --env-file .env --name ocr-server-instance ocr-server
```

برنامه در آدرس `http://localhost:8000` (یا IP سرور شما) در دسترس خواهد بود.

### 3. اجرا به صورت محلی (بدون Docker)

اگر می‌خواهید برنامه را مستقیماً روی سیستم خود (ویندوز/لینوکس) اجرا کنید:

1.  نصب وابستگی‌ها:
    ```bash
    pip install -r requirements.txt
    ```
    *نکته: برای تبدیل فایل‌های DOCX در ویندوز، بهتر است Microsoft Word یا LibreOffice نصب باشد.*

2.  اجرای سرور:
    ```bash
    uvicorn main:app --reload
    ```

## راهنمای استفاده از API (Curl & Postman)

از آنجا که این سرویس روی سرور اجرا می‌شود، برای ارسال فایل‌ها (تصویر، PDF، DOCX) باید از درخواست‌های `multipart/form-data` استفاده کنید. در مثال‌های زیر فرض شده است که آدرس سرور شما `http://YOUR_SERVER_IP:8000` است.

### استفاده با Curl
(دستورات زیر تک‌خطی هستند و در ترمینال ویندوز/لینوکس قابل اجرا می‌باشند)

**نکته مهم برای کاربران ویندوز (PowerShell):**
اگر در PowerShell خطا دریافت کردید، به جای `curl` از `curl.exe` استفاده کنید.

**1. چت با تصویر (مدل 1 یا 2):**
```bash
# لینوکس / مک / CMD
curl -X POST "http://YOUR_SERVER_IP:8000/1" -F "message=متن تصویر چیست؟" -F "images=@test.jpg"
curl.exe -X POST "http://localhost:5000/1" -F "message=لطفا متن این تصویر را استخراج کن" -F "images=@C:\Users\comir\OneDrive\Desktop\Pishro teb vandad\data\WhatsApp Image 2025-12-14 at 08.20.15.jpeg"
# ویندوز (PowerShell)
curl.exe -X POST "http://YOUR_SERVER_IP:8000/1" -F "message=متن تصویر چیست؟" -F "images=@test.jpg"
```

**2. پردازش فایل PDF:**
```bash
# لینوکس / مک / CMD
curl -X POST "http://YOUR_SERVER_IP:8000/pdf" -F "message=خلاصه کن" -F "model=1" -F "pdf=@file.pdf"

# ویندوز (PowerShell)
curl.exe -X POST "http://YOUR_SERVER_IP:8000/pdf" -F "message=خلاصه کن" -F "model=1" -F "pdf=@file.pdf"
```

**3. پردازش فایل Word (DOC/DOCX):**
```bash
# لینوکس / مک / CMD
curl -X POST "http://YOUR_SERVER_IP:8000/doc" -F "message=تحلیل کن" -F "model=2" -F "doc=@file.docx"

# ویندوز (PowerShell)
curl.exe -X POST "http://YOUR_SERVER_IP:8000/doc" -F "message=تحلیل کن" -F "model=2" -F "doc=@file.docx"
```

*نکته:*
*   جای `YOUR_SERVER_IP` آدرس IP سرور یا `localhost` را قرار دهید.
*   جای `test.jpg` یا `file.pdf` مسیر فایل خود را بدهید (مثلاً `C:\Images\test.jpg` یا `./test.jpg`).
*   در ویندوز اگر از PowerShell استفاده می‌کنید و خطا گرفتید، از `curl.exe` استفاده کنید یا دستور را در CMD بزنید.

### جزئیات پارامترها (چند خطی برای خوانایی)

### استفاده با Postman

برای تست با نرم‌افزار Postman مراحل زیر را انجام دهید:

1.  یک **New Request** ایجاد کنید.
2.  متد را روی **POST** قرار دهید.
3.  آدرس URL را وارد کنید (مثلاً `http://YOUR_SERVER_IP:8000/pdf`).
4.  به تب **Body** بروید.
5.  گزینه **form-data** را انتخاب کنید.
6.  فیلدها را به صورت زیر اضافه کنید:
    *   **Key**: `message` | **Value**: (متن سوال شما) | **Type**: Text
    *   **Key**: `model` | **Value**: `1` یا `2` | **Type**: Text (فقط برای pdf و doc)
    *   **Key**: `pdf` (یا `doc` یا `images`) | **Type**: را روی **File** قرار دهید و فایل را از سیستم خود انتخاب کنید.
7.  دکمه **Send** را بزنید.

## ساختار پروژه

- `main.py`: کد اصلی سرور
- `templates/`: فایل‌های HTML
- `static/`: فایل‌های CSS و JS
- `input/`: محل ذخیره فایل‌های آپلود شده (موقت روی سرور)
- `output_src/`: محل ذخیره خروجی‌های Markdown
