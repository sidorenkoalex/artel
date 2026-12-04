---
task: 01M91E2HJ8ZD6YMBJQRVQWZZN1
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: doctor — давность зелёного прогона канарейки с ожидаемой эскалацией

## Фаза A: план
- Таблица покрытия PLAN.md полна: требования 1–7 привязаны к шагам 1–4.
- Шаги размером с MR: константа, функция, экспорт, место в `all_checks`, карта.
- Конфликта с архитектурой нет. Образец — `check_model_tariff_freshness`: строгое `>`, только `warn`. Чтение идёт через фасад `doctor.store`/`doctor.config`, как у соседних проверок.
- «Влияние на систему» совпадает с diff: 4 файла кода, 2 файла тестов test_author, карта. `pin.py`, `store.py` и `canary.py` не тронуты.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `CANARY_ESCALATION_CHECK = "canary-escalation-template"` в `canary_pool.py`, экспорт в `doctor/__init__.py:164`; в `cli.py:280` строка идёт сразу за `check_canary_trigger(conn)` |
| 2 | OK | Сигнатура `(conn, now: datetime \| None = None) -> doctor.Check`; `None` → `datetime.now(timezone.utc)`; в `all_checks` вызывается без `now` |
| 3 | OK | `doctor.store.green_canary_runs(conn, doctor.config.CANARY_DEFAULT_SET)` отбирает green+default, SQL сортирует `created_at DESC, id DESC` (`store.py:2167`); проверка добавляет фильтр `expected_escalation == "yes"` и пропускает дату, не прочитанную `strptime` (`ValueError`; `None` → `""`). Берётся первая засчитанная строка, то есть самая свежая |
| 4 | OK | `config.py:595` `CANARY_ESCALATION_MAX_AGE_DAYS = 14` сразу после `CANARY_MAX_MERGES_SINCE_GREEN`; в комментарии ADR-0019 п.2, ответ 19 от 04.12.2026 и пометка о классе «лимит». Константа читается при каждом вызове через `doctor.config` |
| 5 | OK | Нет строк — `warn` с «ни разу», командой и меткой шаблона. Срок проверяется по `age > timedelta(days=limit)` на полных моментах. Текст называет `created_at`, `title`, целые сутки (`max(age.days, 0)`) и предел; в `warn` добавлена команда `--template <title>`. Отрицательный возраст даёт `ok`; `fail` не выдаётся |
| 6 | OK | Алерта и записи в базу нет; лениво заводятся только таблицы внутри `green_canary_runs` |
| 7 | OK | diff не трогает `pin.py`, `store.py`, `canary.py` и `check_canary_trigger`. В тестах только добавлены методы, существующие строки не менялись (diff `tests/` — одни `+`) |

## Замечания
Нет замечаний blocker/major/minor.

Наблюдение без замечания: `ORDER BY created_at DESC` сортирует строки. Нечитаемое значение (кириллица) поэтому встаёт выше цифровых дат и пропускается циклом — AC-3 это и проверяет. Строки с читаемыми датами разного вида в базе не встречаются: все пишет `store.now()` в одном формате.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Реестр пуст: замечаний в этой итерации нет, прошлых итераций не было.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_doctor_canary_pool.py tests/test_doctor.py -p no:cacheprovider -q` — 135 passed, 3 subtests passed (35.9 с).
- `artel.py plank-run 01M91E2HJ8ZD6YMBJQRVQWZZN1` — отказ «планки нет: в источнике нет файлов test_*.py». Все AC-1…AC-5 — долгоживущие методы в `tests/`, их прогнала команда выше.
- Временные мутации `orchestrator/doctor/canary_pool.py`. Скрипт вносил по одной, гонял `-k "ac1 or ac2 or ac3 or ac4 or ac5"` и возвращал файл; после прогона `git status` чист. Исходы:
  - `>=` вместо `>` — 1 failed;
  - метка не учитывается — 2 failed;
  - литерал `14` вместо `doctor.config` — 1 failed;
  - `except KeyError` вместо `ValueError` (нечитаемая дата роняет проверку) — 1 failed;
  - набор `c-other` вместо набора по умолчанию — 4 failed;
  - `datetime.now()` без пояса — 1 failed.

  Каждую мутацию ловит тест, чья заявка «Ловит мутацию» её называет.
- `git diff 14cc695...HEAD --stat -- docs/codebase-map.md` — карта обновлена в ветке (+2/−1).

## Предложения системе
- `artel.py plank-run` при задаче, где все AC — долгоживущие тесты в `tests/`, отвечает отказом «планки нет». Ревьюверу стоит знать это заранее, например одной строкой в брифе или скиле review-checklist: «AC только в tests/ — прогоняй файлы tests/ задачи».
- Песочница Bash отклоняет heredoc и `sed` с `["…"]` («brace with quote character»). Для временных мутаций пришлось писать скрипт через Write в каталог документов и убирать его `task-rm`. В review-checklist (приём «временная мутация») стоит назвать этот путь явно.
