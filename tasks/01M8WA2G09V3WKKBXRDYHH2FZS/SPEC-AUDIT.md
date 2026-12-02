---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success, tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry; в) пути-признаки (тесты): tests/fixtures.py, tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py, tests/test_artifact_branch.py, tests/test_artifact_branch_push.py, tests/test_artifact_branch_server_retry.py, tests/test_auto.py, tests/test_auto_cycle.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: 37de4a7c57c67cf8c881d05452dbf71311dfc8f0
schema_version: 5
---

# SPEC-AUDIT: отказ серверной проверки при отправке документов — своя причина и остановка на повторе

Четвёртый аудит. Проверена редакция SPEC после решения Оператора на гейте SPEC №3.
Решения №1.1–1.6, №2.1–2.2, №3.1–3.2 исполнены в SPEC. Мандат тестов есть в ANSWER-2.

## ТЗ и SPEC

Требования 1–9 ТЗ перенесены в SPEC (требования 1–9). Отличия от ТЗ все обоснованы:
- публичные имена `classify_push_failure` и `journal_push_outcome` — ANSWER-1, «Решённое без вопроса»;
- закрытое имя `_classify_push_failure` сохраняется — решение №1.1;
- требование 9 идёт мандатом, а не формой (а) раздела «Меняемое поведение» — ANSWER-1 п.1 и ANSWER-2. Раздела «Меняемое поведение» в SPEC нет, как и требует ANSWER-1;
- правка докстрингов `:111–112` и `:334–335` — решения №1.6 и №3.2, разрешение ANSWER-2 п.1. Замечание А-1 прошлого аудита снято;
- AC-2: случай `a; b`, снято не различающее утверждение — решение №1.2;
- AC-5 (б) и подсказка остановки — решения №1.3 и №1.4, адрес исправлен решением №2.2;
- AC-1, прописные буквы — решение №1.5;
- AC-3, заглушка на `gitcmd.subprocess.run` — решения №2.1 и №3.1;
- AC-6 (неизменность записи non-fast-forward) — выведен из требования 7 ТЗ. Новых требований он не вводит.

«Не входит» и «Спорное» ТЗ перенесены (SPEC «Не входит», «Материалы»).
`budget_usd: 45` при «Рамке $15» — по калибровке, принято ANSWER-1.
Расхождений между ТЗ, ответами и SPEC нет.

## Факты против кода

Подтверждено по рабочему каталогу:
- `orchestrator/artifact_branch.py:456` — `_classify_push_failure`; докстринг `:457–464`. Порядок признаков: `:466` локальный отказ, `:468–470` 5xx, `:471` «прочее rejected», `:473` сеть.
- `:67–75` — константы причин; `:78` — `PUSH_SERVER_RETRY_ATTEMPTS`; `:81–89` — признаки.
- `:512` — `_journal_push_outcome`. Ветка «сервер» — `:532–536`. Ветка non-fast-forward с `gitcmd.branch_head_sha` и `gitcmd.remote_branch_sha` — `:538–542`.
- `artifact_branch.py:166` — `_git` (обёртка `gitcmd.in_repo`). Модуль `subprocess` не импортирует (`:37–46`).
- `_journal_identity` (`:116`) для ключа задачи не обращается ни к БД, ни к git. Значит, заглушки `store` из AC-3 хватает.
- `orchestrator/auto.py`:
  - `:1118` — `while`, `:1119` — проверка `_stop_requested`, `:1131` — ветка `verifying`, `:1137` — `_step_limit_stop`;
  - `:625` — `auto_stop`: печатает «дальше: {hint}», журналирует `auto остановлен` (`zone_lock.py:163`), при `alert=True` открывает `attention`;
  - `:755` — `Stop`; `:813` — `_pull_conflict_marker_streak`;
  - `:511–550` — `_advance_verifying_poll`. При «проверки идут» он спит `time.sleep` и возвращает `False`, то есть цикл возвращается на верх итерации. Поэтому AC-5 (б) выполним.
- `tests/test_artifact_branch_server_retry.py:110–123`, `:25`; `tests/test_artifact_branch_push.py:23`, `:162–178`; `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:333–353` (`:346`, `:347`) — совпадают с SPEC.
- `gitcmd.read` — `:1750`, его запуск — `:1774`; `gitcmd.git` — `:1453`. Прямые `subprocess.run` на `:457`, `:679`, `:697`, `:961`, `:1490`, `:1680`, `:1904` есть.
- `tests/test_auto.py` и `tests/test_artifact_branch.py` на базе не существуют — это действительно новые файлы.

