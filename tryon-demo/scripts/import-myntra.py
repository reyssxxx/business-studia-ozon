# Импорт реальных фото одежды из каталога Myntra в каталог демо.
#   python3 scripts/import-myntra.py <папка с links.json и meta.json>
# Скачивает фото, делает копии для карточки и для нейросети, пишет src/data/catalog.extra.ts.
import json, random, re, sys, io, urllib.request, hashlib
from pathlib import Path
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

SRC = Path(sys.argv[1])
ROOT = Path(__file__).resolve().parent.parent
OUT_IMG = ROOT / "src/assets/garments"
links = json.load(open(SRC / "links.json"))
meta = [r for r in json.load(open(SRC / "meta.json")) if str(r["id"]) in links]

# (articleType, gender Myntra, сколько, usage-фильтр или None)
PLAN = [
    ("Tshirts", "Men", 10, None), ("Shirts", "Men", 9, None), ("Sweatshirts", "Men", 5, None), ("Jackets", "Men", 6, None),
    ("Sweaters", "Men", 5, None), ("Jeans", "Men", 6, None), ("Trousers", "Men", 6, None), ("Shorts", "Men", 4, None),
    ("Track Pants", "Men", 4, None), ("Casual Shoes", "Men", 6, None), ("Sports Shoes", "Men", 5, None), ("Formal Shoes", "Men", 4, None),
    ("Sandals", "Men", 3, None), ("Caps", "Men", 4, None), ("Backpacks", "Unisex", 5, None),
    ("Tops", "Women", 8, None), ("Tshirts", "Women", 6, None), ("Shirts", "Women", 3, None), ("Dresses", "Women", 10, None),
    ("Skirts", "Women", 6, None), ("Jeans", "Women", 5, None), ("Trousers", "Women", 4, None), ("Leggings", "Women", 4, None),
    ("Capris", "Women", 2, None), ("Sweaters", "Women", 3, None), ("Jackets", "Women", 3, None), ("Sweatshirts", "Women", 2, None),
    ("Heels", "Women", 5, None), ("Flats", "Women", 5, None), ("Casual Shoes", "Women", 3, None), ("Sports Shoes", "Women", 3, None),
    ("Handbags", "Women", 8, None),
]

# тип → (русское название, слот, категория примерки, сезоны, размеры, материал)
CL = ["XS", "S", "M", "L", "XL", "XXL"]; SH = ["37", "38", "39", "40", "41", "42", "43", "44"]; ONE = ["One size"]
ALL = ["summer", "mid", "winter"]
TYPES = {
    "Tshirts": ("Футболка", "top", "tops", ["summer", "mid"], CL, "Хлопок 100%"),
    "Shirts": ("Рубашка", "top", "tops", ["summer", "mid"], CL, "Хлопок 100%"),
    "Sweatshirts": ("Свитшот", "top", "tops", ["mid", "winter"], CL, "Хлопок 80%, полиэстер 20%"),
    "Sweaters": ("Свитер", "top", "tops", ["mid", "winter"], CL, "Акрил 70%, шерсть 30%"),
    "Tops": ("Топ", "top", "tops", ["summer", "mid"], CL, "Вискоза 100%"),
    "Jackets": ("Куртка", "outer", "tops", ["mid", "winter"], CL, "Полиэстер 100%"),
    "Jeans": ("Джинсы", "bottom", "bottoms", ALL, CL, "Хлопок 98%, эластан 2%"),
    "Trousers": ("Брюки", "bottom", "bottoms", ALL, CL, "Хлопок 65%, полиэстер 35%"),
    "Shorts": ("Шорты", "bottom", "bottoms", ["summer"], CL, "Хлопок 100%"),
    "Track Pants": ("Спортивные брюки", "bottom", "bottoms", ALL, CL, "Хлопок 70%, полиэстер 30%"),
    "Skirts": ("Юбка", "bottom", "bottoms", ["summer", "mid"], CL, "Вискоза 100%"),
    "Leggings": ("Леггинсы", "bottom", "bottoms", ["mid", "winter"], CL, "Хлопок 90%, эластан 10%"),
    "Capris": ("Бриджи", "bottom", "bottoms", ["summer", "mid"], CL, "Хлопок 97%, эластан 3%"),
    "Dresses": ("Платье", "dress", "one-pieces", ["summer", "mid"], CL, "Вискоза 100%"),
    "Casual Shoes": ("Кеды", "shoes", None, ALL, SH, "Текстиль, резина"),
    "Sports Shoes": ("Кроссовки", "shoes", None, ALL, SH, "Сетка, резина"),
    "Formal Shoes": ("Туфли классические", "shoes", None, ALL, SH, "Натуральная кожа"),
    "Heels": ("Туфли на каблуке", "shoes", None, ALL, SH, "Искусственная кожа"),
    "Flats": ("Балетки", "shoes", None, ["summer", "mid"], SH, "Искусственная кожа"),
    "Sandals": ("Сандалии", "shoes", None, ["summer", "mid"], SH, "Искусственная кожа"),
    "Backpacks": ("Рюкзак", "bag", None, ALL, ONE, "Полиэстер"),
    "Handbags": ("Сумка", "bag", None, ALL, ONE, "Искусственная кожа"),
    "Caps": ("Кепка", "hat", None, ["summer", "mid"], ONE, "Хлопок 100%"),
}
EN = {"Tshirts": "t-shirt", "Shirts": "shirt", "Sweatshirts": "sweatshirt", "Sweaters": "sweater", "Tops": "top", "Jackets": "jacket", "Jeans": "jeans", "Trousers": "trousers",
      "Shorts": "shorts", "Track Pants": "track pants", "Skirts": "skirt", "Leggings": "leggings", "Capris": "capri pants", "Dresses": "dress", "Casual Shoes": "casual sneakers",
      "Sports Shoes": "running shoes", "Formal Shoes": "formal leather shoes", "Heels": "high heel shoes", "Flats": "ballet flats", "Sandals": "sandals", "Backpacks": "backpack",
      "Handbags": "handbag", "Caps": "cap"}
