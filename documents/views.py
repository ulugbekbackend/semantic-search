from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView

from .forms import validate_pdf
from .models import Document


class IndexView(ListView):
    """Bosh sahifa: hujjatlar ro'yxati."""

    model = Document
    template_name = "documents/index.html"
    context_object_name = "documents"
    errors = []  # sahifada ko'rsatiladigan yuklash xatolari

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["errors"] = self.errors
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
            title = uploaded.name.rsplit(".", 1)[0]
            Document.objects.create(title=title, file=uploaded)
        if errors:
            self.errors = errors
            return self.get(request)
        return redirect("documents:index")


class DeleteView(View):
    def post(self, request, pk):
        get_object_or_404(Document, pk=pk).delete()
        return redirect("documents:index")


class StatusView(View):
    """Barcha hujjatlar holati JSON ko'rinishida (sahifa buni har 2 soniyada so'raydi)."""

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