Не подтверждено:
- **Ф-1.** AC-3 (SPEC, абзац AC-3) называет `gitcmd.subprocess.run` «единой точкой запуска процессов модуля `gitcmd`». Это неверно:
  - `gitcmd.read_env` (`orchestrator/gitcmd.py:1784`, запуск `:1797`) порождает git через `subprocess.Popen`;
  - `gitcmd.read_stream` (`:1834`) — тоже через `Popen`;
  - докстринг `:1790–1791` прямо говорит: «мимо перехвата `subprocess.run`».

  Поэтому строка «Ловит мутацию: … порождает процесс git любым путём модуля `gitcmd`» сильнее, чем заглушка обеспечивает.
  Перечень «Материалов» (решение №3.1) пропускает и прямой `subprocess.run` на `orchestrator/gitcmd.py:892`. Сама заглушка его ловит, вывод не меняется.
  Мутация через `read_env`/`read_stream` в ветке записи отказа маловероятна. Исправление в одну строку: заглушить провалом и `gitcmd.subprocess.Popen`. Это тот же объект модуля `subprocess`, как и `run`.

Утверждений о поведении внешних инструментов, требующих опыта, нет.
Форма вывода git при отказе хука вынесена в «Спорное» ТЗ. Её проверяет настоящий хук существующего теста `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:322–347`: голый origin, хук `pre-receive` с `exit 1`, без строк `remote:`. После правки `:346–347` поток `[remote rejected] … (pre-receive hook declined)` даст запись `отказ серверной проверки: pre-receive hook declined — <совет>`. Обе правленые проверки (`startswith`, `endswith`) на ней сходятся.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | Пары ловушек, сверенные с `artifact_branch.py:466–473`:<br>• признак хука раньше локального отказа — пара `[rejected] (fetch first)` + хук → non-fast-forward;<br>• признак хука раньше 5xx — `Internal Server Error` + `(pre-receive hook declined)` → «сервер»;<br>• подстрока `hook` в любом месте текста — `remote: hook declined the push` + `(failed to update ref)` → non-fast-forward;<br>• ветка хука убрана — `HOOK` → non-fast-forward;<br>• нет приведения регистра — `(Pre-Receive Hook Declined)`.<br>До кода первая строка `hasattr(artifact_branch, "classify_push_failure")` валит тест провалом проверки. |
| AC-2 | да | Префикс `remote:` или хвостовые пробелы остаются (`HOOK`, точное равенство). Скобки не добавлены или берутся только из первой строки отказа (случай двух строк). Нет обрезки (длина ровно 500: 40·30+39·2 = 1278 > 500). Пустой элемент (`a; b`). До кода — `hasattr`. |
| AC-3 | да, с оговоркой Ф-1 | Отказ хука журналируется веткой non-fast-forward: совет «свести», «origin sha», вызов `gitcmd.branch_head_sha` → `subprocess.run`. Текст сервера не попал в запись (точное равенство). Не ловит запуск git через `gitcmd.read_env`/`read_stream` (`Popen`) — см. Ф-1. |
| AC-4 | да | `since` не учитывается — `[H,H]`, `since=2`. Счёт не сбрасывается — `[H,OK,H]`, `[H,N,H]`. Хватает одного отказа — `[H]`. Посторонняя запись сбрасывает счёт — `[H,X,H]`. `since` сравнивается с первым, а не с последним отказом — `[H,X,H]`, `since=2`. |
| AC-5 | да | Проверка не вызвана из цикла — в (а) шагов больше одного, до лимита. `since` не передан — остановка до первого шага. Нет текста отказа или алерта. Проверка после ветки `verifying` — в (б) повторный опрос валит тест. Подсказка без номера задачи.<br>До кода: `hasattr` валит тест сразу. Даже без него (а) ограничен `AUTO_MAX_STEPS` при `FakeRun`, а (б) — провалом на втором опросе. Зависания и порождения процессов нет. |
| AC-6 | да | Ветка хука поглотила non-fast-forward (нет пары sha или совета). Совет «свести merge-коммитом» пропал. Тест красный до кода по `hasattr(..., "journal_push_outcome")`, поэтому раздел «Зелёный с рождения» не нужен. |

Строки «Поверхность решения» есть у AC-1, AC-2, AC-3, AC-4, AC-6. У AC-5 есть фраза, почему поверхности нет: связка цикла с поверхностью AC-4, команда `run` вне цикла не входит.
Утверждение AC-5 сверяет причину остановки с выводом `repeated_hook_refusal` на том же журнале. Это требование ADR-0032 к критерию подключения.

Выполнимость песочницы AC-5: `AutoCycleTest.setUp` (`tests/test_auto_cycle.py:194–258`) не заводит настоящий git и origin (`gitcmd.git`, `gitcmd.subprocess.run` подменены). Поэтому досылка ссылки не пишет запись успеха, которая сбросила бы счёт между `H`.