NEUTRAL, EARTH, ACCENT = "neutral", "earth", "accent"
COLORS = {  # Myntra → (русский, hex, тон, английский)
    "Black": ("Чёрный", "#1b1b1b", NEUTRAL, "black"), "White": ("Белый", "#f4f4f4", NEUTRAL, "white"), "Off White": ("Молочный", "#f1ead8", NEUTRAL, "off-white"),
    "Cream": ("Кремовый", "#efe3c2", NEUTRAL, "cream"), "Grey": ("Серый", "#9a9a9a", NEUTRAL, "grey"), "Grey Melange": ("Серый меланж", "#b3b3b3", NEUTRAL, "heather grey"),
    "Charcoal": ("Графитовый", "#444444", NEUTRAL, "charcoal"), "Navy Blue": ("Тёмно-синий", "#25304d", NEUTRAL, "navy blue"), "Silver": ("Серебристый", "#c9c9cf", NEUTRAL, "silver"),
    "Steel": ("Стальной", "#7d8a96", NEUTRAL, "steel grey"), "Beige": ("Бежевый", "#d7c3a1", EARTH, "beige"), "Brown": ("Коричневый", "#6e4b32", EARTH, "brown"),
    "Tan": ("Светло-коричневый", "#b98a5b", EARTH, "tan"), "Khaki": ("Хаки", "#8b8a57", EARTH, "khaki"), "Olive": ("Оливковый", "#6b7040", EARTH, "olive"),
    "Mustard": ("Горчичный", "#c9a227", EARTH, "mustard"), "Coffee Brown": ("Кофейный", "#4b3426", EARTH, "coffee brown"), "Taupe": ("Серо-коричневый", "#8b7d73", EARTH, "taupe"),
    "Rust": ("Терракотовый", "#a4512f", EARTH, "rust"), "Maroon": ("Бордовый", "#6d1f2f", EARTH, "maroon"), "Burgundy": ("Бордовый", "#6d1f2f", EARTH, "burgundy"),
    "Nude": ("Телесный", "#e0bfa6", EARTH, "nude"), "Blue": ("Синий", "#2456d6", ACCENT, "blue"), "Red": ("Красный", "#c8282d", ACCENT, "red"), "Green": ("Зелёный", "#2e8b57", ACCENT, "green"),
    "Pink": ("Розовый", "#e88aa6", ACCENT, "pink"), "Purple": ("Фиолетовый", "#6b3fa0", ACCENT, "purple"), "Orange": ("Оранжевый", "#ef7d22", ACCENT, "orange"),
    "Yellow": ("Жёлтый", "#f2cc2e", ACCENT, "yellow"), "Turquoise Blue": ("Бирюзовый", "#2bb3b1", ACCENT, "turquoise"), "Teal": ("Сине-зелёный", "#1f7a7a", ACCENT, "teal"),
    "Lavender": ("Лавандовый", "#b8a6d9", ACCENT, "lavender"), "Peach": ("Персиковый", "#f4b894", ACCENT, "peach"), "Magenta": ("Малиновый", "#b0206f", ACCENT, "magenta"),
    "Lime Green": ("Салатовый", "#9acd32", ACCENT, "lime green"), "Sea Green": ("Морская волна", "#3aa57f", ACCENT, "sea green"), "Rose": ("Пыльная роза", "#d78b9b", ACCENT, "rose"),
    "Multi": ("Разноцветный", "#a58dbf", ACCENT, "multicolor"), "Gold": ("Золотой", "#c9a24b", ACCENT, "gold"),
}
BAD = re.compile(r"\b(kids?|boys?|girls?|infant|set|pack|combo|pair|bikini|swim|innerwear|bra)\b", re.I)

