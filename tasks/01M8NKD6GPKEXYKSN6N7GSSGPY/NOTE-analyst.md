# Записка analyst

## Выяснено
- ТЗ достаточно; SPEC.md написан, status: ready, guard ок. 6 AC, budget 40 (рамка ТЗ $40), сигнал budget≥30 → секция «Оценка объёма» с обоснованием монолита (все части в одних трёх файлах зоны); строку «монолит принят» вписывает Оператор.
- Номера строк ТЗ устарели: `_send` сейчас orchestrator/artifact_branch.py:573 (не 515), `_last_send_failed` :592, `_journal_push_outcome` :512; `_fix_unsent_closed_refs` — artifact_branches.py:224; блок `--fix` — doctor/cli.py:320–355.
- Поверхности решения: `orchestrator.doctor.unsent.branch_problem(...)` (AC-1) и `orchestrator.doctor.unsent.ref_resend_decision(...)` (AC-4, возврат `"отправить"` либо причина).
- DoctorFixOrderTest (tests/test_doctor_closed_ref_fix.py:152) подменяет только перечисленные починки — новая досылка в нём пойдёт настоящей при базе «отсутствует», значит обязана быть no-op без базы.

## Не сработало
- guard отказал за неклассифицированный `orchestrator/doctor/branch_freshness.py` — добавлен в «Не входит».

## Где остановился
- Готово.

## Чего не хватило
- Как doctor определяет канареечную задачу — не искал, оставлено разработчику.