Замечание без отклонения: ни один случай AC-1 не ставит `hook declined` в строку `[remote rejected]` вне скобок, например `… (failed) hook declined`. Поэтому мутация «признак — `hook declined` где угодно в строке `[remote rejected]`» проходит. Ветку «где угодно в строке» отчасти держит неизменный `tests/test_artifact_branch_server_retry.py:39` (`(failed) hook said no` → non-fast-forward). Реальный вывод git такой строки не даёт.

## Зоны

Зоны SPEC: `orchestrator/artifact_branch.py`, `orchestrator/auto.py`, два новых файла тестов и два правленых. Они покрывают все требования. Защищённых путей среди них нет.
Карта `docs/codebase-map.md`, которую нужно регенерировать из-за новых публичных функций, входит в `config.COMMON_ZONES` (`orchestrator/config.py:988`).
Песочница ролей не расширяется. Модули «только чтение» ТЗ требования менять не заставляют: `auto_stop` и `Stop` используются как есть, подсказка — собственный текст.

## Матрица неослабления

Матрица SPEC сверена с кодом. Строки на обе правленые функции (`:120`, `:346`, `:347`, докстринги) есть; свойство «остаётся» подтверждено.
Совет и пара sha для non-fast-forward держит неизменный `tests/test_artifact_branch_push.py:162–178`, ему вторит AC-6.

Поиск по `tests/` вызовов изменяемых функций (`_classify_push_failure`, `_attempt_push`, `_journal_push_outcome`, `_send`, `_auto_cycle`):
- `hook declined` с ожиданием non-fast-forward есть только в двух функциях под мандатом;
- `tests/test_merge_gate_ci_wait.py:281` — гейт мержа, вне задачи;
- `tests/test_artifact_branch_server_retry.py:39` (`(failed) hook said no` → non-fast-forward) при верной реализации не ломается: текст в скобках `failed`;
- тесты цикла `auto` (`tests/test_auto_cycle.py` и др.) записей отказа хука в журнале не несут, новая проверка в них молчит.

Существующих тестов, которые сломаются без мандата, не найдено.

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_artifact_branch_server_retry.py:120` — ожидание → `PUSH_REASON_HOOK` | повтор «сервер» прекращается на другой причине — `:110–123` | остаётся | тот же метод `:120–123`; AC-1 | ок (мандат ANSWER-2) |
| `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:346–347` | причина и совет записи отказа при настоящем хуке | остаётся в новом значении | та же функция; AC-1, AC-3 | ок (мандат ANSWER-2) |
| докстринги `:111–112`, `:334–335` | утверждений нет | — | — | ок (ANSWER-2 п.1) |
| совет «свести merge-коммитом» для non-fast-forward | `tests/test_artifact_branch_push.py:162–178` | остаётся (требование 7) | тот же тест без изменений; AC-6 | ок |
| `tests/test_artifact_branch_server_retry.py:39` | `(failed) hook said no` — non-fast-forward | остаётся | тот же тест без изменений | ок |

## Пути обхода гейтов

- Требование 6 можно выполнить проверкой только в ветке агентской роли. Тогда отказы при опросе `verifying` не остановят цикл. Путь закрыт AC-5 (б).
- `repeated_hook_refusal` могла бы искать «два отказа хука вообще», а не два последних исхода. Закрыто AC-4 (`[H,OK,H]`, `[H,N,H]`).
- Запись отказа хука могла бы сохранить опрос sha и только сменить совет. Закрыто AC-3, с оговоркой Ф-1 для пути через `Popen`.
- Правка тестов под мандатом могла бы зацепить соседние утверждения. Гейт неослабления сверяет правку с перечнем ANSWER-2. ANSWER-2 п.2 прямо запрещает прочие утверждения, помощники и фикстуры.

Других путей не найдено.

## Вердикт

concerns. Одно отклонение решаемо на гейте:

- **Ф-1** — SPEC, AC-3: «`gitcmd.subprocess.run` (единая точка запуска процессов модуля `gitcmd` …)» — неверно. `gitcmd.read_env` (`orchestrator/gitcmd.py:1797`) и `gitcmd.read_stream` (`orchestrator/gitcmd.py:1834`) порождают git через `subprocess.Popen` мимо заглушки (`:1790–1791`). Поэтому строка «Ловит мутацию: … любым путём модуля `gitcmd`» сильнее того, что тест проверяет.
  Перечень прямых `subprocess.run` в «Материалах» пропускает `orchestrator/gitcmd.py:892` (на вывод не влияет).
  Предложение: дополнить заглушку-провал AC-3 на `gitcmd.subprocess.Popen` либо сузить слова «любым путём» до «через `subprocess.run`».

Замечание без отклонения: AC-1 не различает «текст в скобках оканчивается `hook declined`» и «`hook declined` где угодно в строке `[remote rejected]`». Реальный вывод git такой строки не даёт.