def brand_of(name):
    m = re.split(r"\b(Men|Women|Unisex|Boys|Girls)\b", name)[0].strip()
    return m or "Ozon Fashion"
def quals(name):
    n, ru, en = name.lower(), [], []
    for pat, r, e in [(r"stripe", "в полоску", "striped"), (r"check|plaid", "в клетку", "checked"), (r"print|graphic", "с принтом", "printed"), (r"floral", "в цветочек", "floral"),
                      (r"slim", "slim", "slim fit"), (r"skinny", "узкие", "skinny"), (r"solid", "однотонная", "plain"), (r"denim", "джинсовая", "denim"), (r"polo", "поло", "polo"),
                      (r"hood", "с капюшоном", "hooded"), (r"zip", "на молнии", "zip-up"), (r"leather", "кожаная", "leather")]:
        if re.search(pat, n) and len(ru) < 1: ru.append(r); en.append(e)
    return ru, en
def h(s, mod): return int(hashlib.md5(s.encode()).hexdigest(), 16) % mod

def styles_of(t, usage, name, tone, gender):
    n = name.lower(); formal = usage == "Formal"; sport = usage == "Sports"; dark = tone == NEUTRAL; printed = bool(re.search("print|graphic", n))
    if t == "Tshirts": s = ["casual", "street"] + (["sport"] if sport else []) + (["minimal", "smart"] if (dark and not printed) else []) + (["outdoor"] if sport else [])
    elif t == "Shirts": s = ["formal", "smart", "minimal", "preppy"] if formal else ["casual", "smart", "preppy"] + (["outdoor"] if re.search("check|plaid", n) else [])
    elif t == "Sweatshirts": s = ["casual", "street", "sport"] + (["preppy", "minimal"] if dark else [])
    elif t == "Sweaters": s = ["casual", "smart", "preppy"] + (["minimal"] if dark else [])
    elif t == "Tops": s = ["casual", "romantic"] + (["smart", "minimal"] if dark else [])
    elif t == "Jackets": s = ["sport", "street", "outdoor"] if sport else ["casual", "street", "outdoor"]
    elif t == "Jeans": s = ["casual", "street", "smart"] + (["preppy", "minimal"] if dark else [])
    elif t == "Trousers": s = ["formal", "smart", "minimal", "preppy"] if formal else ["smart", "casual", "preppy"]
    elif t == "Shorts": s = ["casual", "street", "outdoor"]
    elif t == "Track Pants": s = ["sport", "street", "casual", "outdoor"]
    elif t == "Skirts": s = ["formal", "smart", "minimal"] if formal else ["casual", "romantic", "smart", "preppy"]
    elif t == "Leggings": s = ["sport", "outdoor", "casual"]
    elif t == "Capris": s = ["casual", "smart"]
    elif t == "Dresses": s = ["formal", "smart", "minimal"] if formal else ["casual", "romantic", "smart"] + (["minimal"] if dark else [])
    elif t == "Casual Shoes": s = ["casual", "street", "preppy"] + (["smart", "minimal"] if dark else [])
    elif t == "Sports Shoes": s = ["sport", "street", "outdoor"]
    elif t == "Formal Shoes": s = ["formal", "smart", "preppy"]
    elif t == "Heels": s = ["formal", "smart", "romantic"]
    elif t == "Flats": s = ["casual", "smart", "romantic", "minimal"]
    elif t == "Sandals": s = ["casual", "street", "outdoor", "minimal"]
    elif t == "Backpacks": s = ["casual", "street", "sport", "outdoor"]
    elif t == "Handbags": s = ["formal", "smart", "minimal", "romantic", "casual"] if (formal or tone == NEUTRAL) else ["casual", "romantic", "smart"]
    elif t == "Caps": s = ["street", "sport", "outdoor", "casual"]
    return list(dict.fromkeys(s))

PRICE = {"Tshirts": (990, 2490), "Shirts": (1790, 3990), "Sweatshirts": (2490, 4490), "Sweaters": (2490, 4990), "Tops": (990, 2490), "Jackets": (3990, 8990), "Jeans": (2490, 5490),
         "Trousers": (2290, 4990), "Shorts": (1490, 2990), "Track Pants": (1990, 3990), "Skirts": (1490, 3490), "Leggings": (1190, 2490), "Capris": (1490, 2990), "Dresses": (1990, 5490),
         "Casual Shoes": (2990, 6990), "Sports Shoes": (3990, 8990), "Formal Shoes": (4490, 8990), "Heels": (2990, 5990), "Flats": (1990, 3990), "Sandals": (1990, 3990),
         "Backpacks": (1490, 3990), "Handbags": (1990, 5990), "Caps": (790, 1890)}

