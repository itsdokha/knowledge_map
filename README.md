# Knowledge Map

[![CI/CD](https://github.com/itsdokha/knowledge_map/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/itsdokha/knowledge_map/actions/workflows/ci.yml)

Платформа для визуализации и персонализации обучения по университетским курсам. Интерактивная карта курса показывает студенту, что он уже освоил, где у него пробелы и что изучать дальше. Первый пилот проходит на курсе «Теория вероятностей».

Автор: Гоибов Дадоджон Абдуназарович. Курс «Промышленная разработка (Часть 2)», 2026.

## MVP: первая итерация

Студент регистрируется, проходит диагностику по разделу курса «Теория вероятностей», сразу видит результат и решение каждого задания, а затем получает карту курса с состоянием каждой темы и рекомендацию, что изучать дальше.

### Запуск

Нужны Python 3.12 и Node.js 18+.

```bash
./run.sh
```

Скрипт при первом запуске сам ставит зависимости и собирает фронтенд, затем поднимает API на `:8000` и веб-приложение на http://localhost:3000. Демо-курс (2 раздела, 11 тем, 6 понятий, знаний, умений и навыков, 28 заданий) загружается в базу автоматически из `backend/data/probability_theory.json`.

Тесты бэкенда:

```bash
cd backend
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

### Что входит в первую итерацию

| Требование | Что сделано |
|---|---|
| FR-1 | Регистрация и вход по email и паролю, пароль хранится как scrypt-хеш с солью |
| FR-2 | Загрузка модели курса из JSON (элементы из CSV тоже разбираются), проверка на циклы с номером строки, файл с ошибкой отклоняется целиком |
| FR-4, FR-5 | Задания с выбором варианта и числовым ответом с допуском; диагностика раздела из 10–15 заданий, по каждой теме хотя бы одно |
| FR-6 | Результат и эталонное решение сразу после ответа |
| FR-7 | Состояние элемента по последним 5 попыткам, 4 состояния |
| FR-8 | Интерактивная карта (React Flow), карточка элемента с учтёнными попытками, применённым правилом, пререквизитами и зависимыми элементами |
| FR-9 | Следующий шаг с текстом причины и кнопкой «Начать» |
| FR-11 | Журнал событий: регистрация, завершение диагностики, показ и начало рекомендации |
| NFR-4 | Студент не видит чужие попытки (403), импорт курса доступен только администратору |
| NFR-5 | Состояния различимы без цвета: ✓, ½, !, ○ |

Отложено на следующие итерации: функции с LLM (FR-3, развёрнутые ответы в FR-6, FR-10) и AI Worker, интерфейс администратора, PostgreSQL на сервере. Локально используется SQLite; адрес базы задаётся переменной `DATABASE_URL`, для PostgreSQL нужно дополнительно установить драйвер `psycopg`.

### Структура

```
backend/    FastAPI, модульный монолит: auth, course, tasks, progress, recommendations, events
frontend/   Next.js, React Flow: вход, разделы, диагностика, карта, практика
docs/       документы проекта и архитектура
```

## CI/CD

Workflow [CI/CD](.github/workflows/ci.yml) запускается для каждого pull request и при push в `main`:

1. `lint` проверяет Python-код командами `ruff check` и `ruff format --check`.
2. `test` запускает pytest с покрытием. JUnit XML и coverage XML доступны на странице запуска в разделе **Artifacts** как `backend-test-reports`, даже если тесты завершились ошибкой.
3. `frontend` устанавливает зависимости через `npm ci` и запускает `npm run build`. В `frontend/package.json` пока нет отдельных команд lint или test.
4. `build-image` после `lint` и `test` собирает Docker-образ бэкенда. Для pull request он только проверяет сборку; для `main` публикует образ с тегом из первых семи символов SHA коммита в [GitHub Packages](https://github.com/itsdokha/knowledge_map/pkgs/container/knowledge_map) (`ghcr.io/itsdokha/knowledge_map:<sha>`).
5. `deploy-staging` только для `main` запускает опубликованный образ во временном контейнере на GitHub Actions runner и с повторными попытками проверяет `GET /health`. Контейнер удаляется после проверки; это проверка развёртывания, а не постоянно работающий сервер.
6. `release-production` только для `main` после успешной проверки staging помечает тот же образ тегом `stable`. Джоб привязан к environment `production` и ждёт ручного подтверждения, если оно настроено в репозитории.

Перед первым выпуском включите GitHub Actions в репозитории, если они отключены. В **Settings → Environments** создайте `production` и добавьте **Required reviewers**: это обязательная настройка для ручного подтверждения, сам workflow не может её установить. После успешного staging откройте запуск workflow в **Actions**, нажмите **Review deployments** и подтвердите `production`. Проверьте в настройках репозитория и пакета, что `GITHUB_TOKEN` имеет доступ к публикации и чтению образа в GHCR. Дополнительные секреты не нужны.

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
