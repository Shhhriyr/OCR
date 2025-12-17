import os
import base64
import datetime
import subprocess
import shutil
from typing import Optional, List
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from groq import Groq
from dotenv import load_dotenv

# بارگذاری متغیرهای محیطی از فایل .env
load_dotenv()

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

app = FastAPI()

# اطمینان از وجود دایرکتوری‌های مورد نیاز
os.makedirs("input", exist_ok=True)
os.makedirs("output_src", exist_ok=True)

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/outputs", StaticFiles(directory="output_src"), name="outputs")

chat_histories = {}
AI_INTRODUCTION = "من هوش مصنوعی جاوید پردازان تحلیل فناورانه هستم. چگونه می‌توانم به شما کمک کنم؟"

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY environment variable is not set. Please set it in .env file.")

client = Groq(api_key=GROQ_API_KEY)

# نگاشت کدهای انتخاب مدل در فرانت‌اند به نام کامل مدل در سرویس
# مدل‌های ویژن (تصویری) معتبر در Groq
MODEL_MAP = {
    "1": "meta-llama/llama-4-scout-17b-16e-instruct",
    "2": "meta-llama/llama-4-maverick-17b-128e-instruct",
}

def resolve_model(model_code_or_name: str) -> str:
    """اگر مقدار دریافتی عددی باشد (مثل '1' یا '2') آن را به نام کامل مدل نگاشت می‌کند.
    در غیر این صورت همان رشته ورودی بازگردانده می‌شود."""
    return MODEL_MAP.get(str(model_code_or_name), model_code_or_name)

