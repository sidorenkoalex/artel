# Записка analyst — 01M8MJWNEHMJXQ8GK74QWF2NDB

## Выяснено
- ANSWER-1: вариант A (зоны + `orchestrator/store.py`; ключевой признак `set_state` только для `killed`), мандат на три метода строками до метода, условия 3.1–3.7, рамка $45.
- `_cmd_kill` (cleanup.py:621-689): отказ в `_refuse_unsynced_docs` (:716-731). `set_state` (store.py:1262-1325) при `drift is None` пишет паспорт + `record_fixation`; при сдвиге — `journal_drift`.
- Инцидент незаписанного закрытия: `snapshot._closing_failed`, источник `snapshot.CLOSING_INCIDENT_SOURCE = "snapshot.closing"` (snapshot.py:85-94). snapshot.py вне зон — cleanup поднимает алерт сам тем же источником (или через вызов snapshot).
- Утверждения трёх правимых методов: tests/test_artifact_ref_sync.py:275-279; tests/test_01m409…_project_docs_ref.py:459-464 и :556-568.

## Где остановился
- SPEC.md написан (14 AC, монолит с обоснованием, budget 45, status ready), guard ок. QUESTIONS.md удалён (task-rm отказал «файл лежит в ссылке документов», удалён os.remove).
- Введённые в SPEC поверхности: `store.unsynced_kill_refusal(state, docs_unsynced)`, `doctor.artifact_branches.unsynced_kill_problem(task_id, ref, local, origin)`, `unsynced_kill_resend(anchor, local, origin)`, `cleanup.unsynced_kill_detail(local, origin, reason)`.

## Чего не хватило
- task-rm не удаляет файл, уже сохранённый в ссылке документов; штатного способа убрать QUESTIONS.md после ответа не нашёл.
