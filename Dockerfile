FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SEARCH_MODEL_DIR=/models

# Tesseract skaner qilingan sahifalarni o'qish (OCR) uchun kerak.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-uzb tesseract-ocr-uzb-cyrl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Faqat build paytida: sozlamalar SECRET_KEY talab qiladi, bu vaqtinchalik qiymat ishlash paytida ishlatilmaydi.
# Model image ichida saqlanadi, shuning uchun ilova ishga tushganda internet kerak emas.
RUN SECRET_KEY=build-only python manage.py download_model \
    && SECRET_KEY=build-only python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "120"]
