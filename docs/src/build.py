"""Собирает 2.1_PRD.pdf, 2.2_SRS.pdf, 2.3_UserStories.pdf, 2.4_RTM.pdf из data.py.

Запуск: python3 docs/src/build.py
"""
import subprocess, sys, tempfile
from html import escape as e
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from data import *  # noqa

OUT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent

# ---------- проверка трассировки ----------
REQS = {r[0]: r for r in FR} | {r[0]: r for r in NFR}
US_OF = {rid: [u[0] for u in US if rid in u[7]] for rid in REQS}
TC_OF = {rid: [t[0] for t in TC if t[1] == rid] for rid in REQS}
GOAL_OF = {r[0]: r[6] for r in FR} | {r[0]: r[4] for r in NFR}
METRIC_OF = {r[0]: r[7] for r in FR} | {r[0]: r[5] for r in NFR}

def check():
    errs = []
    for u in US:
        errs += [f"{u[0]}: нет требования {x}" for x in u[7] if x not in REQS]
    for t in TC:
        if t[1] not in REQS: errs.append(f"{t[0]}: нет требования {t[1]}")
    for rid in REQS:
        if not US_OF[rid] and GOAL_OF[rid] in ("", "—"): errs.append(f"{rid}: нет источника")
        if not TC_OF[rid]: errs.append(f"{rid}: нет теста")
    for g, _ in GOALS:
        if not [r for r in REQS if g in GOAL_OF[r]]: errs.append(f"{g}: цель не закрыта требованиями")
    for m in METRICS:
        if not [r for r in REQS if m[0] in METRIC_OF[r]]: errs.append(f"{m[0]}: метрика не закрыта требованиями")
    if errs:
        sys.exit("Ошибки трассировки:\n" + "\n".join(errs))

check()

