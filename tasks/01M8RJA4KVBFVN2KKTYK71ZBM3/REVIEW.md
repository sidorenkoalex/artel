---
task: 01M8RJA4KVBFVN2KKTYK71ZBM3
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: гейт формы и сетевых адресов на гейте мержа; снятие постоянных тестов о тестах

## Фаза A: план
- Таблица покрытия PLAN полна (требования 1–9 → шаги 1–5); шаги размера MR.
- Подход (публичная `test_form_diff_gate` + закрытое имя-ссылка `_test_form_diff_gate`) соответствует ANSWER-2 п.1, вариант В; подмена в `tests/test_full_suite_reuse.py` работает, потому что тело гейта зовёт закрытое имя глобальным поиском модуля (`orchestrator/fsm_merge_gate.py:1632`).
- «Влияние на систему» совпадает с diff: один модуль кода, правки `tests/` строго по перечню мандата ANSWER-1, карта. Путь отката — revert.
- Приложение к PLAN (требование 7, `skills/coding-standards.md`): правка — ровно снятие фразы про `_EXCEPTIONS`; применимость заявлена проверенной `git apply --check`.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `fsm_merge_gate.py:175-219`: зовёт `tests_writing._network_address_gate` и `test_form.form_gate` с `store.get_task(conn, task_id)`; копий правил и разбора диффа нет. Область (артель, не канарейка) решают сами гейты (`tests_writing.py:227-230`, `test_form.py:71-74`) — AC-5 зелёный. |
| 2 | OK | Вызов `:1632` — сразу за `_test_integrity_diff_gate` и до `_ensure_branch_head_published`; `_approve_for_project_people` не тронут; прежние гейты и тексты не менялись. Докстринг композиции дополнен. |
| 3 | OK | Порядок «сетевые адреса → форма» цепочкой `_run_gates`; на находке обёртка снимает подсказку (`_replace(hint="")`), эскалация `detail="<действие>: <деталь>"`, `escalated_from` не ставится → возврат в `in_dev`. |
| 4 | OK | Действия сбоя git обоих гейтов оканчиваются на «— git не ответил» (`test_form.py:23`, `tests_writing.py:212-213`) — суффикс `_GATE_GIT_FAILURE_SUFFIX` распознаёт оба. Одна запись журнала (каркасом), пустая подсказка, печать строки действия в дополнение к строке каркаса, задача остаётся в `merge_gate`, `True`. |
| 5 | OK | Удаления/сужения ровно по перечню мандата ANSWER-1; докстринги исправлены; лишние импорты сняты (`Path` в test_lint; `tempfile`, `Path`, `mock`, `config`, `test_invariants` в network_address); оставшиеся импорты используются (`ast` — test_lint:130; `io`/`unittest` — fail_to_pass, kill_reason:431). |
| 6 | OK | `tests/test_merge_gate_ci_wait.py`: только помощник модуля `_init_task_clone` и вызовы в `setUp` двух классов; тела методов не тронуты. `tests/test_full_suite_reuse.py`: одна строка в перечне подмен. |
| 7 | OK | Приложение к PLAN. |
| 8 | OK | `python3 scripts/codebase_map.py` на HEAD меняет только `built_at_sha` — карта свежа по содержимому. |
| 9 | OK | Долгоживущие файлы задачи (AC-1…AC-6) — test_author; AC-7…AC-9 — планка «разовый». Новых тестов разработчика нет — повтора долгоживущих нет. |

Утверждения существующих тестов: три изменения из раздела «Изменённые утверждения тестов» (`test_ac6_guard_and_invariant_agree`, `test_ac7_guard_sees_dns_address`, `test_ac16_reason_kwarg_only_with_the_flag`) — сужения, поимённо покрытые мандатом ANSWER-1; оставшиеся проверки guard/диспетчера не ослаблены (сверка с ожиданием и `call_args_list` на месте). Удалённые файлы и метод — позиции мандата. Сужения данных под неизменным утверждением в diff нет.

## Замечания

Нет замечаний уровня blocker/major/minor.

Наблюдения (не замечания):
- Деталь эскалации находки начинается с действия гейта перехода («переход отклонён: …») — так велит требование 3/AC-3 («действие и деталь гейта»); на гейте мержа читается непривычно, но это буква SPEC, PLAN это оговаривает в «Рисках».
- На сбое git, кроме строки действия, печатается и строка каркаса «[<id>] переход отклонён: <деталь>» — явно разрешено требованием 4.
- `MovedMainRetryInCycleTest::test_persistently_moved_main_exits_by_ceiling_with_real_wait_loop` дорожает до ~20 с (40 заходов с настоящим git) — следствие требования 6 (рабочий git вместо подмены новой проверки), PLAN это называет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8RJA4KVBFVN2KKTYK71ZBM3` — 16 passed, код выхода pytest 0 (AC-7, AC-8, AC-9).
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py tests/test_full_suite_reuse.py tests/test_merge_gate_ci_wait.py tests/test_test_integrity_gate.py tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py::Ac18BanPlacesTest` — 118 passed, 66 subtests passed (117,9 с).
- Временная мутация: в `test_form_diff_gate` убрано снятие подсказки на находке (`refusal._replace(hint="")` → `pass`) — `test_ac3_one_implementation_and_gate_order[False]` и `[True]` красные (совет `advance` в выводе); код возвращён, `git diff --quiet` — чисто.
- `python3 scripts/codebase_map.py` — расхождение только в `built_at_sha`; изменение откатлено `git checkout -- docs/codebase-map.md`.
- CI коммита 939218a2 — зелёный (16 проверок, по пакету).

## Предложения системе
- В venv роли нет pyflakes/flake8 — проверку «ставших лишними импортов» (требование 5 этой задачи) ревьюверу приходится делать grep'ом; стоит добавить линтер неиспользуемых импортов в окружение роли или в гейт.
