# Записка spec_auditor (аудит SPEC sha ff91b72f, второй круг)

## Выяснено
- Решения 1–7 гейта №1 отражены в SPEC. Адреса фактов снова совпали с кодом.
- Опыт: `²` → ValueError в `spec_declaration`/`declared`, `٣` → 3; входы AC-11 верны.
- Опыт: испорченный targets.yaml → `project_profile.decide("artel")` даёт отказ
  (repo_context.py:169-172, project_profile.py:218-221). Выход из tests_writing
  падает на гейте профиля (fsm_advance.py:555-558) раньше scenario_gate, поэтому
  AC-8 (3) на переходе недостижим.
- `workspace.ensure` в гейте рабочей копии (fsm_advance.py:616-620) заводит
  отсутствующую ветку (`worktree add -b`, workspace.py:313-325) до списка гейтов
  (:664). Механизм мутации AC-12 («diff_base → None») ложен; ловит утверждение
  «нет COUNTED_ACTION».
- У ModuleSandbox SPEC только AC-1/AC-2 (module_exit.py:195). `test_ac3_…` даёт
  отказ трассируемости (guard.py:3585-3591), поэтому AC-8 (7) на этом стенде
  невыполним.
- Вердикт: concerns, три отклонения записаны в SPEC-AUDIT.md.

## Не сработало
- `$(...)` и `;` в Bash требуют подтверждения. Опыты — файлом в каталоге
  документов, уборка — `task-rm` с абсолютным путём из любого cwd (artel.py
  только по пути главной копии).

## Где остановился
- SPEC-AUDIT.md готов (status ready, verdict concerns), guard ок.

## Чего не хватило
- Какие гейты выхода из tests_writing читают targets.yaml раньше нового гейта
  (нашёл project_profile.for_task_target первым в tests_writing).