# ---------- оформление ----------
def css(label, landscape=False):
    return f"""
@page {{ size: A4 {'landscape' if landscape else 'portrait'}; margin: 17mm 18mm 18mm; }}
:root {{ --ink:#202b36; --muted:#5d6b7a; --accent:#344f77; --accent2:#607da7; --rule:#d6dde6; --tint:#f2f5f9; }}
* {{ box-sizing: border-box; }}
html, body {{ margin:0; padding:0; background:#fff; }}
body {{ font-family:'Noto Sans', Arial, sans-serif; font-size:10pt; line-height:1.45; color:var(--ink);
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
header.doc {{ border-bottom:.35mm solid var(--accent2); padding-bottom:4.5mm; margin-bottom:2mm; }}
.kicker {{ font-size:8.3pt; letter-spacing:.13em; text-transform:uppercase; color:var(--accent2); font-weight:600; }}
h1 {{ font-size:23pt; line-height:1.1; margin:1.5mm 0 1.2mm; letter-spacing:-.4pt; }}
.subtitle {{ font-size:11pt; color:var(--muted); }}
.meta {{ display:flex; flex-wrap:wrap; gap:2mm 8mm; margin-top:4mm; font-size:8.8pt; color:var(--muted); }}
.meta b {{ color:var(--ink); font-weight:600; }}
.chain {{ margin-top:2.5mm; font-size:8.8pt; color:var(--muted); }}
.chain b {{ color:var(--accent); }}
h2 {{ font-size:13.5pt; color:var(--accent); margin:7.5mm 0 2.8mm; break-after:avoid; }}
h2 .n {{ color:var(--accent2); font-weight:500; margin-right:2.2mm; }}
h3 {{ font-size:10.8pt; margin:4.5mm 0 1.8mm; break-after:avoid; }}
p {{ margin:0 0 2.2mm; }}
ul, ol {{ margin:0 0 2.5mm; padding-left:5mm; }}
li {{ margin-bottom:.9mm; }}
table {{ width:100%; border-collapse:collapse; font-size:8.9pt; line-height:1.38; margin:1mm 0 3mm; }}
thead {{ display:table-header-group; }}
th {{ text-align:left; font-weight:600; color:var(--accent); background:var(--tint); padding:1.7mm 2mm;
  border-bottom:.35mm solid var(--accent2); vertical-align:bottom; }}
td {{ padding:1.7mm 2mm; border-bottom:.25mm solid var(--rule); vertical-align:top; }}
tr {{ break-inside:avoid; }}
.id {{ font-weight:600; color:var(--accent); white-space:nowrap; }}
.nw {{ white-space:nowrap; }}
.muted {{ color:var(--muted); }}
.small {{ font-size:8.6pt; }}
.lead {{ font-size:12.5pt; line-height:1.42; font-weight:500; margin:1mm 0 2mm; }}
.callout {{ display:flex; gap:5mm; align-items:flex-start; border-left:.8mm solid var(--accent2);
  padding:1.2mm 0 1.2mm 4mm; margin:3mm 0 3.5mm; break-inside:avoid; }}
.big {{ font-size:21pt; font-weight:700; color:var(--accent); line-height:1; white-space:nowrap; }}
.cols {{ display:grid; grid-template-columns:1fr 1fr; gap:7mm; }}
.cols > div {{ min-width:0; }}
.story {{ border-top:.25mm solid var(--rule); padding-top:3.2mm; margin-top:3.6mm; break-inside:avoid; }}
.story-head {{ display:flex; align-items:baseline; gap:2.5mm; }}
.story-head .t {{ font-size:11pt; font-weight:600; }}
.story-head .tags {{ margin-left:auto; font-size:8.3pt; color:var(--muted); white-space:nowrap; }}
.connextra {{ margin:1.6mm 0 2mm; }}
.connextra .k {{ color:var(--accent); font-weight:600; }}
table.gwt td:first-child {{ width:13mm; }}
table.gwt th {{ background:none; border-bottom:.25mm solid var(--accent2); font-size:8.3pt; padding-top:0; }}
.flow {{ display:flex; align-items:stretch; gap:4mm; margin:2mm 0 4mm; break-inside:avoid; }}
.flow .box {{ flex:1; border-top:.6mm solid var(--accent2); padding:1.5mm 2mm 0 0; font-size:8.6pt; line-height:1.3; }}
.flow .box b {{ display:block; color:var(--accent); font-size:9.2pt; }}
.flow .arr {{ color:var(--accent2); padding:1mm 2.2mm 0; font-size:12pt; }}
.ok {{ color:var(--accent); font-weight:600; }}
"""

def page(label, kicker, title, subtitle, body, landscape=False):
    chain = " · ".join(
        f"<b>{x}</b>" if x.split()[0] == label.split()[0] else x
        for x in ["2.1 PRD", "2.2 SRS", "2.3 User Stories", "2.4 RTM"])
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>{css(label, landscape)}</style></head><body>
<header class="doc"><div class="kicker">{kicker}</div><h1>{e(title)}</h1>
<div class="subtitle">{e(subtitle)}</div>
<div class="meta"><span>Автор: <b>{AUTHOR}</b></span><span>Версия: <b>{VERSION}</b></span><span>Дата: <b>{DATE}</b></span></div>
<div class="chain">Комплект требований: {chain}</div></header>
{body}</body></html>"""

def table(head, rows, widths=None, idcols=(0,)):
    cg = "".join(f'<col style="width:{w}">' for w in widths) if widths else ""
    th = "".join(f"<th>{h}</th>" for h in head)
    trs = []
    for r in rows:
        tds = "".join(f'<td class="id">{c}</td>' if i in idcols else f"<td>{c}</td>" for i, c in enumerate(r))
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><colgroup>{cg}</colgroup><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"

def h2(n, t): return f'<h2><span class="n">{n}</span>{t}</h2>'
PRIO = {"M": "Must", "S": "Should", "C": "Could"}
FEAT_REQS = {f[0]: [r[0] for r in FR if r[5] == f[0]] for f in FEATURES}

# ---------- 2.1 PRD ----------
prd = f"""
{h2(1, "One-liner")}
<p class="lead">Knowledge Map — интерактивная карта университетского курса для студентов, которая показывает, что студент уже освоил, где у него пробелы и что изучать дальше.</p>
<p>Курс представлен как карта связанных элементов: разделы, темы, понятия, знания, умения и навыки, с зависимостями между ними. Студент выполняет диагностические и учебные задания, система обновляет состояние элементов и предлагает следующий шаг. Структурная основа продукта — модель курса (онтология); AI работает поверх неё: проверяет развёрнутые ответы, разбирает ошибки, помогает составить структуру курса.</p>

