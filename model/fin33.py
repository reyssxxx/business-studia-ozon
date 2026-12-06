"""Финмодель ДЗ 3.3: примерка и «Собрать образ» в приложении Ozon.
Прирост операционной прибыли Ozon до налога за первые 12 месяцев с начала работ, три сценария.
Один набор допущений -> (1) расчёт в Python, (2) Excel с формулами. Запуск: python3 model/fin33.py
"""
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

SC = ["Пессимистичный", "Основной", "Оптимистичный"]
CONF = "Подтверждено нашей проверкой"
EXT = "Внешний источник"
NOT = "Не подтверждено"
MEAS = "Замер на MVP"

# Раскатка по месяцам: доля покупателей в охвате, у которых есть функция (по плану внедрения)
RAMP = [0, 0, 0.1, 0.1, 0.5, 0.5, 1, 1, 1, 1, 1, 1]
RAMP_NOTE = ("Мес. 1–2 подготовка (функции нет), 3–4 пилот на 10% аудитории, "
             "5–6 A/B-тест на 50%, 7–12 вся аудитория")

# key, название, ед., (песс, осн, опт), формат, основание, статус, как проверим
P = [
    ("SEC", "1. Охват"),
    ("gmv", "Оборот fashion на Ozon", "₽/мес.", (40e9, 40e9, 40e9), "#,##0",
     "Оценка: ≈31,6 млрд ₽/мес. в начале 2026 (businessmens.ru), рост заказов fashion ×1,5 г/г в III кв. 2026 (Ozon). "
     "Сверка: ≈8% оборота Ozon (1,56 трлн ₽ за III кв. 2026)", EXT, "Выгрузка Ozon по категориям"),
    ("scope", "Доля оборота в категориях с примеркой", "доля", (0.5, 0.5, 0.5), "0%",
     "Верхняя одежда, платья, верх и низ; без белья, детского, украшений и аксессуаров", NOT, "Выгрузка Ozon по категориям"),
    ("price", "Средняя цена вещи в охвате", "₽", (2500, 2500, 2500), "#,##0",
     "Средний чек онлайн-fashion >3 000 ₽ (FCG 2025) при ≈1,6 вещи в заказе (Elara); в охвате много верхней одежды", EXT, "Выгрузка Ozon"),
    ("SEC", "2. Использование"),
    ("adopt", "Доля покупок в охвате, где пользовались примеркой", "доля", (0.03, 0.08, 0.15), "0.0%",
     "16 из 20 в нашей проверке готовы пользоваться; намерение переходит в действие у 10–20%, отсюда ≈8%. "
     "Регулярно пользуются VTO 1,4% взрослых (eMarketer 2025). Авито: 200 тыс. человек на тесте", CONF + " + " + EXT,
     "Пилот: доля покупок после примерки"),
    ("SEC", "3. Рост продаж (главный рычаг 1)"),
    ("uplift", "Рост покупок у примерявших, отн.", "доля", (0.08, 0.17, 0.30), "0%",
     "Основной = A/B спортивного ритейлера: 3,5% → 4,1% (+17%, Winty 2025); обзор WJAETS 2025: +20–25%; "
     "DRESSX: +50% (вендор, люкс), поэтому оптимистичный 30%; пессимистичный вдвое ниже A/B", EXT, "A/B-тест: заказы на пользователя"),
    ("incr", "Доля прироста, которая действительно новая", "доля", (0.7, 0.8, 0.9), "0%",
     "Поправка на самоотбор (примеряют те, кто и так ближе к покупке) и каннибализацию", NOT, "A/B-тест, расчёт на всех назначенных (ITT)"),
    ("SEC", "4. Кросс-сел «Собрать образ» (главный рычаг 2)"),
    ("look", "Доля примерявших, кто открыл «Собрать образ»", "доля", (0.2, 0.35, 0.5), "0%",
     "10 из 20 в нашей проверке собрали образ сами; 14 из 20 хотят готовые образы", CONF, "Пилот: событие открытия образа"),
    ("add", "Доля собравших образ, кто купил доп. вещь", "доля", (0.15, 0.25, 0.35), "0%",
     "FindMine A/B: +2% к чеку (нижняя граница); вендоры «complete the look» +15–25% к чеку. "
     "В проверке часть отказалась от доп. вещи, потому что похожая уже есть", EXT, "A/B-тест: корзина с доп. вещью"),
    ("items", "Доп. вещей на одну такую покупку", "шт.", (1.2, 1.3, 1.5), "0.0",
     "Обычно добавляют одну вещь, иногда обувь и аксессуар", NOT, "Пилот: состав корзины"),
    ("xincr", "Доля доп. вещей, которые действительно новые", "доля", (0.6, 0.7, 0.8), "0%",
     "Часть вещей купили бы и без образа", NOT, "A/B-тест"),
    ("xprice", "Средняя цена доп. вещи", "₽", (1500, 1500, 1500), "#,##0",
     "Доп. вещи дешевле основной: футболки, аксессуары, базовые вещи", NOT, "Пилот: состав корзины"),
    ("SEC", "5. Возвраты (вторичный эффект)"),
    ("buyout", "Доля выкупа fashion без примерки", "доля", (0.65, 0.65, 0.65), "0%",
     "Возвраты онлайн-одежды 30–45% (Shift, «Коммерсантъ», 24.07.2025)", EXT, "Выгрузка Ozon"),
    ("sizesh", "Доля возвратов из-за размера", "доля", (0.5, 0.5, 0.5), "0%",
     "Размер главная причина возвратов (Shift); 53% называют посадку главным барьером (Авито, 2026)", EXT, "Выгрузка причин возвратов"),
    ("sizecut", "Снижение размерных возвратов у примерявших", "доля", (0.03, 0.07, 0.12), "0%",
     "Авито: −3% возвратов (данные компании, 30.11.2026); Zalando −4%; True Fit −9,8%; Fittingbox −15% (вендор)", EXT,
     "A/B-тест: возвраты по причине «размер»"),
    ("SEC", "6. Экономика Ozon на одну вещь"),
    ("take", "Вознаграждение Ozon от цены вещи", "доля", (0.45, 0.45, 0.45), "0%",
     "С 6.04.2026 одежда FBO 43–48%, обувь >1 500 ₽ 50%; с 28.08.2026 до 52% (SelSup, Точка Банк). Берём 45% из-за дешёвых товаров", EXT,
     "Тарифы Ozon"),
    ("vcost", "Затраты Ozon на 1 доставленную новую вещь", "₽", (150, 100, 60), "#,##0",
     "Последняя миля, ПВЗ, эквайринг ≈1,5% сверх логистики, которую платит продавец", NOT, "Расчёт финансов Ozon"),
    ("rcost", "Затраты Ozon на 1 возврат", "₽", (80, 50, 30), "#,##0",
     "Основную обратную логистику платит продавец; остаётся обработка в ПВЗ", NOT, "Расчёт финансов Ozon"),
    ("SEC", "7. Генерации"),
    ("imgs", "Картинок за одну сессию примерки", "шт.", (4, 3, 2), "0",
     "Авито: в среднем 14 примеренных вещей на человека за тест; в нашем демо 2–4 картинки за сессию", MEAS + " + " + EXT,
     "Пилот: генерации на сессию"),
    ("sbuy", "Доля сессий примерки, которые заканчиваются покупкой", "доля", (0.10, 0.15, 0.20), "0%",
     "Каждая 7–10-я сессия; на неё ложатся картинки и тех, кто не купил", NOT, "Пилот"),
    ("cache", "Доля показов из готовых картинок «на модели» без новой генерации", "доля", (0, 0.3, 0.5), "0%",
     "Аватары типовых фигур можно сгенерировать заранее; своё фото всегда новая генерация", NOT, "Пилот: доля аватаров"),
    ("gprice", "Стоимость одной генерации", "₽", (1.0, 0.5, 0.25), "0.00",
     "Открытая модель примерки (CatVTON, IDM-VTON; так сделал Авито) на своих GPU. CatVTON ≈9 с на A100, на H100 с оптимизацией 3–5 с. "
     "Аренда H100 в РФ от 242–400 ₽/ч (GPU Индекс), своя карта ≈180 ₽/ч с амортизацией за 3 года. "
     "4 с × 300 ₽/ч / 3600 / загрузка 50% ≈ 0,7 ₽; песс. 1 ₽ (аренда, медленнее), осн. 0,5 ₽ (своё железо), опт. 0,25 ₽ (своё железо, загрузка 70–80%). "
     "Для сравнения: готовый API Gemini на MVP ≈$0,04 = 3,3 ₽", MEAS + " + " + EXT, "Нагрузочный тест на своём GPU в пилоте"),
    ("SEC", "8. Постоянные затраты за 12 месяцев"),
    ("dev", "Разработка до запуска: 9 чел. × 4 мес. × 720 тыс. ₽", "₽", (25.92e6,) * 3, "#,##0",
     "ML ×2, backend ×2, мобильная ×2, дизайн, продукт, QA; 720 тыс. ₽ полная стоимость человека в месяц (Хабр Карьера + налоги)", EXT,
     "Оценка ИТ Ozon"),
    ("sup", "Сопровождение: 5 чел. × 10 мес. × 720 тыс. ₽", "₽", (36e6,) * 3, "#,##0",
     "ML, backend, QA генераций, аналитик, продукт", NOT, "Оценка ИТ Ozon"),
    ("cat", "Разметка каталога: стиль, повод, сочетаемость", "₽", (10e6,) * 3, "#,##0",
     "2 контент-менеджера × 10 мес. × 400 тыс. ₽ + разметка нейросетью ≈1 ₽ за SKU", NOT, "Оценка контент-команды"),
    ("infra", "Хранение, CDN, мониторинг", "₽", (10e6,) * 3, "#,##0", "≈1 млн ₽/мес. × 10 мес.", NOT, "Оценка ИТ Ozon"),
    ("promo", "Продвижение запуска", "₽", (10e6,) * 3, "#,##0", "Баннеры, пуши, блогеры", NOT, "Бюджет маркетинга"),
    ("legal", "Юр. проверка работы с фото", "₽", (2e6,) * 3, "#,##0", "Персональные данные, согласия, хранение фото", NOT, "Юристы Ozon"),
    ("compl", "Жалобы: доля покупок после примерки", "доля", (0.005,) * 3, "0.0%", "«Выглядело иначе», ошибка размера", NOT, "Пилот"),
    ("ccost", "Стоимость разбора одной жалобы", "₽", (150,) * 3, "#,##0", "Время поддержки", NOT, "Поддержка Ozon"),
]
INPUTS = [p for p in P if p[0] != "SEC"]
KEYS = [p[0] for p in INPUTS]


