// Yuklash: faylni tashlash yoki tanlash, so'ng formani yuborish.
const form = document.getElementById("upload-form");
const input = document.getElementById("file-input");
const dropZone = document.getElementById("drop-zone");

input.addEventListener("change", () => form.submit());

dropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropZone.classList.add("drag-over");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("drag-over"));
dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  input.files = event.dataTransfer.files;
  form.submit();
});

// Holat: har 2 soniyada serverdan so'rab, jadval qatorlarini yangilaydi.
async function refreshStatus() {
  const response = await fetch(window.STATUS_URL);
  const data = await response.json();
  for (const doc of data.documents) {
    const row = document.querySelector(`tr[data-id="${doc.id}"]`);
    if (!row) continue;
    row.querySelector(".pages").textContent = doc.page_count || "—";
    const badge = row.querySelector(".badge");
    badge.textContent = doc.text;
    badge.className = `badge badge-${doc.status}`;
    badge.title = doc.error;  // xato bo'lsa, sababi sichqoncha ustida ko'rinadi
  }
}
setInterval(refreshStatus, 2000);