{h2(2, "Проблема")}
<p>Студенты учатся по лекциям, семинарам, учебникам, материалам прошлых лет и AI-сервисам, но не видят курс как единую систему. При подготовке к аттестации им сложно понять, что уже освоено, где пробелы, какие темы связаны и что повторять следующим. Оценка за отдельный тест показывает одну попытку, а не картину освоения курса.</p>
<div class="callout"><div class="big">78,6%</div><div>11 из 14 опрошенных студентов хотя бы иногда не понимают, какую тему изучать или повторять следующей. Средняя оценка полезности карты знаний — <b>4,21 из 5</b>.<br><span class="muted small">Предварительный опрос, сентябрь 2026. Выборка мала, поэтому главная метрика повторно измеряется в пилоте тем же вопросом.</span></div></div>
<p>Существующие AI-сервисы отвечают на вопрос «объясни мне тему», но не хранят структуру конкретного курса и состояние студента в ней, поэтому не отвечают на вопросы «что я уже освоил?» и «что делать дальше?».</p>

{h2(3, "Цели и метрики успеха")}
{table(["ID", "Бизнес-цель"], [(g, e(t)) for g, t in GOALS], ["10%", "90%"])}
{table(["ID", "Тип", "Метрика", "Сейчас", "Цель", "Как измеряем", "Цель PRD"],
       [(m[0], f"<b>{m[1]}</b>" if m[1] == "Главная" else m[1], e(m[2]), m[3], f'<span class="nw">{e(m[4])}</span>', e(m[5]), m[6]) for m in METRICS],
       ["7%", "10%", "31%", "8%", "10%", "25%", "9%"])}
<p class="small muted">Условия пилота: не менее 10 студентов, изучающих «Теорию вероятностей», не менее 2 недель.</p>

{h2(4, "Аудитория")}
{table(["Персона", "Тип", "Цель"], [
    ("Студент 2-го курса, изучающий «Теорию вероятностей»", "Первичная", "Готовится к аттестации; за оставшиеся недели закрыть пробелы и не тратить время на то, что уже знает."),
    ("Администратор курса (автор проекта или ассистент курса)", "Вторичная", "Подготовить карту курса и банк заданий, не создавая сотни элементов вручную."),
    ("Школьник, готовящийся к ЕГЭ", "Негативная", "Для него не делаем: другая программа и формат аттестации."),
], ["34%", "14%", "52%"], idcols=())}
<p>Пилот — курс «Теория вероятностей». Адаптация под другие дисциплины — гипотеза, которая проверяется после пилота.</p>

{h2(5, "Non-goals: что не делаем в MVP")}
<div class="cols"><div><ul>
<li>Несколько курсов и каталог курсов.</li>
<li>Интеграцию с LMS университета.</li>
<li>Аналитику для преподавателя по группе.</li>
<li>Игровую визуализацию карты в виде «мира».</li>
</ul></div><div><ul>
<li>Мобильное приложение и мобильную вёрстку.</li>
<li>Генерацию учебного контента (конспектов, лекций).</li>
<li>Оплату, подписки, социальные функции.</li>
</ul></div></div>

