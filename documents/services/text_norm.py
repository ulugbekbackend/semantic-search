"""O'zbekcha matnni normallashtirish: apostrof, kirill→lotin, tokenlar va stem."""
import re
import unicodedata

# Bu belgilarning hammasi o', g' va ta'lim kabi so'zlardagi apostrof o'rnida ishlatiladi.
APOSTROPHES = "ʻʼ‘’`´′ʹ"
_APOSTROPHE_TABLE = {ord(char): "'" for char in APOSTROPHES}

STEM_LENGTH = 5

# Ma'noni topishga yordam bermaydigan juda keng tarqalgan so'zlar.
STOP_WORDS = {
    "va", "bilan", "uchun", "bu", "shu", "u", "qanday", "nima", "qaysi", "ham",
    "esa", "yoki", "lekin", "ammo", "deb", "bir", "har", "o'z", "kabi", "emas",
    "edi", "bo'lib", "bo'lsa", "bo'ladi", "bor", "yo'q", "da", "ga", "dan", "ni", "ning",
}

# O'zbek kirillidan lotinga (kichik harflar).
_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "s", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "'", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}
_CYRILLIC_RE = re.compile("[а-яёўқғҳА-ЯЁЎҚҒҲ]")
_VOWELS = set("аеёиоуэюяўАЕЁИОУЭЮЯЎaeiouAEIOU")
_TOKEN_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)*")


def normalize_apostrophes(text):
    """Apostrofning barcha ko'rinishlarini oddiy ' ga almashtiradi."""
    return text.translate(_APOSTROPHE_TABLE)


def has_cyrillic(text):
    return _CYRILLIC_RE.search(text) is not None


def _convert_letter(text, index):
    """Bitta kirill harfining lotin shakli; bosh harf saqlanadi."""
    char = text[index]
    lower = char.lower()
    if lower == "е":
        # "е" so'z boshida yoki unlidan keyin "ye" bo'ladi: "ейиш" -> "yeyish"
        previous = text[index - 1] if index > 0 else " "
        latin = "ye" if (not previous.isalpha() or previous in _VOWELS) else "e"
    else:
        latin = _CYR_TO_LAT[lower]
    return latin.capitalize() if char != lower and latin else latin


def cyr_to_lat(text):
    """Kirill harflarini lotinga o'giradi. Kirillsiz matn o'zgarmaydi."""
    if not has_cyrillic(text):
        return text
    result = []
    for index, char in enumerate(text):
        if char.lower() in _CYR_TO_LAT:
            result.append(_convert_letter(text, index))
        else:
            result.append(char)
    return "".join(result)


def normalize_for_index(text):
    """So'z bo'yicha moslik uchun shakl: NFC, bitta apostrof, lotin, kichik harf, bitta bo'shliq."""
    text = unicodedata.normalize("NFC", text)
    text = cyr_to_lat(normalize_apostrophes(text))
    return " ".join(text.lower().split())


def tokenize(text):
    """Matndagi so'z va raqamlar, stop-so'zlarsiz (so'z ichidagi apostrof saqlanadi)."""
    tokens = _TOKEN_RE.findall(normalize_for_index(text))
    return [token for token in tokens if token not in STOP_WORDS]


def stem(token):
    """O'zbekcha qo'shimchalar uchun oddiy stem: uzun so'zning birinchi 5 harfi (hisoblanadi -> hisob)."""
    return token[:STEM_LENGTH] if len(token) >= STEM_LENGTH else token
