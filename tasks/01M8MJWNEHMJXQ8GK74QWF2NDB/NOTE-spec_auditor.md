# Записка spec_auditor — 01M8MJWNEHMJXQ8GK74QWF2NDB (аудит 2, spec_sha 9d2f2487…)

## Выяснено
- Вердикт `concerns`, status `ready`. Решения П-1…П-8 гейта 30.11 внесены в SPEC.
- Отклонения второго аудита (подробно — SPEC-AUDIT.md, «Вердикт»):
  - О-1: AC-3 — живой lease со свежим heartbeat в `in_dev` даёт отказ «цикл жив»
    (cleanup.py:531-534) без `confirmed=True`; lease с pid процесса теста —
    `os.kill(pid, SIGKILL)` по holder_before (cleanup.py:674-680) убьёт раннер.
  - О-2: причина в детали при «ссылки в origin нет» не задана
    (`remote_ref_state` даёт ("","")); в AC-2 (б) не сказано, что origin отклоняет отправку.
  - О-3: AC-10 — форма отказа не задана; 5xx повторяется до 3 раз (artifact_branch.py:78, 441-449).
  - О-4: нет критериев подключения для поверхностей AC-11 и AC-13 (spec-authoring.md:121-126).
  - О-5: требование 4 — порядок отказа признака и ветки сдвинутой головы не задан.
- Существующие тесты вне мандата не ломаются (хуки в project_kill_cleanup /
  merged_remote_cleanup отклоняют только удаление веток task/).

## Не сработало
- Опыт с git во временном каталоге (mktemp) отклонён песочницей — вывод держится
  на коде и тестах test_01m5rwnj…:322-376.

## Где остановился
- SPEC-AUDIT.md сдан полностью (verdict concerns, status ready), guard ок.

## Чего не хватило
- Дольше всего искал, в каком порядке `_cmd_kill` снимает группу и holder_before
  (cleanup.py:661 и 674-680) и как run_locked(force) переписывает pid lease.