random.seed(11)
chosen, seen = [], set()
for t, g, n, usage in PLAN:
    pool = [r for r in meta if r["articleType"] == t and r["gender"] == g and r["usage"] not in ("Ethnic", "Party") and r["baseColour"] in COLORS and not BAD.search(r["productDisplayName"])]
    if usage: pool = [r for r in pool if r["usage"] == usage]
    random.shuffle(pool); got = 0; used = set()
    for r in pool:
        k = (brand_of(r["productDisplayName"]), r["baseColour"])
        if k in used or r["id"] in seen: continue
        used.add(k); seen.add(r["id"]); chosen.append(r); got += 1
        if got >= n: break
print("выбрано", len(chosen))

def work(r):
    iid = f"x{r['id']}"
    try:
        b = urllib.request.urlopen(urllib.request.Request(links[str(r["id"])], headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        im = Image.open(io.BytesIO(b)).convert("RGB"); w, hh = im.size
        full = im.resize((640, round(640 * hh / w)), Image.LANCZOS); full.save(OUT_IMG / f"{iid}.jpg", quality=84, optimize=True)
        slot = TYPES[r["articleType"]][1]
        if slot in ("top", "outer"):  # на фото человек: для нейросети оставляем корпус без лица и ног
            top, bot = 0.2, (0.8 if slot == "outer" else 0.72)
            g_ = im.crop((0, int(hh * top), w, int(hh * bot))); g_ = g_.resize((640, round(640 * g_.size[1] / g_.size[0])), Image.LANCZOS)
            g_.save(OUT_IMG / f"{iid}-g.jpg", quality=84, optimize=True)
        return iid, True
    except Exception as e:
        print("не скачалось", r["id"], e); return iid, False
with ThreadPoolExecutor(6) as ex: ok = dict(ex.map(work, chosen))

lines = []
for r in chosen:
    iid = f"x{r['id']}"
    if not ok[iid]: continue
    t = r["articleType"]; ru_t, slot, cat, seasons, sizes, mat = TYPES[t]
    cru, hexc, tone, cen = COLORS[r["baseColour"]]
    qru, qen = quals(r["productDisplayName"])
    title = " ".join([ru_t] + qru).replace("Футболка поло", "Футболка-поло")
    brand = brand_of(r["productDisplayName"])
    lo, hi = PRICE[t]; price = int(round((lo + (hi - lo) * h(iid, 100) / 100) / 10) * 10 - 10)
    old = int(round(price * 1.25 / 10) * 10 - 10) if h(iid + "o", 100) < 35 else None
    rating = round(4.3 + h(iid + "r", 60) / 100, 1); reviews = 40 + h(iid + "v", 2800)
    gender = {"Men": "m", "Women": "f"}.get(r["gender"])
    seas = seasons
    st = styles_of(t, r["usage"], r["productDisplayName"], tone, r["gender"])
    d = {"id": iid, "en": " ".join(filter(None, [cen] + qen + [EN[t]])), "title": title, "brand": brand, "price": price, "rating": rating, "reviews": reviews, "tryOn": cat, "slot": slot,
         "seasons": seas, "styles": st, "tone": tone, "hex": hexc, "sizes": "§" + ("CLOTHES" if sizes is CL else "SHOES" if sizes is SH else "ONE"), "fit": "oversize" if t in ("Sweatshirts",) else "regular", "color": cru, "material": mat}
    if old: d["oldPrice"] = old
    if gender: d["gender"] = gender
    if slot in ("top", "outer"): d["garment"] = "§g"
    lines.append(d)

def ts(v):
    if isinstance(v, str) and v.startswith("§"): return {"§CLOTHES": "CLOTHES", "§SHOES": "SHOES", "§ONE": "ONE", "§g": "G"}[v]
    return json.dumps(v, ensure_ascii=False)
body = ",\n".join("  { " + ", ".join(f"{k}: {ts(v)}" for k, v in d.items()) + " }" for d in lines)
(ROOT / "src/data/catalog.extra.ts").write_text(f"""// Сгенерировано scripts/import-myntra.py: реальные фото товаров каталога Myntra (датасеты на Hugging Face).
// Бренды и названия из исходных карточек, цены и отзывы синтетические. Руками не править: пересоздаётся скриптом.
import type {{ Item }} from "./catalog";

const CLOTHES = ["XS", "S", "M", "L", "XL", "XXL"];
const SHOES = ["37", "38", "39", "40", "41", "42", "43", "44"];
const ONE = ["One size"];
/** отдельное фото для нейросети (корпус без лица): подставляется в catalog.ts */
const G = "g";

export type ExtraItem = Omit<Item, "image" | "garment"> & {{ garment?: "g" }};
export const EXTRA: ExtraItem[] = [
{body},
];
""")
print("записано", len(lines))
