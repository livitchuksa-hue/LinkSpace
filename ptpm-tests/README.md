# ptpm-tests — автоматизированные тесты Linkspace

Набор автотестов для backend-приложения **Linkspace** (Spring Boot REST API),
выполненный в рамках предмета «Поддержка и тестирование программных модулей».

Тесты написаны на **Python 3** со стандартным модулем `unittest` и библиотекой
`requests` и проверяют API `http://127.0.0.1:8080/api` «черного ящика»:
ожидаемое поведение задается по контракту, реализация не подменяется.

## Структура проекта

```text
ptpm-tests/
├── linkspace_api/
│   ├── __init__.py
│   └── client.py        # REST-клиент Linkspace (аналог Page Object:
│                        # тесты не работают с requests напрямую)
├── tests/
│   ├── base.py          # базовый TestCase: helpers, cleanup, пропуск
│                        # тестов при недоступном backend
│   ├── test_objects.py       # /api/objects — CRUD, валидация, позиции, open
│   ├── test_connections.py   # /api/connections — CRUD, дубли, каскадное удаление
│   ├── test_regions.py       # /api/regions — CRUD, нормализация shape
│   ├── test_settings.py      # /api/settings — key-value хранилище
│   └── test_error_handling.py# контракт ошибок, malformed-ввод
├── .runtime/            # рабочая папка backend для тестов (своя БД)
├── requirements.txt
└── README.md
```

## Покрытие

| Файл | Тестов | Что проверяет |
|------|--------|---------------|
| test_objects.py | 36 | Создание всех 4 типов, эхо полей, trim/null-нормализация, обязательность title/type/path/url, валидация типов и URL, координаты, теги/preview JSON, метаданные файлов, timestamps, position, markOpened, сохранение lastOpenedAt при update, удаление, 404 |
| test_connections.py | 22 | CRUD, подпись/цвет, self-connection → 400, дубликат пары в обоих направлениях → 400, несуществующие концы → 404, update с той же парой, каскадное удаление связей при удалении объекта |
| test_regions.py | 16 | CRUD, дефолт/нормализация shape (регистр, неизвестные → polygon), обязательность name, coordinates дословно, zIndex |
| test_settings.py | 12 | getAll/getByKey/upsert/delete, перезапись, персистентность JSON, обязательность value, unicode, идемпотентное удаление |
| test_error_handling.py | 11 | Схема ошибок {timestamp,status,error,message}, 400/404/415, битый JSON, неверный Content-Type, нечисловой id, массив вместо объекта, лишние поля, длинный title |
| **Итого** | **97** | |

Каждый тест независим: сущности создаются внутри теста и удаляются в `tearDown`.

## Как запустить

### 1. Поднять backend

Нужен JDK 17+ и собранный jar (`backend/target/*.jar`).
Тесты используют **отдельную БД** — backend запускается с рабочей папкой
`.runtime`, чтобы не трогать боевую `linkspace.db`:

```powershell
cd ptpm-tests\.runtime
java -jar ..\backend\target\linkspace-backend-0.1.0-SNAPSHOT.jar
```

Если `java` не в PATH — указать полный путь, например
`D:\Backup-Linkspace\jdk-25\bin\java.exe`.

Проверка: `curl http://127.0.0.1:8080/api/objects` → `[]`.

### 2. Установить зависимость и запустить тесты

```powershell
cd ptpm-tests
pip install -r requirements.txt
python -m unittest discover -s tests -t . -v
```

Если backend не запущен — все тесты корректно пропускаются (SkipTest).
URL API можно переопределить переменной `LINKSPACE_API_URL`.

## Найденные и исправленные дефекты

Прогон тестов выявил реальные баги backend; все они **исправлены**
(коммит в репозитории Linkspace), после чего набор зеленый:

| # | Дефект | Проявление | Исправление |
|---|--------|-----------|-------------|
| 1 | `zIndex` терялся при сериализации/десериализации | Jackson «mangles» `getZIndex` → `"zindex"`: поле приходило в запросе, но игнорировалось, в ответе ключ был `zindex`, frontend читал `zIndex` → z-order молча не работал | `@JsonProperty("zIndex")` на геттерах/сеттерах моделей и DTO |
| 2 | Spring MVC-исключения падали в 500 | Битый JSON → 500 (нужно 400); text/plain → 500 (нужно 415); `/objects/abc` → 500 (нужно 400); неизвестный путь → 500 (нужно 404) | Добавлены обработчики `HttpMessageNotReadableException`, `MethodArgumentTypeMismatchException`, `HttpMediaTypeNotSupportedException`, `NoResourceFoundException` в `GlobalExceptionHandler` |

Измененные файлы backend: `model/{InformationObject,Connection,Region}.java`,
`dto/{ObjectRequest,ObjectResponse,ConnectionRequest,RegionRequest}.java`,
`exception/GlobalExceptionHandler.java`.

## Связь с лабораторными по ПТПМ

- **ЛР2 (юнит/функциональное тестирование)** — 97 тестов покрывают все
  ветвления валидации сервисов через публичный API.
- **ЛР3 (интеграционное тестирование)** — тесты работают против реального
  backend + SQLite end-to-end (запрос → сервис → репозиторий → БД → ответ).
- **ЛР5 (тестирование + данные)** — проверки персистентности настроек и
  каскадного удаления имитируют работу с БД.
- **ЛР6 (UI)** — не применимо: приложение на Electron, API-тесты покрывают
  бизнес-логику; при необходимости можно добавить Selenium поверх
  browser-режима (`npm run dev`).