{h2(6, "Scope решения")}
<div class="cols"><div><h3>Студент</h3><ol>
<li>Регистрируется и проходит короткую диагностику по разделу.</li>
<li>Видит карту курса: что освоено, освоено частично, является слабым местом или не изучено.</li>
<li>Открывает элемент: от чего он зависит и почему у него такое состояние.</li>
<li>Получает рекомендацию следующего шага с объяснением.</li>
<li>Решает задания, получает разбор ошибок; карта обновляется.</li>
</ol></div><div><h3>Администратор курса</h3><ol>
<li>Загружает структуру курса из таблицы или получает AI-черновик по лекциям.</li>
<li>Проверяет черновик и публикует структуру.</li>
<li>Наполняет банк заданий с привязкой к элементам курса.</li>
</ol></div></div>
{table(["ID", "Фича", "Приоритет", "Цель", "Требования SRS"],
       [(f[0], e(f[1]), f[2], f[3], ", ".join(FEAT_REQS[f[0]])) for f in FEATURES], ["8%", "50%", "12%", "13%", "17%"])}

{h2(7, "Допущения, ограничения, зависимости")}
<ul>
<li><b>Допущения:</b> модель курса содержит 60–300 элементов и составляется за 1–2 недели с помощью AI-черновика; для диагностики раздела достаточно 10–15 заданий.</li>
<li><b>Ограничения:</b> проект выполняет один автор в рамках семестра; сроки задаются контрольными точками курса.</li>
<li><b>Зависимости:</b> внешний LLM API; материалы курса; участники пилота из числа студентов курса.</li>
</ul>

{h2(8, "Риски")}
{table(["Риск", "Вероятность / влияние", "Ответ"], [
    ("Составление модели курса займёт больше времени", "Высокая / высокое", "Начать с одного раздела; AI-черновик и ручная проверка; загрузка из таблицы"),
    ("AI неверно проверяет ответы, карта искажается", "Средняя / высокое", "Большинство заданий с автопроверкой; рубрики; контрольная выборка (M-3)"),
    ("Мало участников пилота", "Средняя / среднее", "Договориться с учебной группой заранее; пилот перед контрольной неделей"),
    ("Недоступность или подорожание LLM API", "Низкая / среднее", "Карта, автопроверка и рекомендации работают без LLM (NFR-2); лимит запросов (NFR-6)"),
], ["38%", "20%", "42%"], idcols=())}

{h2(9, "Вехи и критерии релиза")}
{table(["Веха", "Срок", "Критерий"], [
    ("Комплект требований", "14.10.2026", "У каждого требования есть источник и тест в 2.4 RTM"),
    ("Контрольная точка 1", "17.10.2026", "Защита постановки, требований, backlog, roadmap, архитектуры"),
    ("Первая итерация MVP", "к КТ 2", "Сквозной сценарий по одному разделу: диагностика, карта, рекомендация"),
    ("Пилот", "до финальной защиты", "≥ 10 студентов, ≥ 2 недели, измерены все метрики раздела 3"),
], ["27%", "18%", "55%"], idcols=())}
<p><b>Критерий релиза MVP:</b> пройдены все тест-кейсы Must-требований из 2.4 RTM; модель хотя бы одного раздела проверена вручную.</p>

