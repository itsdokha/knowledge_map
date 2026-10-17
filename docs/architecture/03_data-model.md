# Модель данных

Knowledge Map, версия 1.0, 17.10.2026. Автор: Гоибов Дадоджон Абдуназарович.

Хранилище: PostgreSQL 16, одна база. Обоснование выбора в [ADR-002](adr/ADR-002_storage.md).

## Схема сущностей

```mermaid
erDiagram
    USERS ||--o{ ATTEMPTS : "делает"
    USERS ||--o{ ELEMENT_STATES : "имеет"
    USERS ||--o{ EVENTS : "порождает"
    COURSES ||--o{ COURSE_ELEMENTS : "содержит"
    COURSES ||--o{ MATERIALS : "имеет"
    COURSE_ELEMENTS ||--o{ COURSE_ELEMENTS : "родитель"
    COURSE_ELEMENTS ||--o{ DEPENDENCIES : "зависит от"
    COURSE_ELEMENTS ||--o{ TASK_ELEMENTS : "проверяется"
    TASKS ||--o{ TASK_ELEMENTS : "привязано к"
    TASKS ||--o{ ATTEMPTS : "получает"
    COURSE_ELEMENTS ||--o{ ELEMENT_STATES : "состояние"
    ATTEMPTS ||--o| LLM_JOBS : "проверка"
    MATERIALS ||--o| LLM_JOBS : "черновик"

    USERS {
        uuid id PK
        text email UK
        text password_hash "argon2, NFR-4"
        text role "student, admin"
        timestamptz created_at
    }
    COURSES {
        uuid id PK
        text title
    }
    COURSE_ELEMENTS {
        uuid id PK
        uuid course_id FK
        text type "section, topic, concept, knowledge, ability, skill"
        text title
        text description
        uuid parent_id FK
        text status "draft, published, FR-3"
    }
    DEPENDENCIES {
        uuid element_id PK, FK
        uuid prerequisite_id PK, FK
    }
    TASKS {
        uuid id PK
        text type "choice, numeric, essay"
        jsonb body "условие, варианты"
        jsonb answer_key "ключ, эталон, допуск, рубрика"
        text reference_solution
    }
    TASK_ELEMENTS {
        uuid task_id PK, FK
        uuid element_id PK, FK
    }
    ATTEMPTS {
        uuid id PK
        uuid user_id FK
        uuid task_id FK
        jsonb answer
        text status "checked, pending"
        text result "correct, partial, incorrect"
        numeric score "1, 0.5, 0"
        text explanation
        uuid idempotency_key UK
        timestamptz created_at
    }
    ELEMENT_STATES {
        uuid user_id PK, FK
        uuid element_id PK, FK
        text state "not_studied, partially_mastered, mastered, weak"
        int attempts_used
        numeric correct_share
        text rule "текст применённого правила, FR-8"
        timestamptz updated_at
    }
    LLM_JOBS {
        uuid id PK
        text kind "check_answer, explain_error, course_draft"
        uuid attempt_id FK
        uuid material_id FK
        text status "queued, running, done, failed"
        int tries
        timestamptz run_after
        text error
    }
    MATERIALS {
        uuid id PK
        uuid course_id FK
        text file_path "путь в файловом хранилище"
        int size_bytes "до 20 МБ, FR-3"
    }
    EVENTS {
        bigint id PK
        uuid user_id FK
        text type "registered, diagnostic_finished, recommendation_shown, recommendation_started"
        jsonb payload
        timestamptz created_at
    }
```

## Сущности

| Сущность | Что хранит | Основание |
|---|---|---|
| `users` | Учётная запись и роль; пароль только в виде хеша с солью | FR-1, NFR-4 |
| `courses`, `course_elements` | Курс и его элементы шести типов с иерархией через `parent_id`; черновик AI не виден студентам, пока `status = draft` | FR-2, FR-3 |
| `dependencies` | Рёбра графа «элемент зависит от пререквизита» | FR-2, FR-8, FR-9 |
| `tasks`, `task_elements` | Задания трёх типов и их привязка минимум к одному элементу | FR-4 |
| `attempts` | Каждый ответ студента с результатом и баллом 1, 0,5 или 0; `idempotency_key` защищает от дублей при повторе запроса | FR-6, FR-7 |
| `element_states` | Готовое состояние элемента для студента и текст правила, по которому оно получено | FR-7, FR-8, NFR-1 |
| `llm_jobs` | Очередь задач для AI Worker с числом попыток и временем следующего запуска | FR-3, FR-6, FR-10, NFR-2 |
| `materials` | Метаданные загруженных лекций; сам файл лежит в файловом хранилище | FR-3 |
| `events` | Журнал событий для метрик M-2 и GR-1 | FR-11 |

Число LLM-запросов студента за сутки (лимит 50, NFR-6) считается запросом к `llm_jobs` по студенту за текущие сутки, отдельная таблица не нужна. В тексте, который уходит в LLM, нет email, имени и id пользователя (NFR-4), поэтому `llm_jobs` хранит только ссылку на попытку, а не данные пользователя.

## Как данные пишутся

| Операция | Что происходит | Транзакция |
|---|---|---|
| Загрузка модели курса (FR-2) | Файл разбирается в памяти API, проверяется на циклы поиском в глубину, затем все элементы и связи вставляются одной транзакцией | Одна; при ошибке откат, модель не меняется (TC-2.2) |
| Ответ с автопроверкой (FR-6) | Вставка в `attempts`, пересчёт `element_states` для элементов задания по последним 5 попыткам | Одна, вместе с ответом 201 |
| Развёрнутый ответ (FR-6, NFR-2) | Вставка в `attempts` со статусом `pending` и в `llm_jobs` | Одна; задача не может потеряться без попытки и наоборот |
| Проверка AI Worker | Worker берёт задачу через `SELECT ... FOR UPDATE SKIP LOCKED`, вызывает LLM, обновляет `attempts` и `element_states` | Одна на задачу; при сбое LLM `tries + 1`, `run_after` сдвигается не больше чем на 10 минут |
| События (FR-11) | Вставка в `events` в той же транзакции, что и действие | Общая с действием |

## Как данные читаются

| Запрос | Как выполняется | Ограничение |
|---|---|---|
| Карта курса (FR-8) | Три запроса по индексам: элементы курса (`course_id`), зависимости курса, `element_states` студента. Граф до 300 элементов собирается в памяти API | NFR-1: p95 не более 500 мс |
| Следующий шаг (FR-9) | Вычисляется в памяти по уже загруженному графу и состояниям, без отдельного запроса к БД | NFR-1 |
| Карточка элемента (FR-8) | Последние 5 попыток студента по заданиям элемента через `task_elements`, индекс `attempts (user_id, task_id, created_at)` | NFR-1 |
| Метрики (M-2, GR-1) | Агрегирующие запросы к `events` по типу и времени | Выполняются вручную, не в пользовательском пути |

Состояние элемента хранится готовым в `element_states`, а не считается при каждом открытии карты: карта читается намного чаще, чем студент отвечает на задания, а пересчёт затрагивает только элементы одного задания.

## Объём данных на пилоте

Пилот проходит на одном курсе «Теория вероятностей»: до 300 элементов (NFR-1), до 50 одновременных пользователей (NFR-1), порядка сотни студентов. Даже при 100 попытках на студента это около 10 тысяч строк в `attempts` за пилот. Такой объём не требует шардирования, реплик и кэша; достаточно индексов и ежедневной резервной копии `pg_dump`.

## Миграции

Схема меняется только миграциями Alembic, которые хранятся в репозитории вместе с кодом и применяются при развёртывании.
