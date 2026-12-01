---
task: 01M8RVD3ATST7NS041NSE3WMXF
type: review
author_role: reviewer
status: changes_requested
iteration: 1
schema_version: 5
---

# REVIEW: amend-tests в общем файле модуля и флаг --accept-module-code (Т6а-2)

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–9 привязаны к шагам 1–3; шаги —
  единицы размера MR (guard / artel.py / amend.py / карта).
- Подход (одна функция обзора `_review_shared` до первой записи, итог
  именованным аргументом `shared=` в прежние пути записи) не конфликтует с
  архитектурой: закрытые функции требования 9 сохранили имена и подписи,
  новые аргументы — именованные с дефолтом.
- «Влияние на систему» совпадает с diff: изменены только
  `orchestrator/amend.py`, `orchestrator/artel.py`, `scripts/guard.py`
  (в пределах требования 7: тело `code_outside_tests_digest` +
  `normalize_ast_dump` + её закрытый помощник `_normalize_dump_segment` и
  две регулярки), `docs/codebase-map.md`. Файлы «только чтение» не тронуты.
  Откат — revert merge-коммита, новых хранилищ нет.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_shared_paths` по перечню функций на обеих формах лока; чужая функция — с головой (рабочая копия) / с базой (`--from-branch`); блобы — `acceptance_gates.blob_bytes` через `_blob_if_present`; потерянная строка — отказ (`_present_on_new_head`); сужение отказа «за пределами» только на `shared_changed`. |
| 2 | OK | `_print_shared` (обе строки), `_shared_note` + `_functions_note` в детали «правка планки». |
| 3 | OK | artel.py передаёт `accept_module_code=True` только при флаге; справка и описание названы. `needs_flag`: `--from-branch` — находка (а) на голове; рабочая копия — (а) на голове И правка по байтам рабочей копии. Отказ `_refuse_module_code_flag` — до записей, по строке на файл, журнал называет все файлы. |
| 4 | OK | Формат строк Т6а-1, обе суммы — `code_outside_tests_digest`, присутствие в базе — `ls_tree_files`; перечень в `own_rels` (ручная правка — отказ, отсутствие — не удаление, копия на голове документов заменяется). |
| 5 | реализовано не так (частично) | Сбор/прогон узлов `путь::функция`, отказ незакоммиченной правки вне `long_diverged`, `shared_diverged` снимает «нет расхождения», «нет изменений» из рабочей копии — OK. Трассируемость по текстам функций задачи общего файла — только в форме из рабочей копии; в `--from-branch` тексты не учитываются вовсе — R1-F1. |
| 6 | OK | Повтор `def` функции задачи — отказ с файлом и идентификатором в `_review_shared`. |
| 7 | OK | `normalize_ast_dump` публичная, `code_outside_tests_digest` зовёт её, второй реализации нет; на 3.13 тождественна (корпус репозитория, см. «Проверено исполнением»). |
| 8 | OK | Без общих файлов `review is None`, перечня кода вне функций нет (тест). |
| 9 | OK | Имена/подписи закрытых функций сохранены; `_check_code_head_long_lived` лишь вынес статические проверки в `_refuse_code_head_static`. |

## Замечания

- major — orchestrator/amend.py:1844-1846 (`_cmd_amend_tests_from_branch`) —
  требование 5 («трассируемость считается по тексту функций задачи общего
  файла») в форме `--from-branch` не выполнено: в
  `_branch_traceability_errors` идёт только `_trace_sources(head_files, rule)`
  (долгоживущие файлы перечня файлов), `review.trace` не передаётся, хотя
  `_review_shared` его считает. Сценарий (воспроизведён зондом на песочнице
  `AmendSharedSandbox`): лок только с планкой, SPEC несёт AC-1 и AC-2,
  планка покрывает AC-1, AC-2 покрыт лишь функцией задачи общего файла
  (`test_ac2_covered`, добавлена в общий файл). Форма из рабочей копии
  проходит, `--from-branch` с той же правкой, закоммиченной на кодовой
  ветке, отказывает «трассируемость AC нарушена: AC-2: нет теста». Та же
  поломка — у пути восстановления: `_recovery_exit` прямо советует
  `--from-branch`, и задача, чьи критерии покрыты функциями общего файла
  (такие локи начнёт порождать Т6в), на нём застрянет. Залоченный тест
  трассируемости гоняет только форму из рабочей копии, поэтому планка
  зелёная. Предложение: добавить `review.trace` (при `review is not None`)
  к `extra_sources` вызова `_branch_traceability_errors`; закрыть свойство
  тестом в `tests/` (обе формы, AC покрыт только функцией общего файла) —
  вне залоченных файлов задачи, с заявкой «Ловит мутацию: `--from-branch`
  не учитывает тексты функций общего файла — отказ по трассируемости».

- minor — orchestrator/amend.py `_review_shared` (вызов
  `module_code._file_findings`) — команда опирается на закрытую функцию
  модуля «только чтение»; PLAN честно называет риск (сломается громко,
  `TypeError`). Предложение не обязательно: при следующей правке
  `module_code` Оператором — публичная обёртка находок по байтам.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | fixed | orchestrator/amend.py:1844-1846 | `--from-branch` не учитывает тексты функций задачи общего файла (`review.trace`) в трассируемости | критерий, покрытый только функцией общего файла, — ложный отказ «AC-n: нет теста» в `--from-branch` и в пути восстановления после сбоя между записями | fixed (developer, итерация 2): `_cmd_amend_tests_from_branch` передаёт `review.trace` (при `review is not None`) в `extra_sources` `_branch_traceability_errors` — тот же источник, что у формы из рабочей копии; тест `tests/test_amend_shared_traceability.py` (обе формы команды × обе формы лока, 4 случая), мутация «снят `review.trace`» краснит оба случая `--from-branch` |

(minor про `_file_findings` в реестр не заносится: не блокирует и не требует
правки в этой задаче.)

## Вердикт
changes_requested — исправить R1-F1 (трассируемость `--from-branch` по
функциям задачи общего файла) и закрыть его тестом в `tests/`.

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py` — 39 passed (249 с).
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8rvd3atst7ns041nse3wmxf_normalize_dump.py tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py tests/test_01m8rmm0e4vhef5cdce1nrey70_outside_digest.py` — 89 passed: суммы залоченных тестов Т6а-1 прежние на 3.13.12.
- `python3 -m pytest -p no:cacheprovider -q tests/test_amend_long_lived.py tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py tests/test_amend.py` — 64 passed, 9 subtests passed.
- `artel.py plank-run 01M8RVD3ATST7NS041NSE3WMXF` — отказ «планки нет» (в зафиксированной планке нет `test_*.py`; тесты задачи — долгоживущие файлы `tests/`, прогнаны выше).
- Нормализация на корпусе: для всех 1058 разбираемых `*.py` рабочей копии `normalize_ast_dump(ast.dump(t)) == ast.dump(t)` и `normalize_ast_dump(ast.dump(t, show_empty=True)) == ast.dump(t)` (форма с пустыми списками и `type_params=[]`, как в 3.12) — 0 расхождений.
- Временная мутация `needs_flag = False` (форма из рабочей копии) — `test_ac2_worktree_committed_helper_edit_needs_flag[long|plank]` красные; код возвращён `git checkout`.
- Временная мутация: снят вызов `_refuse_dirty_shared` — `test_ac2_from_branch_dirty_shared_file_refused[long|plank]` красные; код возвращён.
- Зонд R1-F1 (временный `tests/test_zz_review_probe.py` на `AmendSharedSandbox`, убран `artel.py task-rm`): форма из рабочей копии — проходит, `--from-branch` — `SystemExit … трассируемость AC нарушена: AC-2: нет теста`.
- `python3 scripts/codebase_map.py` + `git diff` — расхождение только в `built_at_sha`, карта свежа; файл возвращён.

## Предложения системе
- Время долгоживущего файла задачи `tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py` — 74 с (порог 60 с): 39 случаев на настоящем git × две формы лока. Файл залочен, разработчик его не правит; класс «двойная параметризация форм лока на песочнице git» стоит учитывать при задании критериев (SPEC велел гонять каждый случай на обеих формах).
- Залоченный тест трассируемости AC-1 SPEC ставил только на форму из рабочей копии, хотя требование 5 общее для обеих форм — пробел в критерии пропустил R1-F1 мимо зелёной планки. Аналитику: свойство, заявленное для «обеих форм», — критерий на обе формы.