{h2(10, "Открытые вопросы")}
<ul>
<li>Достаточно ли простого правила «освоено» (FR-7), или нужна вероятностная модель знаний?</li>
<li>Нужно ли согласовать модель курса с преподавателем кафедры до пилота?</li>
<li>Какой LLM-провайдер выбрать с учётом GR-2 и доступности?</li>
<li>Модель монетизации: платные AI-разборы в сессию или лицензия для кафедр — проверяется интервью после пилота.</li>
</ul>
"""

# ---------- 2.2 SRS ----------
srs = f"""
{h2(1, "Введение")}
<h3>1.1 Назначение</h3>
<p>Документ однозначно описывает, что должна делать система Knowledge Map в версии MVP и при каких ограничениях. Он служит контрактом для разработки и основой для тест-кейсов; описывает поведение системы, а не её реализацию. Формат — упрощённый IEEE 830 / ISO/IEC/IEEE 29148.</p>
<h3>1.2 Scope</h3>
<div class="cols"><div><p><b>Входит</b></p><ul>
<li>Один пилотный курс «Теория вероятностей».</li>
<li>Учётные записи студентов и администратора курса.</li>
<li>Модель курса, загрузка из файла, AI-черновик.</li>
<li>Банк заданий, диагностика, проверка ответов.</li>
<li>Состояния элементов, карта, карточка элемента.</li>
<li>Рекомендация следующего шага, разбор ошибки.</li>
<li>Журнал событий для метрик PRD.</li>
</ul></div><div><p><b>Не входит</b></p><ul>
<li>Несколько курсов и каталог курсов.</li>
<li>Интеграция с LMS.</li>
<li>Аналитика для преподавателя.</li>
<li>Игровая визуализация карты.</li>
<li>Мобильное приложение и мобильная вёрстка.</li>
<li>Генерация учебного контента.</li>
<li>Оплата и социальные функции.</li>
</ul></div></div>
<h3>1.3 Термины</h3>
{table(["Термин", "Определение"], [
    ("Элемент", "Узел модели курса: раздел, тема, понятие, знание, умение или навык."),
    ("Зависимость", "Связь между элементами: для освоения элемента B нужен элемент A (A — пререквизит B)."),
    ("Модель курса", "Элементы курса, их иерархия и зависимости (онтология)."),
    ("Попытка", "Ответ студента на задание и результат проверки: «верно», «частично», «неверно»."),
    ("Состояние", "Оценка освоения элемента: «не изучено», «слабое место», «частично освоено», «освоено»."),
    ("LLM", "Большая языковая модель, доступная через внешний API."),
], ["20%", "80%"], idcols=())}

{h2(2, "Общее описание")}
<p>Knowledge Map — самостоятельное веб-приложение. Внешние системы: LLM API (проверка развёрнутых ответов, разбор ошибок, черновик структуры) и почтовый сервис.</p>
{table(["Пользователь", "Что делает", "Доступ"], [
    ("Студент", "Проходит диагностику и задания, смотрит карту и рекомендации", "Только свои данные"),
    ("Администратор курса", "Управляет моделью курса и банком заданий", "Модель курса и задания; ответы студентов недоступны"),
], ["22%", "48%", "30%"], idcols=())}
<div class="cols"><div>
<p><b>Допущения</b></p><ul>
<li>Модель пилотного курса — не более 300 элементов.</li>
<li>Одновременно — не более 50 пользователей.</li>
<li>Для диагностики раздела достаточно 10–15 заданий.</li></ul>
<p><b>Зависимости</b></p><ul>
<li>Внешний LLM API; при его сбое — ограниченный режим (NFR-2).</li>
<li>Материалы курса «Теория вероятностей».</li></ul>
</div><div>
<p><b>Ограничения</b></p><ul>
<li>Веб-приложение для настольных браузеров, интерфейс на русском языке.</li>
<li>Разработку ведёт один человек в рамках семестра.</li>
<li>Предварительный стек: React / Next.js, FastAPI, PostgreSQL, React Flow, внешний LLM API; окончательный выбор фиксируется в ADR.</li></ul>
</div></div>

{h2(3, "Функциональные требования")}
<p class="small muted">Приоритет: Must / Should. Трассировка до историй и тестов — в 2.4 RTM.</p>
{table(["ID", "Требование", "Критерий приёмки", "Приоритет", "Фича"],
       [(r[0], f"<b>{e(r[1])}.</b> {e(r[2])}", e(r[3]), PRIO[r[4]], r[5]) for r in FR],
       ["7%", "45%", "34%", "8%", "6%"])}

{h2(4, "Нефункциональные требования")}
{table(["ID", "Категория", "Требование", "Метод проверки"],
       [(r[0], e(r[1]), e(r[2]), e(r[3])) for r in NFR], ["7%", "15%", "54%", "24%"])}

