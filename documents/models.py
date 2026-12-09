from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class Document(models.Model):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    STATUS_CHOICES = [
        (PENDING, "Navbatda"),
        (PROCESSING, "Indekslanmoqda"),
        (READY, "Qidiruvga tayyor"),
        (FAILED, "Xato"),
    ]

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="pdfs/")
    file_hash = models.CharField(max_length=64, blank=True, db_index=True)  # SHA-256: bir xil fayl ikki marta yuklanmasligi uchun
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    page_count = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)
    progress = models.PositiveSmallIntegerField(default=0)  # 0 dan 100 gacha
    error_message = models.TextField(blank=True)
    ocr_pages = models.PositiveIntegerField(default=0)  # OCR bilan o'qilgan sahifalar

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.title

    @property
    def status_text(self):
        """Foydalanuvchiga ko'rsatiladigan qisqa holat matni."""
        if self.status == self.PROCESSING:
            return f"Indekslanmoqda {self.progress}%"
        if self.status == self.READY:
            return "Qidiruvga tayyor ✓"
        return self.get_status_display()


class Chunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    page = models.PositiveIntegerField()  # 1 dan boshlanadi
    order = models.PositiveIntegerField()  # hujjat ichidagi tartib raqami
    text = models.TextField()
    text_norm = models.TextField()  # so'z bo'yicha qidirish uchun normallashtirilgan matn
    embedding = models.BinaryField()  # float32 vektor (bytes ko'rinishida)

    class Meta:
        ordering = ["document", "order"]
        indexes = [models.Index(fields=["document", "page"])]


@receiver(post_delete, sender=Document)
def delete_pdf_file(sender, instance, **kwargs):
    """Document o'chirilganda PDF faylni diskdan ham o'chiradi."""
    if instance.file:
        instance.file.delete(save=False)
