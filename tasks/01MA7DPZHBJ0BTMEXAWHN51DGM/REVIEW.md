---
task: 01MA7DPZHBJ0BTMEXAWHN51DGM
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Ручные пометки из markers.py в обеих формах amend-tests

## Соответствие SPEC

Фаза A: таблица PLAN покрывает требования 1–4; три шага проверяемы и соответствуют единой поверхности решения и двум формам команды. Подход совместим с архитектурой; влияние и откат описаны. Фаза B: прочитаны обе части пакета и весь diff; прежние тесты, общий guard, приёмка, профиль и полномочия не изменены.

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Все подтверждённые основания сверяются между тремя снимками; обе формы подключены до записи лока. Проверяется сохранение обязательного manual по штатному разбору. |
| 2 | OK | tokenize выделяет настоящие корневые комментарии без исполнения; исключение не расширено на функции, помощники, вложенные файлы, другие категории и профили. Проверяются конфликты, прежнее тестовое покрытие и неподтверждённые источники. |
| 3 | OK | Прежние тесты и утверждения не менялись. Сохранены сбор, прогон, группы, полномочия и фиксация; регрессии трёх файлов amend прошли. Карта соответствует коду. |
| 4 | OK | Протокол AC-6 привязан к текущему коду; независимый plank-run: 44 passed. Покрыты обе формы, два ручных номера, конфликт причин, утрата теста, затенение литералом, ссылки и D4 без разовых тестов. |

## Замечания

Замечаний нет.

## Реестр замечаний

Записей нет.

## Вердикт

approved — требования SPEC выполнены, blocker/major не обнаружены. Обе фазы review-checklist завершены; код и тесты ревьювер не менял.

## Проверено исполнением

Исполнитель — ревьювер; HEAD `5e6436b5aa821c05470012d9538d63c7ac490177`, база `3716b67587e8b728126df41d800467803440d8f8`, исходное дерево чистое. Приложений PLAN к защищённым путям нет. Полный набор в шаге не запускался.

- `python3 -m pytest tests/test_amend_manual_markers.py -p no:cacheprovider -p timeout -o timeout=120 -q` — 55 passed, 13.32s, код 0; внешний предел команды 180 секунд.
- `python3 -m pytest tests/test_amend.py tests/test_amend_long_lived.py tests/test_amend_shared_traceability.py -p no:cacheprovider -p timeout -o timeout=120 -q` — 52 passed, 9 subtests passed, 237.43s, код 0; внешний предел команды 600 секунд.
- SHA256 реализации `e20acef2027b4a093165b2bf1d399d9e9129020394cdf0f72930639fbeed2f9b`, долгоживущего модуля `bc2287012f804859a6b5c25499dba943d33c7116649fe5af72572333d4b75638`, планки `_manual_stand.py` `7104182e116cbbac9a03037ff668dc903c6a71f8adb70a349fed7c720f9b5ed3`, `test_amend_manual_markers_stand.py` `48085cb666cf0ea18bdee5540846ee953a995a724015d40c95021507c9077fbe` и AC6-protocol.json `ebf875f485d4c6dec098c96e97e3c9e773828bac539cd975fe2709492a3f18c5` совпали с PLAN. Все 44 поля uncommitted_diff протокола совпали с `git diff 16e373451b996dbd4ac176aa2adcdbf75dca452f HEAD -- orchestrator/amend.py`.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7DPZHBJ0BTMEXAWHN51DGM test_amend_manual_markers_stand.py` — 44 passed, 171.59s (сводка раннера 171.04s), код pytest и команды 0; внешний предел 600 секунд. Выкладка задачи после завершения отсутствует, `git status --short` пуст.
- `codebase_map.build_text(Path.cwd(), "review")` в памяти и сравнение через `content_without_sha` — карта совпадает без built_at_sha; файлы не записывались. `git diff --check 3716b67587e8b728126df41d800467803440d8f8...HEAD` — код 0.

- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py guard 01MA7DPZHBJ0BTMEXAWHN51DGM REVIEW.md` — GUARD: ок, код 0.

Точечные чтения сверх пакета нужны для проверки интеграции: `fsm_autogate.py:140–245`, `advance_gates/acceptance.py::long_lived_targets/long_lived_texts` и `guard.py::qualified_function_text` подтверждают состав, порядок и границы источников; окружающие вызовы amend подтверждают положение проверки до фиксации. Регламент дополнительных проверок и доказательств прочитан в docs/operator-session.md. Новый долгоживущий модуль соответствует первому написанию планки по SPEC: AC-1–AC-3 проверяют поверхность решения, AC-4/AC-5 — ровно два сценария по двум формам. Заявки мутаций соответствуют наблюдаемым утверждениям. Прежние tests/ не менялись; дополнительных тестов и предложений их правки нет; отдельная выписка состава лока не требуется.

## Предложения системе

Новых наблюдений нет.
