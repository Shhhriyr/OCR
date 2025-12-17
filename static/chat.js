// chat.js — مدیریت UI و ارسال پیام با Fetch
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const imageInput = document.getElementById("imageInput");
const messagesEl = document.getElementById("messages");
const typingIndicator = document.getElementById("typingIndicator");
const sendBtn = document.getElementById("sendBtn");
const imagePreview = document.getElementById("imagePreview");
const previewList = document.getElementById("previewList");
const pdfInput = document.getElementById("pdfInput");
const pdfPreview = document.getElementById("pdfPreview");
const pdfViewer = document.getElementById("pdfViewer");
const removePdfBtn = document.getElementById("removePdf");
const docInput = document.getElementById("docInput");
const docPreview = document.getElementById("docPreview");
const docNameEl = document.getElementById("docName");
const removeDocBtn = document.getElementById("removeDoc");
const newChatBtn = document.getElementById("newChatBtn");

function addMessage({ role, text, imageDataUrl = null, time = null, model = null }) {
    const wrapper = document.createElement("div");
    wrapper.className = `msg ${role === 'user' ? 'user' : 'bot'}`;

    const bubble = document.createElement("div");
    bubble.className = "bubble";

    if (text) {
        const p = document.createElement("div");
        p.innerText = text;
        bubble.appendChild(p);
    }

    if (imageDataUrl) {
        const img = document.createElement("img");
        img.src = imageDataUrl;
        img.className = "uploaded";
        // دانلود با کلیک روی تصویر داخل پیام‌ها
        img.addEventListener('click', () => {
            downloadImageFromSrc(img.src, `chat-image-${Date.now()}`);
        });
        bubble.appendChild(img);
    }

    wrapper.appendChild(bubble);

    const meta = document.createElement("div");
    meta.className = "meta";

    const metaContent = [];
    const t = time ? new Date(time) : new Date();
    metaContent.push(t.toLocaleString('fa-IR'));

    if (model && role === 'bot') {
        const modelName = model === '1' ? 'Scout' : 'Maverick';
        metaContent.push(`مدل: ${modelName}`);
    }

    meta.innerText = metaContent.join(' • ');
    wrapper.appendChild(meta);

    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function showTyping(on = true) {
    typingIndicator.style.display = on ? "block" : "none";
}

// دانلود تصویر از src (data URL یا blob URL)
async function downloadImageFromSrc(src, suggestedName = 'image') {
    try {
        const res = await fetch(src);
        const blob = await res.blob();
        const ext = (blob.type && blob.type.includes('/')) ? blob.type.split('/')[1] : 'png';
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${suggestedName}.${ext}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    } catch (e) {
        const a = document.createElement('a');
        a.href = src;
        a.download = `${suggestedName}.png`;
        document.body.appendChild(a);
        a.click();
        a.remove();
    }
}

// بازنمایی پیش‌نمایش برای همه فایل‌های انتخاب‌شده
function renderPreviews() {
    previewList.innerHTML = '';
    const files = imageInput.files;
    const pdfFile = pdfInput.files && pdfInput.files[0] ? pdfInput.files[0] : null;
    if (!files || files.length === 0) {
        imagePreview.style.display = 'none';
        return;
    }

    imagePreview.style.display = 'block';

    [...files].forEach((file, idx) => {
        if (!file.type.startsWith('image/')) return;

        const container = document.createElement('div');
        container.className = 'preview-container';

        const img = document.createElement('img');
        img.alt = 'پیشنمایش تصویر';

        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'remove-btn';
        removeBtn.textContent = '×';
        removeBtn.addEventListener('click', () => {
            // حذف فایل از input.files با DataTransfer
            const dt = new DataTransfer();
            [...imageInput.files].forEach((f, i) => {
                if (i !== idx) dt.items.add(f);
            });
            imageInput.files = dt.files;
            renderPreviews();
        });

        const reader = new FileReader();
        reader.onload = (e) => {
            img.src = e.target.result;
            // دانلود با کلیک روی تصویر در پیش‌نمایش
            img.addEventListener('click', () => {
                downloadImageFromSrc(img.src, file.name || `preview-image-${idx}`);
            });
        };
        reader.readAsDataURL(file);

        container.appendChild(img);
        container.appendChild(removeBtn);
        previewList.appendChild(container);
    });
}

// حذف همه پیش‌نمایش‌ها
function hideImagePreview() {
    imagePreview.style.display = 'none';
    previewList.innerHTML = '';
}

chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = messageInput.value.trim();
    const files = imageInput.files;
    const pdfFile = pdfInput.files && pdfInput.files[0] ? pdfInput.files[0] : null;
    const docFile = docInput.files && docInput.files[0] ? docInput.files[0] : null;

    if (!text && (!files || files.length === 0) && !pdfFile && !docFile) return;

    addMessage({ role: "user", text });

    // نمایش تصاویر کاربر در UI
    if (files && files.length > 0) {
        for (const f of files) {
            const userImageUrl = URL.createObjectURL(f);
            addMessage({ role: "user", text: "تصویر ارسال شد", imageDataUrl: userImageUrl });
        }
    }

    // آیکون تایپ
    showTyping(true);
    sendBtn.disabled = true;

    const form = new FormData();
    form.append("message", text || "");
    const modelSelect = document.getElementById("modelSelect");
    const endpoint = docFile ? 'doc' : (pdfFile ? 'pdf' : modelSelect.value);
    if (docFile) {
        form.append('doc', docFile);
        form.append('model', modelSelect.value);
        addMessage({ role: 'user', text: `DOC/DOCX ارسال شد: ${docFile.name}` });
    } else if (pdfFile) {
        form.append('pdf', pdfFile);
        form.append('model', modelSelect.value);
        addMessage({ role: 'user', text: `PDF ارسال شد: ${pdfFile.name}` });
    } else if (files && files.length > 0) {
        for (const f of files) {
            form.append("images", f); // نام فیلد باید با backend هماهنگ باشد
        }
    }

    try {
        const res = await fetch(`/${endpoint}`, {
            method: "POST",
            body: form
        });

        const j = await res.json();
        if (!j.ok) {
            addMessage({ role: "bot", text: "⚠️ خطا: " + (j.error || "پاسخی دریافت نشد") });
        } else {
            // نمایش پاسخ‌ها
            if (Array.isArray(j.replies)) {
                for (const r of j.replies) {
                    addMessage({ role: "bot", text: r.reply, model: (docFile || pdfFile) ? modelSelect.value : endpoint });
                }
            } else if (j.reply) {
                addMessage({ role: "bot", text: j.reply, model: (docFile || pdfFile) ? modelSelect.value : endpoint });
            }
            // لینک فایل markdown نتیجه برای PDF/DOC
            if ((docFile || pdfFile) && j.markdown) {
                addMessage({ role: "bot", text: `فایل نتیجه: output_src/${j.markdown}` });
            }
        }
    } catch (err) {
        addMessage({ role: "bot", text: "⚠️ خطای شبکه: " + String(err) });
    } finally {
        showTyping(false);
        sendBtn.disabled = false;
        // پاک کردن ورودی‌ها بعد از ارسال
        messageInput.value = "";
        imageInput.value = "";
        hideImagePreview();
        hidePdfPreview();
        hideDocPreview();
    }
});

