# Hujjatlardan ma'no bo'yicha qidiruv

O'zbek tilidagi PDF kitob va qo'llanmalar ichidan **ma'no bo'yicha** qidiradigan Django ilovasi. So'rov hujjatdagidan boshqacha so'zlar bilan yozilsa ham tegishli joy topiladi va qaysi fayl, qaysi sahifada ekani ko'rsatiladi.

Pullik xizmat va API kaliti kerak emas. Hammasi lokal ishlaydi: ochiq `multilingual-e5-small` modeli ONNX Runtime orqali (PyTorch yo'q), ma'lumotlar SQLite'da.

![Bosh sahifa](assets/screenshots/main.jpg)

## Imkoniyatlar

- Bir nechta PDF yuklash (drag&drop yoki tanlash), ro'yxat, o'chirish, har bir hujjatning holati ("Navbatda", "Indekslanmoqda 45%", "Qidiruvga tayyor ✓", "Xato").
- Har so'rovga eng mos 10 ta parcha: qaysi fayl, qaysi sahifa, mos so'zlari belgilangan matn va o'xshashlik foizi (eng yaqini birinchi).
- Natijadagi havola PDF'ni aynan shu sahifada ochadi.
- Kirill va lotin yozuvi bir-birini topadi: kirillcha hujjatni lotincha so'rov bilan va aksincha qidirish mumkin.
- Imlo xatosi bo'lgan so'rov ham topiladi: `ortacha` → `o'rtacha`, `tatil` → `ta'til` (hujjatda yo'q so'z eng yaqin mavjud so'zga almashtiriladi, foydalanuvchiga qaysi so'rov bilan qidirilgani ko'rsatiladi).
- Matn qatlami yo'q (skaner qilingan) sahifalar avtomatik OCR (Tesseract, `uzb` va `uzb_cyrl`) bilan o'qiladi.
- Qo'shimcha: hujjatlar bo'yicha filtr, qidiruv tarixi (oxirgi 5 ta), bir xil faylni ikki marta yuklashdan himoya (SHA-256), xato bilan tugagan hujjatni qayta indekslash.

## Ishga tushirish

**Talablar:** Docker va Docker Compose v2, taxminan 3 GB bo'sh xotira (RAM) va 3 GB disk. Birinchi build'da internet kerak (model ~470 MB va Tesseract paketlari yuklanadi), keyin ilova internetsiz ishlaydi.

```bash
git clone https://github.com/ulugbekbackend/semantic-search.git
cd semantic-search

# 1) .env fayli: faqat SECRET_KEY kerak (tasodifiy qiymat yaratiladi)
echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')" > .env

# 2) ishga tushirish
docker compose up --build
```

Ilova `http://localhost:8000` da ochiladi. Birinchi build bir necha daqiqa oladi (modelni yuklaydi), keyingilari tez.

- Boshqa port kerak bo'lsa, `.env` ga `APP_PORT=8080` qo'shing.
- Fonda ishlatish: `docker compose up -d --build`. To'xtatish: `docker compose down`. Server qayta yonganda konteyner o'zi ko'tariladi (`restart: unless-stopped`, Docker xizmati yoqilgan bo'lsa); indekslovchi jarayon to'xtab qolsa, u ham o'zi qayta ishga tushadi.
- Loyiha papkasi konteynerga ulanadi, shuning uchun baza (`db.sqlite3`) va yuklangan PDF'lar (`media/`) oddiy Django loyihasidagidek host'da `manage.py` yonida saqlanadi, ularni oldindan yaratish shart emas. To'liq tozalash: `docker compose down`, so'ng `rm -rf media db.sqlite3` (keyingi ishga tushirishda qayta yaratiladi).
- Testlar: `docker compose run --rm web python manage.py test`.

**Birinchi qidiruv** model xotiraga yuklanishi uchun 2–5 soniya oladi, keyingilari taxminan 0.1 soniya.

## Docker'siz ishga tushirish

Docker o'rnatish imkoni bo'lmasa, ilovani oddiy Python muhitida ham ishlatish mumkin. Docker bilan farqi: Tesseract (OCR) va modelni o'zingiz o'rnatasiz, web va worker esa ikkita alohida jarayon bo'ladi.

**Talablar:** Python **3.12** (paketlar versiyalari shu versiya uchun pin qilingan), `git`, taxminan 3 GB bo'sh xotira (RAM) va 1 GB disk (paketlar ~350 MB, model ~470 MB). Model yuklash va paketlarni o'rnatish uchun internet kerak.

**1. Kodni olish va muhit yaratish**

```bash
git clone https://github.com/ulugbekbackend/semantic-search.git
cd semantic-search

python3.12 -m venv venv
source venv/bin/activate          # Windows (PowerShell): venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. `.env` fayli** (loyiha papkasida)

```bash
echo "SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" > .env
echo "DEBUG=True" >> .env          # faqat sinov uchun, sababi pastda
```

Windows (PowerShell) uchun: `.env` faylini oddiy matn muharririda yarating va ikki qatorni qo'lda yozing: `SECRET_KEY=` (uzun tasodifiy matn) va `DEBUG=True`.

**3. Modelni yuklash** (bir marta, ~470 MB)

```bash
python manage.py download_model
```

Model `models/` papkasiga tushadi. Boshqa joyga saqlash uchun `.env` ga `SEARCH_MODEL_DIR=/to'liq/yo'l` qo'shing.

**4. Bazani tayyorlash**

```bash
python manage.py migrate
```

**5. Ikkita jarayonni ishga tushirish** (ikkita alohida terminal, ikkalasida ham `venv` faol bo'lsin)

```bash
python manage.py runserver        # 1-terminal: sayt, http://localhost:8000
python manage.py run_worker       # 2-terminal: yuklangan hujjatlarni indekslaydi
```

Worker ishlamasa, yuklangan hujjat abadiy "Navbatda" holatida qoladi. Boshqa port kerak bo'lsa: `python manage.py runserver 8080`.

**6. Tesseract (OCR), ixtiyoriy**

Faqat skaner qilingan (rasm ko'rinishidagi) sahifalar uchun kerak. Usiz matnli sahifalar to'liq ishlaydi; matni yo'q sahifalar (skaner yoki bo'sh sahifa) o'tkazib yuboriladi va hujjat holati ustida ogohlantirish chiqadi. Hujjat butunlay skanerdan iborat bo'lsa, "Xato" holatiga o'tadi.

| Tizim | O'rnatish |
|---|---|
| Ubuntu / Debian | `sudo apt install tesseract-ocr tesseract-ocr-uzb tesseract-ocr-uzb-cyrl` |
| macOS (Homebrew) | `brew install tesseract tesseract-lang` |
| Windows | Tesseract o'rnatuvchisini o'rnating, o'zbek (`uzb`, `uzb_cyrl`) til fayllarini tanlang va `tesseract` ni `PATH` ga qo'shing |

O'rnatilganini tekshirish: `tesseract --list-langs` ro'yxatida `uzb` va `uzb_cyrl` bo'lishi kerak.

### Linux serverda (gunicorn bilan, Docker'siz)

`runserver` faqat sinov uchun. Serverda gunicorn ishlating:

```bash
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 120
```

`.env` da `DEBUG=True` **qo'ymang**. Worker alohida jarayon bo'lib doim ishlab turishi kerak. Eng oddiy yo'li: `systemd` xizmati yoki `tmux`/`screen`. Misol uchun `systemd` (yo'llarni o'zingiznikiga almashtiring):

```ini
# /etc/systemd/system/semantic-search-web.service
[Service]
WorkingDirectory=/yo'l/semantic-search
ExecStart=/yo'l/semantic-search/venv/bin/gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 120
Restart=always

# /etc/systemd/system/semantic-search-worker.service
[Service]
WorkingDirectory=/yo'l/semantic-search
ExecStart=/yo'l/semantic-search/venv/bin/python manage.py run_worker
Restart=always
```

(Ikkala faylga ham `[Unit]` va `[Install] WantedBy=multi-user.target` bo'limlarini qo'shing, so'ng `systemctl enable --now ...`.) Web uchun **bitta** gunicorn jarayoni (`--workers 1`) tavsiya etiladi: model har jarayonda alohida yuklanib, xotirani ~1 GB dan oshiradi.

### Nega `DEBUG=True` va `whitenoise`

- CSS va JS (statik fayllar) `runserver` da faqat `DEBUG=True` bo'lganda beriladi. Aks holda sahifa uslubsiz chiqadi.
- gunicorn statik fayllarni o'zi bermaydi. Shuning uchun loyihada `whitenoise` bor: `collectstatic` dan keyin statik fayllarni gunicorn orqali beradi va alohida veb-server (nginx) kerak bo'lmaydi.
- Xulosa: `runserver` + `DEBUG=True` bo'lsa `whitenoise` ishlatilmaydi, gunicorn + `collectstatic` bo'lsa ishlatiladi. Docker varianti ikkinchisiga o'xshaydi (`collectstatic` build paytida bajariladi).

### Muammolar bo'lsa

| Belgi | Sabab va yechim |
|---|---|
| `RuntimeError: SECRET_KEY is not set` | `.env` yo'q yoki bo'sh. 2-qadamni bajaring, buyruqlarni loyiha papkasidan ishga tushiring |
| Sahifa uslubsiz (CSS yo'q) | `.env` da `DEBUG=True` qo'ying yoki `python manage.py collectstatic --noinput` bajaring |
| Hujjat "Navbatda" da turib qoldi | `run_worker` ishlamayapti: 5-qadamdagi ikkinchi terminalni oching |
| Hujjat "Xato" (belgi ustiga sichqoncha olib borilsa, sababi chiqadi): model topilmadi | `python manage.py download_model` ni bajaring (yoki `SEARCH_MODEL_DIR` to'g'ri yo'lni ko'rsatsin) |
| Ogohlantirish "N ta sahifada matn yo'q va OCR ishlamadi" yoki "Xato: Hujjatda matn topilmadi" | Hujjatda skaner (yoki bo'sh) sahifalar bor va Tesseract o'rnatilmagan. 6-qadamda Tesseract o'rnating, so'ng "Xato" hujjat uchun "Qayta indekslash" ni bosing (tayyor hujjatni esa o'chirib qayta yuklang) |
| `pip install` xato beradi (`onnxruntime`, `pymupdf`) | Python 3.12 ishlatilayotganini tekshiring: `python --version` |
| `ModuleNotFoundError` | `venv` faol emas: `source venv/bin/activate` |
| `Address already in use` | Port band: `runserver 8080` kabi boshqa port bering |

**Ma'lumotlarni tozalash:** to'xtatib, `rm -rf db.sqlite3 media`, so'ng `python manage.py migrate`.

**Testlar va baholash:** `python manage.py test` va `python scripts/eval_queries.py --top 3` (Tesseract bo'lmasa, OCR testi avtomatik o'tkazib yuboriladi).

## Arxitektura

```mermaid
flowchart LR
    U[PDF yuklash] --> E1
    subgraph W[Worker: fon jarayoni]
        direction LR
        E1[Matn olish<br/>PyMuPDF] --> E2{Matn bormi?}
        E2 -- yo'q --> E3[OCR<br/>Tesseract]
        E2 -- ha --> E4[Chunklash<br/>sahifa ichida]
        E3 --> E4
        E4 --> E5[Embedding<br/>e5-small ONNX]
    end
    E5 --> DB[(SQLite:<br/>chunk + vektor)]

    Q[So'rov] --> N[Normallash<br/>kirill→lotin]
    N --> QE[Embedding<br/>query: ...]
    QE --> D[Ma'no: kosinus<br/>barcha chunklar bilan]
    N --> L[So'z moslik<br/>IDF + stem]
    DB --> D
    D --> S[Foiz = 0.7·ma'no + 0.3·so'z]
    L --> S
    S --> T[Dedup, top-10<br/>parcha + belgilash]
```

Web va worker bitta konteynerda ishlaydi: gunicorn so'rovlarga javob beradi, `run_worker` jarayoni navbatdagi hujjatlarni indekslaydi. Navbat bazaning o'zida (`Document.status`), alohida broker yo'q.

## Texnik yondashuv

| Qaror | Tanlov | Sabab |
|---|---|---|
| Model | `multilingual-e5-small` (ONNX, 384 o'lcham) | 100 ta tilni, shu jumladan o'zbekchani biladi; kichik va CPU'da tez; ochiq (MIT) |
| Ishga tushirish | ONNX Runtime + `tokenizers`, PyTorch yo'q | Faqat inference kerak; PyTorch image'ni bir necha GB ga kattalashtirardi |
| Qidiruv | **Gibrid**: ma'no (vektor) + so'z mosligi | Vektor sinonimni topadi ("ish haqi" ↔ "maosh"), so'z qismi esa aniq atama va raqamlarni ("47-modda") ushlaydi |
| Vektor saqlash | SQLite + numpy, to'liq ko'paytirish | Bir necha ming chunk uchun bitta matritsa ko'paytmasi ~millisekund; alohida vektor baza ortiqcha murakkablik |
| Fon vazifasi | Baza asosidagi oddiy navbat | 300 sahifali kitob ~3 daqiqada indekslanadi, foydalanuvchi shu vaqtda boshqa ish qila oladi; Celery + Redis bu hajmga ortiqcha |
| Skaner PDF | Tesseract (`uzb`, `uzb_cyrl`) | Matn qatlami yo'q sahifalar uchun zaxira yo'l |
| Kirill | Indeks va so'rov **lotinga o'giriladi** | "иш ҳақи" deb yozilsa ham lotin matn topiladi va aksincha |

**Nega boshqa yo'llar tanlanmadi:**
- *pgvector / FAISS:* bir necha hujjat (bir necha ming chunk) uchun kerak emas va o'rnatishni murakkablashtiradi (alohida servis). Hajm o'sganda birinchi bo'lib shu almashtiriladi.
- *Faqat BM25 / so'z qidiruvi:* sinonimni topolmaydi, ma'no bo'yicha qidiruvning asosiy maqsadi esa aynan shu.
- *`bge-m3`:* aniqroq, lekin ~2 GB va ancha sekin; bir necha kitobdan iborat to'plam uchun e5-small yetarli.
- *Celery:* alohida broker va servislar kerak bo'lardi.

**Chunklash.** Har sahifa alohida bo'linadi, shuning uchun chunk sahifa chegarasidan o'tmaydi va sahifa raqami doim aniq. Gaplar ~120 so'zli bo'laklarga yig'iladi, qo'shni bo'laklar 1 ta gap bilan kesishadi.

**O'zbekcha matn.** Apostrof variantlari (`ʻ ʼ ‘ ’ \` ´`) bitta shaklga keltiriladi; kirill lotinga o'giriladi (`ш→sh`, `ў→o'`, `ҳ→h`, `е` so'z boshida `ye`); defis bilan bo'lingan so'zlar birlashtiriladi.

## O'xshashlik foizi

Har bir chunk uchun ikkita ko'rsatkich hisoblanadi:

```
ma'no   = kosinus(so'rov vektori, chunk vektori)         # e5 da odatda 0.75–0.88
ma'no_n = clip((ma'no - LO) / (HI - LO), 0, 1)           # LO = 0.80, HI = 0.88
so'z    = Σ idf(topilgan so'rov so'zlari) / Σ idf(barcha so'rov so'zlari)   # 0..1
score   = 0.7 · ma'no_n + 0.3 · so'z
foiz    = round(score · 100)
```

- Natijalar **aynan shu `score`** bo'yicha kamayish tartibida chiqadi va ko'rsatilgan foiz ham shu.
- **Nega kalibrlash kerak:** e5 kosinusi tor oraliqqa yig'iladi. Xom 0.84 va 0.81 foydalanuvchiga hech narsa demaydi, shuning uchun `[LO, HI]` oralig'i 0–100% ga cho'ziladi.
- **So'z mosligi:** so'zlar stem qilinadi (uzun so'zning birinchi 5 harfi: `hisoblanadi → hisob`), stop-so'zlar (`va, bilan, uchun, qanday…`) olib tashlanadi. Kam uchraydigan so'zlar (yuqori IDF) ko'proq og'irlikka ega. Shuning uchun "hisoblash" so'rovi "hisoblanadi" so'zi bor matnni ham topadi.
- Foiz ustiga sichqoncha olib borilsa, ikkala qism ko'rinadi: `ma'no: 0.839 · so'z mosligi: 68%`.

**Misol** (so'rov: *o'rtacha oylik maosh qanday hisoblanadi*, 1-natija): ma'no = 0.839, so'z = 0.68.
`ma'no_n = (0.839 − 0.80) / 0.08 = 0.49`, `score = 0.7·0.49 + 0.3·0.68 = 0.55` → **55%**.
Mavzuga aloqasiz *futbol o'yini natijasi*: ma'no = 0.832, so'z = 0 → `0.7·0.40 = 0.28` → **28%**.

