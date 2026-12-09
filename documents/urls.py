from django.urls import path

from .views import DeleteView, IndexView, PdfFileView, ReindexView, SearchView, StatusView, UploadView

app_name = "documents"

urlpatterns = [
    path("", IndexView.as_view(), name="index"),
    path("search/", SearchView.as_view(), name="search"),
    path("documents/upload/", UploadView.as_view(), name="upload"),
    path("documents/status/", StatusView.as_view(), name="status"),
    path("documents/<int:pk>/delete/", DeleteView.as_view(), name="delete"),
    path("documents/<int:pk>/reindex/", ReindexView.as_view(), name="reindex"),
    path("documents/<int:pk>/file/", PdfFileView.as_view(), name="file"),
]
