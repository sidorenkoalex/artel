---
task: 01MA2513R46NC4A65ZSC6VW5YK
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-6: ответ Оператора

## Ответы

Выполнил проверку версии 0e4a3c63f85c738bc20e2a4efeef08c88813ca76 (документы 79151717605024ee2f9f3661fa494f2bda699b3e), SHA256 всех трёх файлов совпали с PLAN, ветка чиста до и после. Логи в /Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217
1. dev3.log — PYTEST_ADDOPTS=-s artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK, 56 passed за 221,25 с, код 0. Профиль скрывает stdout успешных тестов.
2. dev-modules.log — команда обоих модулей из PLAN через python3 .artel/venv Пульта, -p no:cacheprovider -p timeout -o timeout=120 -q, 217 passed за 148,04 с, код 0.
3. dev-protocol.log — дополнительный сбор EXPERIMENT. Точная копия выкладки Пульта с _pult.py в /Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217/deployed3, CODE_ROOT тот же worktree. В нём из cwd worktree выполнен python3 -m pytest /Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217/deployed3/test_readiness.py /Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217/deployed3/test_stages.py -rP -s -p no:cacheprovider -p timeout -o timeout=120 -q. Внешний предел 300 с как и у п.2. 55 passed за 215,73 с, код 0. Это только протоколы, основная проверка п.1.
Проверены 57 EXPERIMENT, 16 обычных 8×2, у 51 штатная уборка, включая оба early_exit и old_pid. Только 6 намеренных зависаний unbounded_prepare/wait_completion/limit_none по два вызвали независимую страховку. Максимумы 9,733 с и 0,092 с уборки. У всех processes_absent и resources_absent. Независимый статический разбор исправленной версии без замечаний.
Заверши PLAN ready по фактическим протоколам, включая доказательства AC-4 на этой версии. Сведи устаревшие ожидания/повторы PLAN, укажи численные данные и хеши. Код и проверки менять не надо. AC-4 отмечу после ревью сам. Не повторять запрет bind/ps.