**LO/HI va og'irliklar qanday tanlangan.** `scripts/eval_queries.py` bilan 11 ta so'rov (to'g'ri sahifalari qo'lda tekshirilgan) va 5 ta mavzuga aloqasiz so'rov bo'yicha bir nechta sozlama solishtirildi:

| Sozlama | Recall@10 | Birinchi natija to'g'ri | MRR | Aloqasiz so'rovlarda o'rtacha foiz |
|---|---|---|---|---|
| Faqat ma'no (so'z qismisiz), LO=0.80, HI=0.88 | 0.91 | 0.45 | 0.61 | 33% |
| Dastlabki: 0.8/0.2, LO=0.72, HI=0.90 | 1.00 | 0.73 | 0.79 | 48% |
| **Tanlangan: 0.7/0.3, LO=0.80, HI=0.88** | **1.00** | **0.73** | **0.80** | **24%** |

So'z qismi birinchi natija to'g'riligini sezilarli oshirdi (0.45 → 0.73), kalibrlash quyi chegarasini ko'tarish esa aloqasiz so'rovlar foizini tushirdi. Baholash to'plami kichik (11 so'rov), shuning uchun bu sozlama "aniq optimum" emas, ma'qul tanlov.

## Sinov natijalari

Sinov hujjati: **O'zbekiston Respublikasi Mehnat kodeksi** (rasmiy matn, kirill yozuvida, 298 sahifa, 1067 chunk; indekslash va qidiruv shu hujjatda o'lchangan). So'rovlar lotin yozuvida, hujjat esa kirillda, shuning uchun bu kirill↔lotin moslashuvini ham sinaydi. Skrinshotlar faqat shu hujjat yuklangan holatda olingan.

