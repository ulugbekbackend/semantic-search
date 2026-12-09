from django.conf import settings
from django.core.exceptions import ValidationError


def validate_pdf(uploaded_file):
    """Faqat haqiqiy PDF qabul qilinadi: .pdf nomi, %PDF boshlanishi va hajm chegarasi."""
    if not uploaded_file.name.lower().endswith(".pdf"):
        raise ValidationError(f"{uploaded_file.name}: faqat PDF fayl yuklash mumkin.")
    if uploaded_file.size > settings.MAX_UPLOAD_BYTES:
        raise ValidationError(f"{uploaded_file.name}: fayl 100 MB dan katta.")
    header = uploaded_file.read(5)
    uploaded_file.seek(0)
    if header != b"%PDF-":
        raise ValidationError(f"{uploaded_file.name}: bu haqiqiy PDF fayl emas.")
