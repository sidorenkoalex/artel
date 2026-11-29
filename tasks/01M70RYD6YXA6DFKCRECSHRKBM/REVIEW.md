---
task: 01M70RYD6YXA6DFKCRECSHRKBM
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Команда suite-lock: внешний прогон под замком полных прогонов машины

## Фаза A: план
- Таблица покрытия PLAN закрывает требования 1–9; шаги размера MR (модуль
  замка, модуль команды, регистрация, тесты по ANSWER-1).
- Подход ложится на существующую архитектуру: готовые `suite_lock.acquire`/
  `release`/`describe`, `liveness.terminate_process_group`, таблица `artel.main`.
- «Влияние на систему» соответствует diff: тронуты `suite_lock.py`
  (новый вид, `reason` только у него), новый `suite_hold.py`, `artel.py`
  (справка, список модулей, таблица), два новых файла тестов задачи и карта.
  `acceptance.py`, `config.py`, `liveness.py` и прочие запрещённые SPEC модули
  не тронуты; существующие тесты не менялись. Откат — revert.
- REPORT по ANSWER-1 п. 1–4 есть, с адресами кода и тестами.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/suite_hold.py::cmd_suite_lock(argv) -> int`; синтаксис `--reason … [--limit …] -- <команда>` |
| 2 | OK | `acquire` без ожидания; занят — текст с `suite_lock.describe`, код 1, `release` сверяет pid (`suite_lock.py:191-196`) — чужой замок не трогается (AC-2 по всем четырём видам) |
| 3 | OK | `KIND_EXTERNAL`, `_payload` пишет `reason` только у внешнего вида, прежняя запись `suite-run` без `kind` побайтно прежняя; `describe` — «внешней команды «…» (pid N)»; `reason_text` — замена `\n`/`\r` пробелом, затем `[:200]` (ANSWER-1 п. 5) |
| 4 | OK | pid держателя — `os.getpid()` процесса `suite-lock`; `Popen(start_new_session=True, stdin=DEVNULL)`, вывод наследуется; код — код команды, отрицательный → `128 + номер` |
| 5 | OK | `limit_bound()` из констант в момент вызова; `<=0`, `> bound`, нечисловое — отказ до `acquire`; по пределу — `terminate_process_group` с паузой по умолчанию (ANSWER-1 п. 1), сообщение «предел N с истёк», код 124 |
| 6 | OK | `finally` → `release()` на всех исходах; `SIGINT`/`SIGTERM` — остановка группы и `128 + signum`; `OSError` запуска — код 127, замок снят |
| 7 | OK | нет `--`, пусто после `--`, пустое/пробельное `--reason`, `--reason` без значения, нет `--reason` — отказ `_parse` до взятия (код 2) |
| 8 | OK | строка в блоке «Команды:», описание модуля, запись таблицы `main`; в `_ROLE_ALLOWED_COMMANDS` нет — AC-9 зелёный |
| 9 | OK | тесты в `tests/test_01m70ryd6yxa6dfkcrecshrkbm_*.py`, у каждого «Ловит мутацию: …»; процесс — `sys.executable -c` с переназначенным `config.LOGS`; команда — настоящий процесс |

ANSWER-1: п. 1 — без своего `grace_sec` (`suite_hold.py::_stop`); п. 2 —
`test_sigint_stops_group_releases_lock_code_130`; п. 3 —
`test_explicit_limit_at_bound_runs_command`; п. 4 — `_parse`:
`not reason.strip()` + `test_blank_reason_refused_before_lock`; п. 5 — `reason_text`.

## Замечания
Замечаний уровня blocker/major нет. Наблюдения ниже — без требования правки
(поэтому не заведены в реестр): свойство в каждом случае держится иначе либо
риск пренебрежимо мал.

- наблюдение (minor) — `tests/test_01m70ryd6yxa6dfkcrecshrkbm_suite_lock_answer_process.py:205`
  — заявка «литералом 900 вместо констант … граница отклоняется» ловится
  не всегда: разность `d` берётся из `range(5, 2000)` без 900, и при `d < 900`
  (≈45 % прогонов, посчитано `python3 -c`) мутированная проверка `> 900`
  пропускает `--limit d` — тест зелёный. Ветвь `<` вместо `<=` ловится всегда.
  Свойство «граница из констант» детерминированно держит залоченный AC-5
  (`..._rules.py::test_ac5_…` — случаи `over` при `bound < 900` и `equal` при
  `bound > 900`), и `cmd_suite_lock` разбирает тем же `_parse`, что
  `refusal`, поэтому сторож не потерян. При случае — брать `d > 900`.
- наблюдение (minor) — `orchestrator/suite_hold.py:141-158` — узкие окна
  сигнала: `SIGTERM` между возвратом `Popen` и входом в `try` вокруг
  `proc.wait`, либо внутри ветки `except TimeoutExpired` до того, как `_stop`
  поставил `SIG_IGN`, уходит `_Signalled` мимо `_stop` — замок снимется,
  группа команды останется жить. Окна — несколько байткод-инструкций; класс
  последствия тот же, что принятый SPEC риск `SIGKILL` («Не входит»).

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: замечаний, требующих правки, нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q` по шести файлам:
  `tests/test_01m70ryd6yxa6dfkcrecshrkbm_suite_lock_command.py`,
  `..._suite_lock_rules.py`, `..._suite_lock_answer_process.py`,
  `..._suite_lock_answer_rules.py`, `tests/test_suite_lock.py`,
  `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` —
  59 passed, 11 subtests passed за 5.41 с.
- `artel.py plank-run 01M70RYD6YXA6DFKCRECSHRKBM` — отказ «планки нет: в
  источнике нет файлов test_*.py; pytest не запускался»: разовых тестов у
  задачи нет, все критерии — в долгоживущих файлах `tests/` (они прогнаны выше).
- `python3 -c` — доля разностей `d ≤ 900` в `range(5, 2000)` без 900 —
  0.449 (основание первого наблюдения). Временную мутацию `bound = 900`
  прогнать не дали: составная команда упёрлась в запрос подтверждения.
  Рабочая копия не менялась — `git status --short` пуст.
- `grep suite_hold docs/codebase-map.md` — новый модуль в карте есть.
- Прочитаны `orchestrator/liveness.py:118-154` (`terminate_process_group`:
  пауза по умолчанию 3 с, `SIGKILL` оставшимся) и `suite_lock.py:191-196`
  (`release` сверяет pid), чтобы проверить требования 2, 5 и 6.

## Предложения системе
- `plank-run` на задаче, у которой все критерии ушли в долгоживущие `tests/`,
  отвечает отказом «планки нет», и ревьюверу непонятно, штатное ли это
  состояние; стоит писать в выводе, где лежат долгоживущие файлы задачи
  (`orchestrator/plank_run.py`).