def calc(v):
    """v: dict key->value для одного сценария. Возвращает dict показателей за 12 месяцев."""
    r = {}
    r["ramp"] = sum(RAMP) / 12
    r["base"] = v["gmv"] * v["scope"] / v["price"]                 # покупок (вещей) в охвате в месяц
    r["tryon"] = r["base"] * v["adopt"] * sum(RAMP)                  # покупок после примерки за 12 мес.
    # рост продаж
    r["n_new"] = r["tryon"] * v["uplift"] * v["incr"]
    r["n_new_b"] = r["n_new"] * v["buyout"]
    r["gmv_new"] = r["n_new_b"] * v["price"]
    r["c_new"] = r["gmv_new"] * v["take"] - r["n_new_b"] * v["vcost"] - (r["n_new"] - r["n_new_b"]) * v["rcost"]
    # кросс-сел
    r["n_x"] = r["tryon"] * v["look"] * v["add"] * v["items"] * v["xincr"]
    r["n_x_b"] = r["n_x"] * v["buyout"]
    r["gmv_x"] = r["n_x_b"] * v["xprice"]
    r["c_x"] = r["gmv_x"] * v["take"] - r["n_x_b"] * v["vcost"] - (r["n_x"] - r["n_x_b"]) * v["rcost"]
    # возвраты
    r["saved"] = r["tryon"] * (1 - v["buyout"]) * v["sizesh"] * v["sizecut"]
    r["gmv_r"] = r["saved"] * v["price"]
    r["c_r"] = r["gmv_r"] * v["take"] + r["saved"] * v["rcost"]
    r["contrib"] = r["c_new"] + r["c_x"] + r["c_r"]
    r["gmv_all"] = r["gmv_new"] + r["gmv_x"] + r["gmv_r"]
    # генерации
    r["gens"] = r["tryon"] * v["imgs"] / v["sbuy"] * (1 - v["cache"])
    r["c_gen"] = r["gens"] * v["gprice"]
    r["c_compl"] = r["tryon"] * v["compl"] * v["ccost"]
    r["c_fixed"] = v["dev"] + v["sup"] + v["cat"] + v["infra"] + v["promo"] + v["legal"]
    r["costs"] = r["c_gen"] + r["c_compl"] + r["c_fixed"]
    r["profit"] = r["contrib"] - r["costs"]
    # точки безубыточности (прибыль линейна по adopt и по uplift)
    per_adopt = (r["contrib"] - r["c_gen"] - r["c_compl"]) / v["adopt"]
    r["be_adopt"] = r["c_fixed"] / per_adopt if per_adopt > 0 else float("nan")
    r["be_gprice"] = (r["contrib"] - r["c_compl"] - r["c_fixed"]) / r["gens"] if r["gens"] else float("nan")
    return r


