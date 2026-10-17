# Knowledge Map

Платформа для визуализации и персонализации обучения по университетским курсам. Интерактивная карта курса показывает студенту, что он уже освоил, где у него пробелы и что изучать дальше. Первый пилот проходит на курсе «Теория вероятностей».

Автор: Гоибов Дадоджон Абдуназарович. Курс «Промышленная разработка (Часть 2)», 2026.

## Документы

| Артефакт | Файл |
|---|---|
| Одностраничник | [docs/1.1_OnePager.pdf](docs/1.1_OnePager.pdf) |
| PRD | [docs/2.1_PRD.pdf](docs/2.1_PRD.pdf) |
| SRS | [docs/2.2_SRS.pdf](docs/2.2_SRS.pdf) |
| User Stories | [docs/2.3_UserStories.pdf](docs/2.3_UserStories.pdf) |
| RTM | [docs/2.4_RTM.pdf](docs/2.4_RTM.pdf) |

PDF собираются из единого источника `docs/src/data.py` командой `python3 docs/src/build.py`.

## Архитектура

| Артефакт | Файл |
|---|---|
| Схема C4 (Context и Container) | [docs/architecture/01_C4.md](docs/architecture/01_C4.md) |
| Контракт API (OpenAPI 3.0) | [docs/architecture/02_openapi.yaml](docs/architecture/02_openapi.yaml) |
| Модель данных | [docs/architecture/03_data-model.md](docs/architecture/03_data-model.md) |
| ADR-001. Стиль архитектуры | [docs/architecture/adr/ADR-001_architecture-style.md](docs/architecture/adr/ADR-001_architecture-style.md) |
| ADR-002. Хранилище | [docs/architecture/adr/ADR-002_storage.md](docs/architecture/adr/ADR-002_storage.md) |
| ADR-003. Интеграция с LLM | [docs/architecture/adr/ADR-003_llm-integration.md](docs/architecture/adr/ADR-003_llm-integration.md) |

Кратко: модульный монолит на FastAPI с отдельным процессом AI Worker, Web App на Next.js и React Flow, PostgreSQL как единое хранилище и очередь LLM-задач, Claude API для проверки развёрнутых ответов и разбора ошибок.

## Технологии (план)

- Frontend: Next.js, React, React Flow
- Backend: Python, FastAPI
- База данных: PostgreSQL
- AI: Claude API