def encode_image(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode("utf-8")

# تبدیل فایل‌های آفیس (DOC/DOCX) به PDF
def convert_office_to_pdf(input_path: str, output_dir: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    base_name, _ = os.path.splitext(os.path.basename(input_path))
    target_pdf = os.path.join(output_dir, f"{base_name}.pdf")
    errors: List[str] = []
    ext = os.path.splitext(input_path)[1].lower()
    
    # تلاش با LibreOffice (بررسی مسیرهای رایج ویندوز و متغیر محیطی)
    soffice_candidates = [
        shutil.which("soffice"),
        os.getenv("LIBREOFFICE_PATH"),
        r"C:\\Program Files\\LibreOffice\\program\\soffice.exe",
        r"C:\\Program Files (x86)\\LibreOffice\\program\\soffice.exe",
    ]
    for soffice in soffice_candidates:
        if not soffice:
            continue
        try:
            result = subprocess.run([
                soffice, "--headless", "--convert-to", "pdf:writer_pdf_Export", "--outdir", output_dir, input_path
            ], capture_output=True, text=True)
            if result.returncode == 0 and os.path.exists(target_pdf):
                return target_pdf
            else:
                errors.append(f"LibreOffice at '{soffice}' failed: code={result.returncode}, stderr={result.stderr}")
        except Exception as ex:
            errors.append(f"LibreOffice call exception at '{soffice}': {ex}")

    # تلاش با unoconv اگر موجود باشد (نیازمند LibreOffice)
    unoconv = shutil.which("unoconv")
    if unoconv:
        try:
            result = subprocess.run([
                unoconv, "-f", "pdf", "-o", output_dir, input_path
            ], capture_output=True, text=True)
            if result.returncode == 0 and os.path.exists(target_pdf):
                return target_pdf
            else:
                errors.append(f"unoconv failed: code={result.returncode}, stderr={result.stderr}")
        except Exception as ex:
            errors.append(f"unoconv exception: {ex}")

    # تلاش با docx2pdf (نیاز به نصب Microsoft Word روی ویندوز)
    # اگر فایل DOCX است، ابتدا تلاش با docx2pdf
    if ext == ".docx":
        try:
            from docx2pdf import convert as docx2pdf_convert
            docx2pdf_convert(input_path, output_dir)
            if os.path.exists(target_pdf):
                return target_pdf
        except Exception as ex:
            errors.append(f"docx2pdf exception: {ex}")

    # تلاش با Microsoft Word از طریق COM برای DOC/DOCX
    try:
        import win32com.client
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        in_abs = os.path.abspath(input_path)
        out_abs = os.path.abspath(target_pdf)
        doc_obj = word.Documents.Open(in_abs)
        # 17 = wdFormatPDF
        doc_obj.SaveAs(out_abs, FileFormat=17)
        doc_obj.Close(False)
        word.Quit()
        if os.path.exists(target_pdf):
            return target_pdf
    except Exception as ex:
        errors.append(f"win32com Word PDF export exception: {ex}")

    details = " | ".join(errors) if errors else "no converter available"
    raise RuntimeError("امکان تبدیل فایل DOC/DOCX به PDF وجود ندارد. لطفاً LibreOffice را نصب کنید (و مسیر soffice را در PATH یا LIBREOFFICE_PATH قرار دهید) یا docx2pdf/Microsoft Word در دسترس باشد. جزئیات: " + details)

@app.get("/", response_class=HTMLResponse)
async def get_chat_page(request: Request):
    return templates.TemplateResponse("chat_live.html", {"request": request})

@app.post("/clear-history")
async def clear_chat_history(request: Request):
    session_key = f"{request.client.host}_{request.headers.get('user-agent', '')}"
    chat_histories.pop(session_key, None)
    return JSONResponse({"ok": True, "message": "تاریخچه چت پاک شد"})

async def process_chat_request(request: Request, model: str, message: str, images: Optional[List[UploadFile]] = None):
    session_key = f"{request.client.host}_{request.headers.get('user-agent', '')}"
    if session_key not in chat_histories:
        chat_histories[session_key] = [{"role": "assistant", "content": AI_INTRODUCTION}]

    replies = []
    input_dir = "input"
    os.makedirs(input_dir, exist_ok=True)

    if not images:
        return JSONResponse({"ok": False, "error": "هیچ تصویری ارسال نشده"}, status_code=400)

    for image in images:
        try:
            image_bytes = await image.read()
            image_filename = image.filename
            image_path = os.path.join(input_dir, image_filename)
            with open(image_path, "wb") as f:
                f.write(image_bytes)
            b64 = encode_image(image_bytes)

            content_parts = [
                {"type": "text", "text": message},
                {"type": "image_url", "image_url": {"url": f"data:{image.content_type};base64,{b64}"}}
            ]

            local_history = [{"role": "assistant", "content": AI_INTRODUCTION}, {"role": "user", "content": content_parts}]

            resp = client.chat.completions.create(
                model=model,
                messages=local_history,
            )
            reply = resp.choices[0].message.content if resp.choices else str(resp)

            # ذخیره پاسخ هر تصویر در فایل markdown اختصاصی
            output_dir = "output_src"
            os.makedirs(output_dir, exist_ok=True)
            base_name, _ = os.path.splitext(image_filename)
            timestamp_human = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            timestamp_compact = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            md_filename = f"{base_name}__{timestamp_compact}.md"
            output_path = os.path.join(output_dir, md_filename)

            markdown_content = (
                f"# پاسخ پردازش تصویر\n\n"
                f"**مدل:** `{model}`\n\n"
                f"**زمان:** {timestamp_human}\n\n"
                f"**نام فایل تصویر:** `{image_filename}`\n\n"
                f"**ورودی کاربر:**\n{message}\n\n"
                f"**تصویر:**\n\n![{image_filename}](../input/{image_filename})\n\n"
                f"**پاسخ مدل:**\n\n{reply}\n"
            )

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(markdown_content)

            # ساخت لینک دانلود و مسیر فایل
            download_url = f"{request.base_url}outputs/{md_filename}"
            
            # اضافه کردن مسیر فایل markdown به پاسخ
            replies.append({
                "image": image_filename,
                "reply": reply,
                "markdown": md_filename,
                "markdown_url": download_url,
                "markdown_content": markdown_content
            })

        except Exception as e:
            print(f"Error processing image {image.filename}: {e}")
            replies.append({
                "image": image.filename,
                "error": f"خطا در پردازش تصویر: {e}"
            })

    return JSONResponse({"ok": True, "replies": replies})

@app.post("/1")
async def chat_scout(request: Request, message: str = Form(...), images: List[UploadFile] = File(...)):
    return await process_chat_request(
        request,
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        message=message,
        images=images
    )

@app.post("/2")
async def chat_maverick(request: Request, message: str = Form(...), images: List[UploadFile] = File(...)):
    return await process_chat_request(
        request,
        model="meta-llama/llama-4-maverick-17b-128e-instruct",
        message=message,
        images=images
    )

# PDF endpoint: تبدیل صفحات PDF به تصویر و ذخیره خروجی در یک فایل Markdown
@app.post("/pdf")
async def chat_pdf(request: Request, message: str = Form(""), model: str = Form(...), pdf: UploadFile = File(...)):
    if fitz is None:
        return JSONResponse({"ok": False, "error": "کتابخانه PyMuPDF نصب نیست. لطفاً 'pip install pymupdf' را نصب کنید."}, status_code=500)

    # تبدیل مقدار دریافتی از فرانت‌اند به نام کامل مدل
    model_resolved = resolve_model(model)

    session_key = f"{request.client.host}_{request.headers.get('user-agent', '')}"
    if session_key not in chat_histories:
        chat_histories[session_key] = [{"role": "assistant", "content": AI_INTRODUCTION}]

    input_dir = "input"
    os.makedirs(input_dir, exist_ok=True)

    try:
        pdf_bytes = await pdf.read()
        pdf_filename = pdf.filename
        pdf_path = os.path.join(input_dir, pdf_filename)
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)

        # باز کردن PDF و رندر صفحات به تصویر
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_images = []
        replies = []

        for i in range(doc.page_count):
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=450)
            base_name, _ = os.path.splitext(pdf_filename)
            img_name = f"{base_name}_page_{i+1}.png"
            img_path = os.path.join(input_dir, img_name)
            pix.save(img_path)
            page_images.append(img_name)

            with open(img_path, "rb") as img_f:
                image_bytes = img_f.read()
            b64 = encode_image(image_bytes)

            content_parts = [
                {"type": "text", "text": message},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
            ]

            local_history = [{"role": "assistant", "content": AI_INTRODUCTION}, {"role": "user", "content": content_parts}]
            resp = client.chat.completions.create(model=model_resolved, messages=local_history)
            reply = resp.choices[0].message.content if resp.choices else str(resp)
            replies.append({"page": i+1, "image": img_name, "reply": reply})

        # ساخت فایل Markdown با نام PDF
        output_dir = "output_src"
        os.makedirs(output_dir, exist_ok=True)
        base_name, _ = os.path.splitext(pdf_filename)
        md_filename = f"{base_name}.md"
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        md_lines = [
            f"# خروجی پردازش PDF",
            f"\n**مدل:** `{model_resolved}`",
            f"\n**زمان:** {timestamp}",
            f"\n**نام فایل PDF:** `{pdf_filename}`\n",
        ]
        for r in replies:
            md_lines.append("\n---\n")
            md_lines.append(f"\n## صفحه {r['page']}")
            md_lines.append(f"\n![صفحه {r['page']}](../input/{r['image']})\n")
            md_lines.append(f"\n**پاسخ مدل:**\n\n{r['reply']}\n")

        output_path = os.path.join(output_dir, md_filename)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        download_url = f"{request.base_url}outputs/{md_filename}"
        return JSONResponse({
            "ok": True, 
            "replies": replies, 
            "markdown": md_filename,
            "markdown_url": download_url,
            "markdown_content": "\n".join(md_lines)
        })

    except Exception as e:
        return JSONResponse({"ok": False, "error": f"خطا در پردازش PDF: {e}"}, status_code=500)

