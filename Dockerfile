# استفاده از تصویر پایه پایتون
FROM python:3.11-slim

# تنظیم دایرکتوری کاری
WORKDIR /app

# نصب وابستگی‌های سیستمی مورد نیاز برای تبدیل اسناد (LibreOffice)
RUN apt-get update && apt-get install -y \
    libreoffice \
    && rm -rf /var/lib/apt/lists/*

# کپی کردن فایل نیازمندی‌ها و نصب آن‌ها
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# کپی کردن کل پروژه
COPY . .

# ایجاد دایرکتوری‌های مورد نیاز
RUN mkdir -p input output_src

# اکسپوز کردن پورت 8000
EXPOSE 8000

# دستور اجرا
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
