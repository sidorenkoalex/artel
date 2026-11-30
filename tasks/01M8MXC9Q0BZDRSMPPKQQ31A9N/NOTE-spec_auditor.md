# Записка spec_auditor

## Выяснено
- Факты SPEC о коде подтверждены (notes.py:185,419,543-572,608,695,896,1129,1654; fsm.py:38,1231; schema.py:276; catalog.py:1171; artel.py:2610; misc_checks.py:37).
- `doctor --fix` до all_checks зовёт `_fix_project_clones` (doctor/git_hooks.py:363-377) — заводит недостающий клон каждого проекта targets.yaml, включая artel → AC-6(б)+«то же под --fix» на уровне cmd_doctor невыполним.
- `check_branch_freshness` (doctor/branch_freshness.py:43-54) делает `git fetch origin main` в клоне артели для живой задачи с веткой (AC-3: задача in_dev) — двигает refs/remotes/origin/main (проверено опытом в /tmp). AC-6(а)/(в) на уровне полного doctor ломаются чужой проверкой; порядок места новой строки в all_checks меняет «прежнее содержимое».
- check_clone (project_checks.py:107) для artel не зовётся (project_checks.py:43-44 skip).
- Пробел AC-2: ключ «в задаче X» в другой ячейке другой строки (не «в задаче»-строки) — требование 5 его покрывает, AC-2 нет.

## Где остановился
SPEC-AUDIT.md сдан: status ready, verdict fail, 5 отклонений (главное — AC-6 «то же под --fix» на уровне cmd_doctor невыполним; AC-2 без чужой строки с тем же ключом; AC-6(а) не ловит чтение рабочего дерева). guard ок.

## Чего не хватило
Какие чужие проверки all_checks трогают клон артели — искал grep '"fetch"' по orchestrator/doctor/.