def scen(i):
    return {p[0]: p[3][i] for p in INPUTS}


def sensitivity():
    """Основной сценарий: меняем одно допущение на значение пессимистичного и оптимистичного."""
    b = scen(1)
    base = calc(b)["profit"]
    out = []
    for p in INPUTS:
        lo, hi = p[3][0], p[3][2]
        if lo == hi:
            continue
        a = calc({**b, p[0]: lo})["profit"] - base
        c = calc({**b, p[0]: hi})["profit"] - base
        out.append((p[1], lo, hi, a, c, p[4]))
    out.sort(key=lambda x: -max(abs(x[3]), abs(x[4])))
    return base, out


# ---------------- Excel ----------------
B = Font(bold=True)
BL = Font(color="1F4FD8")
H = PatternFill("solid", fgColor="EDEDED")
ACC = PatternFill("solid", fgColor="FFE3D6")
WR = Alignment(wrap_text=True, vertical="top")
thin = Border(bottom=Side(style="thin", color="DDDDDD"))
COLS = "CDE"


def build(path):
    wb = Workbook()
    # ---- Допущения ----
    wa = wb.active
    wa.title = "Допущения"
    wa["A1"] = "Допущения финмодели: значение, источник, статус и как проверим"
    wa["A1"].font = Font(bold=True, size=13)
    wa["A2"] = ("Синие числа можно менять, весь расчёт пересчитается. Статусы: «Подтверждено нашей проверкой» (20 человек, демо), "
                "«Замер на MVP», «Внешний источник», «Не подтверждено» (проверим в пилоте и A/B-тесте).")
    hdr = ["Допущение", "Ед.", *SC, "Основание и источник", "Статус", "Как проверим"]
    for j, h in enumerate(hdr):
        c = wa.cell(4, 1 + j, h); c.font = B; c.fill = H; c.alignment = WR
    ref = {}
    r = 5
    for p in P:
        if p[0] == "SEC":
            r += 1
            wa.cell(r, 1, p[1]).font = B
            for j in range(1, 9):
                wa.cell(r, j).fill = H
            r += 1
            continue
        key, name, unit, vals, fmt, src, st, chk = p
        wa.cell(r, 1, name).alignment = WR
        wa.cell(r, 2, unit)
        for j, val in enumerate(vals):
            c = wa.cell(r, 3 + j, val); c.number_format = fmt; c.font = BL
        wa.cell(r, 6, src).alignment = WR
        c = wa.cell(r, 7, st); c.alignment = WR
        if st.startswith(CONF) or st.startswith(MEAS):
            c.fill = PatternFill("solid", fgColor="DDF2E3")
        elif st == NOT:
            c.fill = PatternFill("solid", fgColor="FDE2E2")
        else:
            c.fill = PatternFill("solid", fgColor="FFF3CD")
        wa.cell(r, 8, chk).alignment = WR
        for j in range(1, 9):
            wa.cell(r, j).border = thin
        ref[key] = r
        r += 1
    r += 1
    wa.cell(r, 1, "Раскатка по месяцам (доля аудитории с функцией)").font = B
    r += 1
    for m in range(12):
        wa.cell(r, 1 + m if m else 1, None)
    wa.cell(r, 1, "Месяц"); wa.cell(r + 1, 1, "Доля аудитории")
    for m, x in enumerate(RAMP):
        wa.cell(r, 2 + m, m + 1).font = B
        c = wa.cell(r + 1, 2 + m, x); c.number_format = "0%"; c.font = BL
    ramp_row = r + 1
    wa.cell(r + 2, 1, RAMP_NOTE)
    widths = [44, 8, 16, 16, 16, 70, 24, 30]
    for j, w in enumerate(widths):
        wa.column_dimensions[get_column_letter(1 + j)].width = w
    wa.freeze_panes = "C5"

    def A(key, col):
        return f"'Допущения'!{col}{ref[key]}"
    RAMPSUM = f"SUM('Допущения'!B{ramp_row}:M{ramp_row})"

    # ---- Расчёт ----
    wc = wb.create_sheet("Расчёт")
    wc["A1"] = "Расчёт за 12 месяцев с начала работ, прирост к варианту без инициативы"
    wc["A1"].font = Font(bold=True, size=13)
    for j, h in enumerate(["Показатель", "Ед.", *SC, "Формула словами"]):
        c = wc.cell(3, 1 + j, h); c.font = B; c.fill = H
    R = {}
    rr = [4]

    def sec(t):
        rr[0] += 1
        wc.cell(rr[0], 1, t).font = B
        for j in range(1, 7):
            wc.cell(rr[0], j).fill = H
        rr[0] += 1

    def row(key, name, unit, f, fmt="#,##0", note="", bold=False):
        i = rr[0]
        wc.cell(i, 1, name).font = B if bold else Font()
        wc.cell(i, 2, unit)
        for j, col in enumerate(COLS):
            def X(k, col=col, j=j):
                return f"{col}{R[k]}" if k in R else A(k, COLS[j])
            c = wc.cell(i, 3 + j, "=" + f(X)); c.number_format = fmt
            if bold:
                c.font = B
        wc.cell(i, 6, note).alignment = WR
        R[key] = i
        rr[0] += 1

    sec("Охват")
    row("base", "Покупок (вещей) в охвате при полной раскатке", "шт./мес.", lambda X: f"{X('gmv')}*{X('scope')}/{X('price')}",
        note="оборот fashion × доля в охвате / цена вещи")
    row("rampx", "Месяцев полной раскатки за год", "мес.", lambda X: RAMPSUM, "0.0", "сумма долей аудитории по месяцам")
    row("tryon", "Покупок после примерки за 12 мес.", "шт.", lambda X: f"{X('base')}*{X('adopt')}*{X('rampx')}",
        note="покупки в охвате × доля с примеркой × месяцы раскатки")
    sec("Рост продаж")
    row("n_new", "Новые покупки", "шт.", lambda X: f"{X('tryon')}*{X('uplift')}*{X('incr')}",
        note="покупки после примерки × рост × доля действительно новых")
    row("n_new_b", "из них выкуплено", "шт.", lambda X: f"{X('n_new')}*{X('buyout')}")
    row("gmv_new", "Доп. выкупленный оборот", "₽", lambda X: f"{X('n_new_b')}*{X('price')}")
    row("c_new", "Доход Ozon за вычетом затрат на доставку и возвраты", "₽",
        lambda X: f"{X('gmv_new')}*{X('take')}-{X('n_new_b')}*{X('vcost')}-({X('n_new')}-{X('n_new_b')})*{X('rcost')}", bold=True)
    sec("Кросс-сел «Собрать образ»")
    row("n_x", "Доп. вещи из образа", "шт.", lambda X: f"{X('tryon')}*{X('look')}*{X('add')}*{X('items')}*{X('xincr')}",
        note="покупки после примерки × открыли образ × купили доп. вещь × вещей × доля новых")
    row("n_x_b", "из них выкуплено", "шт.", lambda X: f"{X('n_x')}*{X('buyout')}")
    row("gmv_x", "Доп. выкупленный оборот", "₽", lambda X: f"{X('n_x_b')}*{X('xprice')}")
    row("c_x", "Доход Ozon за вычетом затрат на доставку и возвраты", "₽",
        lambda X: f"{X('gmv_x')}*{X('take')}-{X('n_x_b')}*{X('vcost')}-({X('n_x')}-{X('n_x_b')})*{X('rcost')}", bold=True)
    sec("Возвраты")
    row("saved", "Предотвращённые возвраты", "шт.", lambda X: f"{X('tryon')}*(1-{X('buyout')})*{X('sizesh')}*{X('sizecut')}")
    row("gmv_r", "Сохранённый оборот", "₽", lambda X: f"{X('saved')}*{X('price')}")
    row("c_r", "Сохранённый доход Ozon и затраты на возврат", "₽", lambda X: f"{X('gmv_r')}*{X('take')}+{X('saved')}*{X('rcost')}", bold=True)
    sec("Итого доходы")
    row("gmv_all", "Доп. выкупленный оборот (справочно, не выручка)", "₽", lambda X: f"{X('gmv_new')}+{X('gmv_x')}+{X('gmv_r')}")
    row("contrib", "Маржинальный доход Ozon", "₽", lambda X: f"{X('c_new')}+{X('c_x')}+{X('c_r')}", bold=True)
    sec("Затраты")
    row("gens", "Генераций за 12 мес.", "шт.", lambda X: f"{X('tryon')}*{X('imgs')}/{X('sbuy')}*(1-{X('cache')})",
        note="покупки после примерки × картинок за сессию / доля сессий с покупкой × (1 − доля готовых картинок)")
    row("gprice_", "Цена 1 генерации", "₽", lambda X: X('gprice'), "0.0")
    row("c_gen", "Затраты на генерации", "₽", lambda X: f"{X('gens')}*{X('gprice')}", note="генераций × цена 1 генерации")
    row("c_compl", "Жалобы", "₽", lambda X: f"{X('tryon')}*{X('compl')}*{X('ccost')}")
    row("c_fixed", "Команда, разметка каталога, инфраструктура, запуск", "₽",
        lambda X: "+".join(X(k) for k in ["dev", "sup", "cat", "infra", "promo", "legal"]))
    row("costs", "Затраты всего", "₽", lambda X: f"{X('c_gen')}+{X('c_compl')}+{X('c_fixed')}", bold=True)
    sec("Результат")
    row("profit", "ПРИРОСТ ОПЕРАЦИОННОЙ ПРИБЫЛИ OZON ДО НАЛОГА", "₽", lambda X: f"{X('contrib')}-{X('costs')}", bold=True)
    for j in range(1, 7):
        wc.cell(R["profit"], j).fill = ACC
    sec("Эффект в процентах")
    row("p_sales", "Рост покупок у примерявших, чистый", "доля", lambda X: f"{X('uplift')}*{X('incr')}", "0.0%",
        note="рост × доля действительно новых")
    row("p_aov", "Рост выкупленного чека у примерявших за счёт образа", "доля",
        lambda X: f"{X('gmv_x')}/({X('tryon')}*{X('buyout')}*{X('price')})", "0.0%", note="доп. оборот из образа / оборот покупок после примерки")
    row("p_gmv", "Прирост выкупленного оборота fashion в охвате", "доля",
        lambda X: f"{X('gmv_all')}/({X('gmv')}*{X('scope')}*{X('rampx')}*{X('buyout')})", "0.00%", note="весь доп. оборот / оборот категорий с примеркой за год")
    sec("Пороги")
    row("be_adopt", "Безубыточная доля покупок с примеркой", "доля",
        lambda X: f"IF({X('contrib')}-{X('c_gen')}-{X('c_compl')}<=0,\"нет: генерации дороже дохода\",{X('c_fixed')}/(({X('contrib')}-{X('c_gen')}-{X('c_compl')})/{X('adopt')}))", "0.0%",
        note="при остальных допущениях сценария")
    row("be_gprice", "Предельная стоимость генерации", "₽",
        lambda X: f"IF({X('contrib')}-{X('c_compl')}-{X('c_fixed')}<=0,\"нет: убыток и без генераций\",({X('contrib')}-{X('c_compl')}-{X('c_fixed')})/{X('gens')})", "0.00",
        note="дороже этой цены прибыль уходит в минус")
    for j, w in enumerate([52, 10, 18, 18, 18, 70]):
        wc.column_dimensions[get_column_letter(1 + j)].width = w

    # ---- Итог ----
    ws = wb.create_sheet("Итог", 0)
    ws["A1"] = "Примерка и «Собрать образ» в Ozon: прибыль за 12 месяцев, три сценария"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = ("Прирост операционной прибыли Ozon до налога по сравнению с вариантом без инициативы. Период: 12 месяцев с начала работ "
                "(2 мес. подготовки, 2 мес. пилота, 2 мес. A/B-теста, 6 мес. на всей аудитории). Главные рычаги: рост продаж и кросс-сел.")
    ws["A2"].alignment = WR
    ws.merge_cells("A2:E2"); ws.row_dimensions[2].height = 48
    for j, h in enumerate(["Показатель, млн ₽", *SC]):
        c = ws.cell(4, 1 + j, h); c.font = B; c.fill = H
    lines = [("Доход Ozon от роста продаж", "c_new"), ("Доход Ozon от кросс-села «Собрать образ»", "c_x"), ("Доход Ozon от снижения возвратов", "c_r"),
             ("Маржинальный доход Ozon", "contrib"), ("Затраты на генерации за год (кол-во × цена 1 генерации)", "c_gen"), ("Команда, каталог, инфраструктура, запуск", "c_fixed"),
             ("Жалобы", "c_compl"), ("Затраты всего", "costs"), ("ПРИРОСТ ПРИБЫЛИ ДО НАЛОГА", "profit")]
    i = 5
    for name, k in lines:
        ws.cell(i, 1, name)
        for j, col in enumerate("BCD"):
            sign = "-" if k in ("c_gen", "c_fixed", "c_compl", "costs") else ""
            c = ws.cell(i, 2 + j, f"={sign}'Расчёт'!{COLS[j]}{R[k]}/1000000"); c.number_format = "#,##0;−#,##0"
        if k in ("contrib", "costs", "profit"):
            for j in range(1, 5):
                ws.cell(i, j).font = B
        if k == "profit":
            for j in range(1, 5):
                ws.cell(i, j).fill = ACC
        i += 1
    i += 1
    ws.cell(i, 1, "Ключевые показатели").font = B
    for j in range(1, 5):
        ws.cell(i, j).fill = H
    i += 1
    kp = [("Рост покупок у примерявших, чистый", "p_sales", 1, "0.0%"), ("Рост чека у примерявших за счёт образа", "p_aov", 1, "0.0%"),
          ("Прирост выкупленного оборота fashion в охвате", "p_gmv", 1, "0.00%"),
          ("Покупок после примерки за год, тыс.", "tryon", 1e3, "#,##0"), ("Новых покупок, тыс.", "n_new", 1e3, "#,##0"),
          ("Доп. вещей из образа, тыс.", "n_x", 1e3, "#,##0"), ("Доп. выкупленный оборот, млн ₽ (не выручка)", "gmv_all", 1e6, "#,##0"),
          ("Генераций за год, млн", "gens", 1e6, "#,##0.0"), ("Цена 1 генерации, ₽", "gprice_", 1, "0.0"), ("Безубыточная доля покупок с примеркой", "be_adopt", 1, "0.0%"),
          ("Предельная стоимость генерации, ₽", "be_gprice", 1, "0.00")]
    for name, k, d, fmt in kp:
        ws.cell(i, 1, name)
        for j in range(3):
            c = ws.cell(i, 2 + j, f"='Расчёт'!{COLS[j]}{R[k]}/{int(d)}" if d != 1 else f"='Расчёт'!{COLS[j]}{R[k]}")
            c.number_format = fmt
        i += 1
    i += 1
    ws.cell(i, 1, "Главные допущения").font = B
    for j in range(1, 5):
        ws.cell(i, j).fill = H
    i += 1
    for k in ["adopt", "uplift", "look", "add", "sizecut", "gprice"]:
        p = next(x for x in INPUTS if x[0] == k)
        ws.cell(i, 1, p[1])
        for j in range(3):
            c = ws.cell(i, 2 + j, f"={A(k, COLS[j])}"); c.number_format = p[4]
        ws.cell(i, 5, p[6])
        i += 1
    for j, w in enumerate([52, 18, 18, 18, 34]):
        ws.column_dimensions[get_column_letter(1 + j)].width = w

    # ---- Чувствительность (значения, пересчёт той же модели скриптом) ----
    wt = wb.create_sheet("Чувствительность")
    base, sens = sensitivity()
    wt["A1"] = "Основной сценарий: что сильнее всего меняет прибыль"
    wt["A1"].font = Font(bold=True, size=13)
    wt["A2"] = (f"Прибыль основного сценария {base/1e6:,.0f} млн ₽. Меняем одно допущение на значение пессимистичного или "
                f"оптимистичного сценария, остальные не трогаем. Значения посчитаны той же моделью (model/fin33.py).").replace(",", " ")
    wt["A2"].alignment = WR; wt.merge_cells("A2:F2"); wt.row_dimensions[2].height = 45
    for j, h in enumerate(["Допущение", "Значение песс.", "Значение опт.", "Δ прибыли, песс., млн ₽", "Δ прибыли, опт., млн ₽"]):
        c = wt.cell(4, 1 + j, h); c.font = B; c.fill = H
    for k, (name, lo, hi, a, c_, fmt) in enumerate(sens):
        wt.cell(5 + k, 1, name)
        x = wt.cell(5 + k, 2, lo); x.number_format = fmt
        x = wt.cell(5 + k, 3, hi); x.number_format = fmt
        x = wt.cell(5 + k, 4, round(a / 1e6)); x.number_format = "#,##0;−#,##0"
        x = wt.cell(5 + k, 5, round(c_ / 1e6)); x.number_format = "#,##0;−#,##0"
    for j, w in enumerate([52, 16, 16, 24, 24]):
        wt.column_dimensions[get_column_letter(1 + j)].width = w

    # ---- По месяцам (основной сценарий) ----
    wm = wb.create_sheet("По месяцам")
    wm["A1"] = "Основной сценарий по месяцам, млн ₽ (эффект пропорционален доле аудитории)"
    wm["A1"].font = Font(bold=True, size=13)
    wm.cell(3, 1, "Месяц").font = B
    for m in range(12):
        wm.cell(3, 2 + m, m + 1).font = B
    names = [("Доля аудитории", None), ("Маржинальный доход", "contrib"), ("Генерации и жалобы", "var"),
             ("Постоянные затраты", "fix"), ("Прибыль за месяц", "p"), ("Накопленная прибыль", "cum")]
    for k, (n, _) in enumerate(names):
        wm.cell(4 + k, 1, n)
    for m in range(12):
        col = get_column_letter(2 + m)
        rc = f"'Допущения'!{col}{ramp_row}"
        wm[f"{col}4"] = f"={rc}"; wm[f"{col}4"].number_format = "0%"
        wm[f"{col}5"] = f"='Расчёт'!D{R['contrib']}*{rc}/'Расчёт'!D{R['rampx']}/1000000"
        wm[f"{col}6"] = f"=-('Расчёт'!D{R['c_gen']}+'Расчёт'!D{R['c_compl']})*{rc}/'Расчёт'!D{R['rampx']}/1000000"
        # разработка в мес. 1–4, остальное постоянное в мес. 3–12
        dev = f"'Допущения'!D{ref['dev']}"
        rest = "+".join(f"'Допущения'!D{ref[k]}" for k in ["sup", "cat", "infra", "promo", "legal"])
        wm[f"{col}7"] = f"=-({dev}/4*{1 if m < 4 else 0}+({rest})/10*{1 if m >= 2 else 0})/1000000"
        wm[f"{col}8"] = f"={col}5+{col}6+{col}7"
        wm[f"{col}9"] = f"={col}8" if m == 0 else f"={get_column_letter(1 + m)}9+{col}8"
        for rw in range(5, 10):
            wm[f"{col}{rw}"].number_format = "#,##0.0;−#,##0.0"
    wm["A11"] = "Разработка распределена на месяцы 1–4, остальные постоянные затраты на месяцы 3–12."
    wm.column_dimensions["A"].width = 26

    # ---- Источники ----
    wsr = wb.create_sheet("Источники")
    wsr["A1"] = "Источники"; wsr["A1"].font = Font(bold=True, size=13)
    src = [
        ("Ozon, МСФО III кв. 2026: оборот 1,56 трлн ₽, 1,18 млрд заказов, 73,5 млн покупателей", "https://smart-lab.ru/blog/news/1367532.php"),
        ("Ozon: заказы fashion ×1,5 в III кв. 2026, 55+ млн покупателей fashion", "https://www.retail.ru/news/ozon-prodazhi-odezhdy-obuvi-i-aksessuarov-vyrosli-v-3-kvartale-v-1-5-raza-29-oktyabrya-2026-283833/"),
        ("Оценка оборота fashion на Ozon ≈31,6 млрд ₽/мес. (низкая надёжность)", "https://businessmens.ru/article/chto-prodavat-na-ozone"),
        ("Комиссии Ozon с 6.04.2026", "https://selsup.ru/blog/komissii-ozon-vpervye-prevysyat-50-chto-izmenitsya-dlya-sellerov-i-pokupatelej-s-6-aprelya/"),
        ("Комиссии Ozon 2026–2027", "https://tochka.com/knowledge/marketpleisy/komissii-ozon-za-cto-platit-marketpleisu/"),
        ("Авито: примерка, 200 тыс. на тесте, 14 вещей на человека, −3% возвратов, 53% барьер посадки", "https://rg.ru/2026/11/30/na-avito-poiavilas-virtualnaia-primerka-odezhdy-s-pomoshchiu-ii.html"),
        ("A/B-тест примерки: 3,5% → 4,1%", "https://winty.online/blog/conversion-rate-optimization-fashion/"),
        ("DRESSX: +50% конверсии у примерявших (вендор, люкс)", "https://dressx.com/b2b/vto-report"),
        ("Обзор WJAETS 2025: визуализация +20–25% к конверсии", "https://wjaets.com/sites/default/files/fulltext_pdf/WJAETS-2025-0475.pdf"),
        ("Сводка статистики VTO, eMarketer 1,4% регулярно пользуются", "https://vovv.ai/statistics/ai-virtual-try-on-statistics"),
        ("Complete the look: +15–25% к чеку (вендорские данные), 1,6 вещи в заказе", "https://www.joinelara.shop/blog/increase-aov-fashion-ecommerce-without-discounting"),
        ("Возвраты онлайн-одежды 30–45% (Shift, «Коммерсантъ», 24.07.2025)", "из модели ДЗ 2.3"),
        ("Zalando −4%, True Fit −9,8%, Fittingbox −15% размерных возвратов; FindMine +2% к чеку", "из модели ДЗ 2.3"),
        ("Курс ЦБ 83,38 ₽/$ на 05.12.2026", "https://www.klerk.ru/buh/news/721942/"),
        ("Аренда H100 в РФ от 242 ₽/ч", "https://gpuindex.ru/gpus/nvidia-h100"),
        ("CatVTON 8,6 с на A100 при 1024×768 (LPH-VTON)", "https://arxiv.org/pdf/2605.14874"),
        ("Сравнение открытых моделей примерки (FASHN)", "https://fashn.ai/blog/comparing-the-top-4-open-source-virtual-try-on-viton-models"),
        ("Наша проверка MVP: 20 человек (слайды 35–37 ДЗ 3.2), замер стоимости генерации на MVP", "Data Dump команды"),
    ]
    for k, (a, b) in enumerate(src):
        wsr.cell(3 + k, 1, a); wsr.cell(3 + k, 2, b)
    wsr.column_dimensions["A"].width = 90; wsr.column_dimensions["B"].width = 80
    wb.save(path)
    return R, ref


if __name__ == "__main__":
    for i, n in enumerate(SC):
        r = calc(scen(i))
        print(f"{n:15} прибыль {r['profit']/1e6:8.0f} млн | рост продаж {r['c_new']/1e6:6.0f} | кросс-сел {r['c_x']/1e6:6.0f} | "
              f"возвраты {r['c_r']/1e6:5.0f} | генерации {r['c_gen']/1e6:5.0f} | пост. {r['c_fixed']/1e6:4.0f} | "
              f"порог adopt {r['be_adopt']:.2%} | порог цены ген. {r['be_gprice']:.2f}")
    base, s = sensitivity()
    for x in s[:6]:
        print(f"  {x[0][:50]:50} {x[3]/1e6:7.0f} {x[4]/1e6:7.0f}")
    out = sys.argv[1] if len(sys.argv) > 1 else "Финмодель_ДЗ3.3.xlsx"
    build(out)
    print("saved", out)