{h2(5, "Внешние интерфейсы")}
<ul>
<li><b>Интерфейс пользователя:</b> вход, выбор раздела, диагностика, карта, карточка элемента, администрирование курса.</li>
<li><b>LLM API:</b> проверка ответа (FR-6), разбор ошибки (FR-10), черновик структуры (FR-3). Ответ LLM принимается только в формате JSON по схеме; ответ, не прошедший проверку схемы, считается ошибкой LLM (NFR-2).</li>
<li><b>Файл модели курса:</b> CSV или JSON с полями id, тип, название, описание, родитель, пререквизиты (FR-2).</li>
</ul>
"""

# ---------- 2.3 User Stories ----------
stories = []
for u in US:
    gwt = "".join(f'<tr><td class="id">AC-{u[0][3:]}.{i}</td><td>{e(g)}</td><td>{e(w)}</td><td>{e(t)}</td></tr>'
                  for i, (g, w, t) in enumerate(u[9], 1))
    stories.append(f"""<section class="story">
<div class="story-head"><span class="id">{u[0]}</span><span class="t">{e(u[2])}</span>
<span class="tags">{u[6]} · {", ".join(u[7])} · {u[8]}</span></div>
<p class="connextra"><span class="k">Как</span> {e(u[3])}, <span class="k">я хочу</span> {e(u[4])}, <span class="k">чтобы</span> {e(u[5])}.</p>
<table class="gwt"><colgroup><col style="width:9%"><col style="width:30%"><col style="width:30%"><col style="width:31%"></colgroup>
<thead><tr><th>Критерий</th><th>Дано</th><th>Когда</th><th>Тогда</th></tr></thead><tbody>{gwt}</tbody></table></section>""")

us_doc = f"""
<p>Формат — Connextra: <b>как</b> [роль], <b>я хочу</b> [цель], <b>чтобы</b> [выгода]. Критерии приёмки — Given–When–Then (Дано — Когда — Тогда). Одна история — одна ценность. Роли — персоны из PRD: студент (первичная) и администратор курса (вторичная). В строке истории справа: приоритет · требования SRS · цель PRD.</p>
{h2(1, "Сводная таблица")}
{table(["ID", "Роль", "История", "Приоритет", "Требования SRS", "Цель PRD"],
       [(u[0], u[1], e(u[2]), u[6], ", ".join(u[7]), u[8]) for u in US], ["8%", "15%", "33%", "11%", "22%", "11%"])}
<p class="small muted">FR-11 (журнал событий) не имеет пользовательской истории: его источник — метрики PRD M-2 и GR-1 (см. 2.4 RTM).</p>
{h2(2, "Истории студента")}
{"".join(s for s, u in zip(stories, US) if u[1] == "Студент")}
{h2(3, "Истории администратора курса")}
{"".join(s for s, u in zip(stories, US) if u[1] != "Студент")}
"""

# ---------- 2.4 RTM ----------
def up(rid):
    us = ", ".join(US_OF[rid]) or '<span class="muted">— (метрики PRD)</span>'
    return us

rtm_rows = []
for r in FR:
    rtm_rows.append((r[0], e(r[1]), up(r[0]), r[5], r[6], ", ".join(TC_OF[r[0]]), r[7], PRIO[r[4]]))
for r in NFR:
    us_reqs = {u[0]: u[7] for u in US}
    feats = sorted({x[5] for u in US_OF[r[0]] for x in FR if x[0] in us_reqs[u]}, key=lambda f: int(f[2:]))
    rtm_rows.append((r[0], e(r[1]), up(r[0]), ", ".join(feats), r[4], ", ".join(TC_OF[r[0]]), r[5], "Must"))

cover = []
for g, t in GOALS:
    reqs = [r for r in REQS if g in GOAL_OF[r]]
    us = sorted({u[0] for u in US if g in u[8]}, key=lambda x: int(x[3:]))
    mets = [m[0] for m in METRICS if m[6] == g]
    cover.append((g, e(t), ", ".join(us), ", ".join(reqs), ", ".join(mets)))
for m in METRICS:
    reqs = [r for r in REQS if m[0] in METRIC_OF[r]]
    us = sorted({u[0] for u in US if set(u[7]) & set(reqs)}, key=lambda x: int(x[3:]))
    cover.append((m[0], f"{m[1]}: {e(m[2])} ({e(m[4])})", ", ".join(us) or "—", ", ".join(reqs), e(m[5])))

n_orph_up = sum(1 for r in REQS if not US_OF[r] and GOAL_OF[r] in ("", "—"))
n_orph_dn = sum(1 for r in REQS if not TC_OF[r])

ex = "FR-9"
rtm = f"""
<p>Матрица связывает каждое требование SRS с его источником (история, фича и бизнес-цель PRD) и с проверкой (тест-кейс и метрика PRD). Документ собран автоматически из тех же данных, что PRD, SRS и User Stories, поэтому идентификаторы во всех четырёх документах совпадают.</p>
{h2(1, "Пример сквозной цепочки")}
<div class="flow">
<div class="box"><b>G-2 · M-0</b>Студент понимает, что изучать дальше</div>
<div class="box"><b>F-7</b>Рекомендация следующего шага</div>
<div class="box"><b>US-6</b>Хочу рекомендацию с объяснением</div>
<div class="box"><b>{ex}</b>Не освоен, пререквизиты освоены, приоритет слабым местам</div>
<div class="box"><b>{", ".join(TC_OF[ex])}</b>Эталонные модели: рекомендован ожидаемый элемент</div>
<div class="box"><b>M-2</b>≥ 50% рекомендаций начаты</div>
</div>

