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

// Holat: navbatda yoki indekslanayotgan hujjat bor ekan, har 2 soniyada serverdan so'rab jadvalni yangilaydi.
// Hamma hujjat tayyor (yoki xato) bo'lgach so'rash to'xtaydi; yuklash/qayta indekslashda sahifa qayta yuklanib, yana boshlanadi.
const STATUS_INTERVAL = 2000;

async function refreshStatus() {
  let data;
  try {
    data = await (await fetch(window.STATUS_URL)).json();
  } catch {
    setTimeout(refreshStatus, STATUS_INTERVAL);  // server vaqtincha javob bermadi: keyinroq yana urinamiz
    return;
  }
  for (const doc of data.documents) {
    const row = document.querySelector(`tr[data-id="${doc.id}"]`);
    if (!row) continue;
    row.querySelector(".pages").textContent = doc.page_count || "—";
    const badge = row.querySelector(".badge");
    badge.textContent = doc.text;
    badge.className = `badge badge-${doc.status}`;
    badge.title = doc.error;  // xato bo'lsa, sababi sichqoncha ustida ko'rinadi
    row.querySelector(".reindex").hidden = doc.status !== "failed";  // "Qayta indekslash" faqat xatoda
  }
  const busy = data.documents.some((doc) => doc.status === "pending" || doc.status === "processing");
  if (busy) setTimeout(refreshStatus, STATUS_INTERVAL);
}
refreshStatus();

// Qidiruv: so'rovni serverga yuborib, natijalarni kartalar ko'rinishida chiqaradi.
const searchForm = document.getElementById("search-form");
const searchInput = document.getElementById("search-input");
const searchMessage = document.getElementById("search-message");
const resultsList = document.getElementById("results");

function showMessage(text) {
  searchMessage.textContent = text;
  searchMessage.hidden = !text;
}

// Foiz rangi: 70+ yashil, 40-70 sariq, 40 dan kam kulrang
function scoreClass(percent) {
  if (percent >= 70) return "score-high";
  if (percent >= 40) return "score-medium";
  return "score-low";
}

function makeSnippet(parts) {
  const paragraph = document.createElement("p");
  paragraph.className = "snippet";
  for (const [text, marked] of parts) {
    if (marked) {
      const mark = document.createElement("mark");
      mark.textContent = text;
      paragraph.append(mark);
    } else {
      paragraph.append(text);
    }
  }
  return paragraph;
}

function makeResultCard(result) {
  const item = document.createElement("li");
  item.className = "result";

  const header = document.createElement("div");
  header.className = "result-header";

  const link = document.createElement("a");
  link.href = `${window.FILE_URL.replace("/0/", `/${result.document_id}/`)}#page=${result.page}`;
  link.target = "_blank";
  link.textContent = `${result.title}, ${result.page}-sahifa`;

  const badge = document.createElement("span");
  badge.className = `score ${scoreClass(result.score_pct)}`;
  badge.textContent = `${result.score_pct}%`;
  badge.title = `ma'no: ${result.dense} · so'z mosligi: ${Math.round(result.lexical * 100)}%`;

  header.append(link, badge);
  item.append(header, makeSnippet(result.snippet));
  return item;
}

// Tanlangan hujjatlar id'lari. Hammasi tanlangan bo'lsa, bo'sh ro'yxat (ya'ni filtrsiz) qaytadi.
function selectedDocumentIds() {
  const boxes = [...document.querySelectorAll("#doc-filter input")];
  const checked = boxes.filter((box) => box.checked);
  return checked.length === boxes.length ? [] : checked.map((box) => box.value);
}

// Qidiruv tarixi: oxirgi 5 ta so'rov brauzerda (localStorage) saqlanadi.
const HISTORY_KEY = "searchHistory";
const HISTORY_SIZE = 5;
const historyBox = document.getElementById("search-history");

function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
  } catch {
    return [];  // tarix buzilgan bo'lsa, bo'sh deb hisoblaymiz
  }
}

function saveToHistory(query) {
  const history = [query, ...loadHistory().filter((item) => item !== query)].slice(0, HISTORY_SIZE);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(history));
  renderHistory();
}

function renderHistory() {
  const buttons = loadHistory().map((query) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "history-item";
    button.textContent = query;
    button.addEventListener("click", () => {
      searchInput.value = query;
      searchForm.requestSubmit();
    });
    return button;
  });
  historyBox.replaceChildren(...buttons);
}

async function runSearch(event) {
  event.preventDefault();
  const query = searchInput.value.trim();
  resultsList.replaceChildren();
  const boxes = document.querySelectorAll("#doc-filter input");
  if (boxes.length && ![...boxes].some((box) => box.checked)) {
    showMessage("Kamida bitta hujjatni tanlang.");
    return;
  }
  showMessage("Qidirilmoqda…");
  let url = `${window.SEARCH_URL}?q=${encodeURIComponent(query)}`;
  const ids = selectedDocumentIds();
  if (ids.length) url += `&docs=${ids.join(",")}`;
  let response, data;
  try {
    response = await fetch(url);
    data = await response.json();
  } catch {
    // tarmoq uzildi yoki server JSON o'rniga xato sahifasini qaytardi (masalan 500)
    showMessage("Qidiruvda xatolik yuz berdi. Birozdan keyin qayta urinib ko'ring.");
    return;
  }
  if (!response.ok) {
    showMessage(data.error);
    return;
  }
  saveToHistory(query);
  const info = `${data.results.length} ta natija (${data.took_ms} ms)`;
  const fixed = data.corrected_query ? `«${data.corrected_query}» deb tushunildi (imlo tuzatildi). ` : "";
  showMessage(data.message || fixed + info);
  resultsList.append(...data.results.map(makeResultCard));
}

searchForm.addEventListener("submit", runSearch);
renderHistory();