Natijalar `python scripts/eval_queries.py` bilan olinadi. To'g'ri sahifalar PDF'ni ochib qo'lda aniqlangan (`scripts/queries.json`).

| # | So'rov | To'g'ri sahifalar | Top-3 (sahifa — foiz) | Natija |
|---|---|---|---|---|
| 1 | o'rtacha oylik maosh qanday hisoblanadi | 142–144 | 144 — 55%, 144 — 55%, 144 — 50% | 1-o'rinda to'g'ri |
| 2 | yillik ta'til necha kun davom etadi | 122–124 | 122 — 56%, 214 — 52%, 213 — 50% | 1-o'rinda to'g'ri |
| 3 | intizomiy jazo turlari | 172–173 | 165 — 62%, **172 — 61%**, 174 — 60% | to'g'ri sahifa 2-o'rinda |
| 4 | ўртача ойлик маош қандай ҳисобланади (kirill) | 142–144 | 144 — 55%, 144 — 55%, 144 — 50% | 1-so'rov bilan bir xil |
| 5 | 47-modda (aniq atama) | 27 | 27 — 71%, 15 — 61%, 120 — 56% | 1-o'rinda to'g'ri |
| 6 | futbol o'yini natijasi (aloqasiz) | — | 176 — 28%, 175 — 27%, 177 — 26% | foizlar past, kulrang |