{h2(2, "Матрица трассируемости")}
{table(["ID", "Требование", "Источник: User Story", "Источник: фича PRD", "Источник: цель PRD", "Проверка: тест-кейсы", "Проверка: метрика PRD", "Приоритет"],
       rtm_rows, ["7%", "22%", "12%", "10%", "10%", "17%", "12%", "10%"])}
<div class="callout"><div class="big">0</div><div><b>Сирот нет.</b> Требований: {len(REQS)} ({len(FR)} ФТ, {len(NFR)} НФТ); без источника: <span class="ok">{n_orph_up}</span>; без теста: <span class="ok">{n_orph_dn}</span>. Историй: {len(US)}, каждая ссылается на требования SRS. Тест-кейсов: {len(TC)}, каждый привязан к требованию. Все бизнес-цели и метрики PRD закрыты требованиями (раздел 3).</div></div>

{h2(3, "Покрытие бизнес-целей и метрик PRD")}
{table(["ID", "Цель или метрика", "User Stories", "Требования", "Как проверяется"],
       cover, ["7%", "38%", "17%", "19%", "19%"])}

{h2(4, "Тест-кейсы")}
{table(["ID", "Требование", "Шаги", "Ожидаемый результат", "Тип"],
       [(t[0], t[1], e(t[2]), e(t[3]), t[4]) for t in TC], ["8%", "9%", "38%", "33%", "12%"], idcols=(0, 1))}
"""

docs = [
    ("2.1_PRD", "2.1 PRD", "Knowledge Map · 2.1", "Product Requirements Document", "Зачем: проблема, цели, метрики, аудитория и границы MVP", prd, False),
    ("2.2_SRS", "2.2 SRS", "Knowledge Map · 2.2", "Software Requirements Specification", "Что делает система: функциональные и нефункциональные требования", srs, False),
    ("2.3_UserStories", "2.3 User Stories", "Knowledge Map · 2.3", "User Stories", "Сценарии глазами пользователя и критерии приёмки", us_doc, False),
    ("2.4_RTM", "2.4 RTM", "Knowledge Map · 2.4", "Requirements Traceability Matrix", "Контроль: от бизнес-цели до теста", rtm, True),
]

chrome = "google-chrome"
for name, label, kicker, title, sub, body, land in docs:
    html = page(label, kicker, title, sub, body, land)
    (SRC / f"{name}.html").write_text(html, encoding="utf-8")
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT / (name + '.pdf')}", (SRC / f"{name}.html").as_uri()],
                   check=True, capture_output=True)
    print("built", name)