// Event listener برای انتخاب تصویر
imageInput.addEventListener('change', function () {
    renderPreviews();
});

pdfInput.addEventListener('change', function (e) {
    const file = e.target.files[0];
    renderPdfPreview(file);
});

// Event listener برای حذف تصویر
removePdfBtn.addEventListener('click', function () {
    hidePdfPreview();
});

// DOC/DOCX preview
function renderDocPreview(file) {
    if (!file) {
        docPreview.style.display = 'none';
        docNameEl.textContent = '';
        return;
    }
    docNameEl.textContent = file.name || 'فایل انتخاب‌شده';
    docPreview.style.display = 'block';
}

function hideDocPreview() {
    docPreview.style.display = 'none';
    docNameEl.textContent = '';
    docInput.value = '';
}

docInput.addEventListener('change', function (e) {
    const file = e.target.files[0];
    renderDocPreview(file);
});

removeDocBtn.addEventListener('click', function () {
    hideDocPreview();
});
// دکمه حذف تکی داخل هر پیش‌نمایش اضافه می‌شود؛ حذف کلی با پاک کردن input کنترل می‌شود

// New Chat Button
newChatBtn.addEventListener('click', () => {
    // پاک کردن پیام‌ها از UI
    messagesEl.innerHTML = '';

    // فراخوانی endpoint برای پاک کردن تاریخچه
    fetch('/clear-history', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({})
    })
        .then(response => response.json())
        .then(data => {
            if (data.ok) {
                console.log('تاریخچه چت پاک شد');
                // اضافه کردن پیام خوش‌آمدگویی
                addMessage({
                    role: 'bot',
                    text: 'سلام! من هوش مصنوعی جاوید پردازان تحلیل فناورانه هستم. چطور می‌تونم کمکتون کنم؟',
                    time: new Date().toLocaleString('fa-IR'),
                    model: document.getElementById("modelSelect").value
                });
            } else {
                console.error('خطا در پاک کردن تاریخچه:', data.error);
            }
        })
        .catch(error => {
            console.error('خطا در ارتباط با سرور:', error);
        });
});
// پیش‌نمایش PDF
function renderPdfPreview(file) {
    if (!file || file.type !== 'application/pdf') {
        pdfPreview.style.display = 'none';
        pdfViewer.src = '';
        return;
    }
    const url = URL.createObjectURL(file);
    pdfViewer.src = url;
    pdfPreview.style.display = 'block';
}

function hidePdfPreview() {
    pdfPreview.style.display = 'none';
    pdfViewer.src = '';
    pdfInput.value = '';
}