**1. o'rtacha oylik maosh qanday hisoblanadi.** Kodeksda "maosh" emas, "o'rtacha ish haqi" deyilgan: 144-sahifa (257-modda) o'rtacha ish haqini hisoblash tartibini tushuntiradi. Topilgan parchada "maosh" so'zi yo'q, uni ma'no qismi "ish haqi" bilan bog'laydi; "o'rtacha", "oylik" kabi so'zlar esa so'z qismida mos keladi.
![1-so'rov](assets/screenshots/q1.jpg)

**2. yillik ta'til necha kun davom etadi.** 122-sahifada 218-modda (asosiy ta'til muddati).
![2-so'rov](assets/screenshots/q2.jpg)

**3. intizomiy jazo turlari.** To'g'ri sahifa (172, 312-modda "Intizomiy jazo choralari") 2-o'rinda; 1-o'rinda intizomiy javobgarlik haqida umumiy sahifa.
![3-so'rov](assets/screenshots/q3.jpg)

**4. Kirill so'rov.** Lotin so'rov bilan aynan bir xil natija: ikkala yozuv bitta lotin shaklga keltiriladi.
![4-so'rov](assets/screenshots/q4.jpg)

**5. 47-modda.** Bunday aniq atama va raqamni so'z qismi ushlaydi; parcha "47" va "modda" birga turgan joydan ko'rsatiladi.
![5-so'rov](assets/screenshots/q5.jpg)

**6. Mavzuga aloqasiz so'rov.** Hujjatda futbol haqida hech narsa yo'q, shuning uchun foizlar past (28% va undan kam).
![6-so'rov](assets/screenshots/q6.jpg)

**Umumiy ko'rsatkichlar** (11 so'rov, Mehnat kodeksi): Recall@10 = **1.00** (hamma so'rovda to'g'ri sahifa top-10 da), birinchi natija to'g'ri = **0.73**, MRR = **0.80**. Indekslash (CPU): Mehnat kodeksi, 298 sahifa / 1067 chunk ≈ 3 daqiqa; qidiruv ≈ 0.1 soniya.

**7. Imlo xatosi.** `ortacha oylik maosh qanday xisoblanadi`: apostrofsiz `ortacha` hujjatda yo'q, shuning uchun `o'rtacha` ga tuzatiladi va foydalanuvchiga xabar ko'rsatiladi. Tuzatish bilan top-3 ning uchalasi ham to'g'ri sahifa (144); tuzatishsiz esa 144-, 188-, 160-sahifalar aralash chiqadi. (`xisoblanadi` tuzatilmaydi: bu shakl kodeks matnida bor.)
![7-so'rov](assets/screenshots/q7.jpg)

Imlo xatosi bo'lgan 3 ta so'rovda (`ortacha oylik maosh qanday xisoblanadi`, `yillik tatil necha kun davom etadi`, `xodimni ishdan bushatish tartibi`) hammasida to'g'ri sahifa top-10 da, ikkitasida birinchi o'rinda.

Zaif so'rovlar: *xodimni ishdan bo'shatish tartibi* (to'g'ri 83–98-sahifalar top-3 ga kirmadi, faqat top-10 da topildi: mavzu kodeksda ko'p joyga tarqalgan va bir nechta atama bilan yoziladi) va *ortiqcha ishlaganlik uchun qo'shimcha haq* (to'g'ri sahifa top-10 da, lekin birinchi emas).

## Cheklovlar va rivojlantirish

- **Foiz nisbiy, ehtimollik emas.** Model mavzuga aloqasiz so'rovni mutlaq ma'noda ajrata olmaydi: bitta sohadagi hujjatda har qanday so'rov 0.80–0.85 atrofida kosinus beradi. Eng yomon holat: *osh tayyorlash retsepti* so'rovi 52% oladi, chunki hujjatda "tayyorlash" so'zi bor. Har so'rovni o'z taqsimotiga nisbatan normallashtirish ham (z-skor) bunga yordam bermadi (to'g'ri so'rovlarda 3.48, aloqasiz so'rovlarda 3.36). Yaxshilash: kuchliroq model yoki cross-encoder reranker (`bge-reranker-v2-m3`) va mavzuga aloqasiz natijani chiqarmaydigan chegara.
- **Kichik model.** Uzun, murakkab gaplar va tor sohaviy atamalarda aniqlik pasayadi. Yaxshilash: `multilingual-e5-base` / `bge-m3`. O'zbek tili o'qitish ma'lumotida kam, shuning uchun o'zbekcha savol-javob juftliklarida fine-tuning ham foyda beradi.
- **Imlo tuzatish cheklangan.** Faqat hujjatda umuman uchramaydigan so'z tuzatiladi: `x`↔`h`, qo'sh harf, tushib qolgan apostrof (`tatil` → `ta'til`) va uzun so'zlarda (7+ harf) 1 harf xato. Qisqa so'zlarda (`jaza` ↔ `jazo`) va xato natijasida boshqa mavjud so'z hosil bo'lsa, tuzatilmaydi. Apostrof yozilgan so'zga tegilmaydi. Yaxshilash: tahrir masofasi va so'z chastotasiga asoslangan to'liq imlo tuzatuvchi.
- **Oddiy stem.** Uzun so'zning birinchi 5 harfi haqiqiy morfologik tahlil emas: ba'zan keraksiz so'zlarni ham moslaydi (*hisobot* ↔ *hisoblash*). Yaxshilash: o'zbekcha stemmer yoki lemmatizer.
- **Jadval, formula va ko'p ustunli sahifalarda** matn tartibi buzilishi mumkin. Yaxshilash: sahifa tuzilmasini hisobga oladigan parser.
- **OCR** sifati skaner sifatiga bog'liq va matnli sahifalarga qaraganda ancha sekin (tezligi alohida o'lchanmagan). Kirill va lotin skanerlari sinab ko'rilgan, lekin faqat toza sun'iy rasmlarda; haqiqiy past sifatli skanerda sinalmagan.
- **Baholash kichik.** 11 so'rov va bitta hujjat (kirillda yozilgan qonun). Lotin yozuvidagi kitoblarda natija farq qilishi mumkin. Yaxshilash: ko'proq hujjat va qo'lda belgilangan so'rov-sahifa juftliklari.
- **Xotira.** Model ikkita jarayonda (web va worker) yuklanadi, jami taxminan 2.4 GiB RAM. Docker image ~2.5 GB (model to'liq aniqlikda, 470 MB). Yaxshilash: kvantlangan model (~120 MB) yoki embedding'ni bitta jarayonda qilish.
- **Hajm.** Hozirgi usul (barcha vektorlarni ko'paytirish) ~100 mingdan ortiq chunkdan keyin sekinlashadi. Yaxshilash: pgvector (HNSW) yoki FAISS.
- **Dublikat tekshiruvi** faqat aynan bir xil fayl uchun (SHA-256). Biroz boshqacha tahrirdagi bir xil kitob ikki marta yuklanishi mumkin.
- **Xavfsizlik.** Kirish (login) yo'q, ilova ishonchli tarmoq uchun mo'ljallangan. Ommaviy server uchun autentifikatsiya, HTTPS va `ALLOWED_HOSTS` ni cheklash kerak. Docker'da konteyner fayllarni `umask 000` bilan yaratadi (host'da oddiy foydalanuvchi ham o'chira olishi uchun), ya'ni `db.sqlite3` va `media/` serverdagi boshqa foydalanuvchilar uchun ham yozishga ochiq; umumiy serverda konteynerni o'z foydalanuvchingiz nomidan (`user:`) ishga tushirgan ma'qul.

## Sozlamalar

Barchasi `.env` fayliga `NOM=qiymat` ko'rinishida yoziladi (`config/settings.py`). Faqat `SECRET_KEY` majburiy, qolganlari ixtiyoriy va standart qiymatga ega. `.env` ni o'zgartirgach, ilovani qayta ishga tushiring (Docker'da: `docker compose up -d`, qayta build shart emas).

| O'zgaruvchi | Standart | Ma'nosi |
|---|---|---|
| `SECRET_KEY` | — (majburiy) | Django maxfiy kaliti |
| `APP_PORT` | 8000 | Host porti |
| `DEBUG` | `False` | Django debug rejimi |
| `ALLOWED_HOSTS` | `*` | Ruxsat etilgan host nomlari (vergul bilan). Ommaviy serverda faqat o'z manzillaringizni qoldiring |
| `CSRF_TRUSTED_ORIGINS` | bo'sh | HTTPS yoki proxy (masalan nginx) orqasida ishlaganda ishonchli manbalar, vergul bilan: `https://app.example.uz` |
| `SEARCH_CHUNK_WORDS` | 120 | Chunk hajmi (so'z) |
| `SEARCH_TOP_K` | 10 | Natijalar soni |
| `SEARCH_CANDIDATES` | 200 | So'z mosligi hisoblanadigan nomzodlar soni |
| `SEARCH_SNIPPET_CHARS` | 350 | Parcha uzunligi (belgi) |
| `SEARCH_W_DENSE` / `SEARCH_W_LEX` | 0.7 / 0.3 | Ma'no va so'z qismlari og'irligi. Yig'indisi 1 bo'lsin, aks holda foiz 100% dan oshib ketishi mumkin |
| `SEARCH_CALIB_LO` / `SEARCH_CALIB_HI` | 0.80 / 0.88 | Kosinusni 0–100% ga cho'zish chegaralari (`LO` < `HI`). Boshqa hujjatlar uchun `scripts/eval_queries.py` natijasiga qarab sozlang |
| `SEARCH_MODEL_REPO` | `Xenova/multilingual-e5-small` | Hugging Face'dagi model nomi (Docker'da build paytida, Docker'siz `download_model` paytida yuklanadi) |
| `SEARCH_MODEL_DIR` | loyiha papkasidagi `models/` | Model fayllari (`model.onnx`, `tokenizer.json`) saqlanadigan papka. Docker'da `/models` (image ichida) |

## Loyiha tuzilmasi

```
├── config/                  # Django sozlamalari (bitta settings.py)
├── documents/
│   ├── models.py            # Document, Chunk
│   ├── views.py, urls.py    # sahifa va JSON endpointlar (class view'lar)
│   ├── forms.py             # PDF tekshiruvi, SHA-256
│   ├── services/
│   │   ├── text_norm.py     # apostrof, kirill→lotin, tokenlar, stem
│   │   ├── pdf_extract.py   # PyMuPDF + OCR zaxirasi
│   │   ├── chunking.py      # sahifa ichida chunklash
│   │   ├── embedder.py      # ONNX e5
│   │   ├── indexer.py       # hujjatni qayta ishlash
│   │   └── search.py        # gibrid qidiruv va foiz
│   ├── management/commands/ # run_worker, download_model
│   ├── templates/, static/  # interfeys (oddiy CSS va JS)
│   └── tests/
├── scripts/                 # eval_queries.py, queries.json
├── assets/screenshots/      # README rasmlari
├── Dockerfile, docker-compose.yml
└── manage.py, db.sqlite3, media/
```

**Testlar:** `docker compose run --rm web python manage.py test` (120 ta: matn normalizatsiyasi, chunking, embedder, indekslash, qidiruv, imlo tuzatish, view'lar, OCR, baholash skripti).

**Baholash:** `docker compose exec web python scripts/eval_queries.py --top 3` — `scripts/queries.json` dagi so'rovlarni ishga tushirib, natijani jadval, Recall@10 va MRR ko'rinishida chiqaradi. To'g'ri sahifalar Mehnat kodeksi nusxasiga mos; boshqa hujjat uchun `queries.json` ni o'zgartiring.
