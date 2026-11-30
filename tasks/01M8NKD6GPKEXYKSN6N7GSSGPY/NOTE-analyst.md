# Записка analyst

## Выяснено
- Шаг 3 (второй возврат с spec_gate, 4 решения). Требования 1–8 не тронуты. Дополнены: AC-2 (д — настоящий all_checks; е1–е3 — lease по busy_other_tasks), AC-3 (ровно один ls-remote, ни одного своего fetch; локальные refs/artifacts/* и refs/remotes/* кроме origin/<base> прежние), AC-4 (local="" → причина), AC-6 (а — локальная голова прежняя; е1–е3 lease; ж — lease перед каждой отправкой; з — нет локальной ссылки → нет [FIX] и FAILED).
- Номера строк cli.py: в worktree/локальном main 330/331/355, на origin/main 334/335/359 — в SPEC взяты по origin/main.
- Код решений сверен: parallel_limit.py:24–36, lease.py:419, config.py:483, artifact_branch.py:573–589, artifact_branches.py:17–27, branch_freshness.py:51–54.
- В AC-3 исключена refs/remotes/origin/<base>: её обновляет `fetch origin <base>` проверки check_branch_freshness (opportunistic update).
- Budget 40, guard — ок, status: ready.

## Не сработало
- (шаг 1) guard отказал за неклассифицированный branch_freshness.py — добавлен в «Не входит».

## Где остановился
- Готово.

## Чего не хватило
- Ничего: решения несли адреса строк.
