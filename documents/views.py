import time

from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView

from .forms import calculate_sha256, validate_pdf
from .models import Document
from .services.search import search_with_correction


class IndexView(ListView):
    """Bosh sahifa: hujjatlar ro'yxati."""

    model = Document
    template_name = "documents/index.html"
    context_object_name = "documents"
    errors = []  # sahifada ko'rsatiladigan yuklash xatolari

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["errors"] = self.errors
        context["ready_documents"] = [doc for doc in context["documents"] if doc.status == Document.READY]
        return context


class UploadView(IndexView):
    """Har bir to'g'ri PDF'ni "navbatda" hujjat sifatida saqlaydi; worker uni keyin indekslaydi.

    Agar ba'zi fayllar noto'g'ri bo'lsa, xuddi shu sahifa xatolar bilan qayta ko'rsatiladi.
    """

    http_method_names = ["post"]  # faqat POST (GET /documents/upload/ 405 qaytaradi)

    def post(self, request):
        errors = []
        for uploaded in request.FILES.getlist("files"):
            try:
                validate_pdf(uploaded)
            except ValidationError as error:
                errors.append(error.message)
                continue
            file_hash = calculate_sha256(uploaded)
            duplicate = Document.objects.filter(file_hash=file_hash).first()
            if duplicate:
                errors.append(f"{uploaded.name}: bu fayl allaqachon yuklangan ({duplicate.title}).")
                continue
            # Natijada foydalanuvchi o'zi yuklagan fayl nomini aynan ko'radi (.pdf bilan)
            Document.objects.create(title=uploaded.name, file=uploaded, file_hash=file_hash)
        if errors:
            self.errors = errors
            return self.get(request)
        return redirect("documents:index")


class DeleteView(View):
    def post(self, request, pk):
        get_object_or_404(Document, pk=pk).delete()
        return redirect("documents:index")


class ReindexView(View):
    """Xato bilan tugagan hujjatni qayta navbatga qo'yadi (worker uni yana indekslaydi)."""

    def post(self, request, pk):
        document = get_object_or_404(Document, pk=pk)
        if document.status == Document.FAILED:
            Document.objects.filter(pk=pk).update(status=Document.PENDING, progress=0, error_message="")
        return redirect("documents:index")


class StatusView(View):
    """Barcha hujjatlar holati JSON ko'rinishida (sahifa buni indekslash davomida har 2 soniyada so'raydi)."""

    def get(self, request):
        data = [
            {
                "id": doc.id,
                "status": doc.status,
                "text": doc.status_text,
                "page_count": doc.page_count,
                "error": doc.error_message,
            }
            for doc in Document.objects.all()
        ]
        return JsonResponse({"documents": data})


class PdfFileView(View):
    """PDF'ni brauzerda ochadi (havolaga #page=N qo'shilsa, shu sahifa ochiladi)."""

    def get(self, request, pk):
        doc = get_object_or_404(Document, pk=pk)
        try:
            pdf = doc.file.open("rb")
        except FileNotFoundError:
            raise Http404("PDF fayl diskda topilmadi")
        return FileResponse(pdf, content_type="application/pdf")


class SearchView(View):
    """Qidiruv: GET /search/?q=so'rov&docs=1,3 -> JSON (docs ixtiyoriy: faqat shu hujjatlardan qidirish)."""

    def get(self, request):
        query = request.GET.get("q", "").strip()
        if len(query) < 2:
            return JsonResponse({"error": "So'rov kamida 2 ta belgidan iborat bo'lsin."}, status=400)
        if not Document.objects.filter(status=Document.READY).exists():
            return JsonResponse({"results": [], "message": "Hali qidiruvga tayyor hujjat yo'q. Avval PDF yuklang."})

        document_ids = [int(item) for item in request.GET.get("docs", "").split(",") if item.isdigit()]
        started = time.perf_counter()
        results, corrected = search_with_correction(query, document_ids=document_ids or None)
        took_ms = round((time.perf_counter() - started) * 1000)
        return JsonResponse({
            "results": [self.serialize(result) for result in results],
            "took_ms": took_ms,
            "corrected_query": corrected,  # imlo tuzatilgan bo'lsa, qaysi matn bilan qidirilgani
        })

    @staticmethod
    def serialize(result):
        return {
            "document_id": result.document_id,
            "title": result.title,
            "page": result.page,
            "snippet": [[text, marked] for text, marked in result.snippet],
            "score_pct": result.score_pct,
            "dense": result.dense,
            "lexical": result.lexical,
        }