# DOC/DOCX endpoint: تبدیل به PDF سپس پردازش مشابه PDF
@app.post("/doc")
async def chat_doc(request: Request, message: str = Form(""), model: str = Form(...), doc: UploadFile = File(...)):
    if fitz is None:
        return JSONResponse({"ok": False, "error": "کتابخانه PyMuPDF نصب نیست. لطفاً 'pip install pymupdf' را نصب کنید."}, status_code=500)

    model_resolved = resolve_model(model)

    session_key = f"{request.client.host}_{request.headers.get('user-agent', '')}"
    if session_key not in chat_histories:
        chat_histories[session_key] = [{"role": "assistant", "content": AI_INTRODUCTION}]

    input_dir = "input"
    os.makedirs(input_dir, exist_ok=True)

    try:
        doc_bytes = await doc.read()
        doc_filename = doc.filename
        doc_path = os.path.join(input_dir, doc_filename)
        with open(doc_path, "wb") as f:
            f.write(doc_bytes)

        # تبدیل به PDF
        pdf_path = convert_office_to_pdf(doc_path, input_dir)
        pdf_filename = os.path.basename(pdf_path)

        # باز کردن PDF و رندر صفحات به تصویر
        doc_pdf = fitz.open(pdf_path)
        replies = []
        base_name, _ = os.path.splitext(pdf_filename)

        for i in range(doc_pdf.page_count):
            page = doc_pdf.load_page(i)
            pix = page.get_pixmap(dpi=450)
            img_name = f"{base_name}_page_{i+1}.png"
            img_path = os.path.join(input_dir, img_name)
            pix.save(img_path)

            with open(img_path, "rb") as img_f:
                image_bytes = img_f.read()
            b64 = encode_image(image_bytes)

            content_parts = [
                {"type": "text", "text": message},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
            ]

            local_history = [{"role": "assistant", "content": AI_INTRODUCTION}, {"role": "user", "content": content_parts}]
            resp = client.chat.completions.create(model=model_resolved, messages=local_history)
            reply = resp.choices[0].message.content if resp.choices else str(resp)
            replies.append({"page": i+1, "image": img_name, "reply": reply})

        # ساخت فایل Markdown با نام PDF (هم‌نام DOC/DOCX)
        output_dir = "output_src"
        os.makedirs(output_dir, exist_ok=True)
        md_filename = f"{base_name}.md"
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        md_lines = [
            f"# خروجی پردازش DOC/DOCX",
            f"\n**مدل:** `{model_resolved}`",
            f"\n**زمان:** {timestamp}",
            f"\n**نام فایل DOC/DOCX:** `{doc_filename}`\n",
        ]
        for r in replies:
            md_lines.append("\n---\n")
            md_lines.append(f"\n## صفحه {r['page']}")
            md_lines.append(f"\n![صفحه {r['page']}](../input/{r['image']})\n")
            md_lines.append(f"\n**پاسخ مدل:**\n\n{r['reply']}\n")

        output_path = os.path.join(output_dir, md_filename)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        return JSONResponse({"ok": True, "replies": replies, "markdown": md_filename})

    except Exception as e:
        return JSONResponse({"ok": False, "error": f"خطا در پردازش DOC/DOCX: {e}"}, status_code=500)