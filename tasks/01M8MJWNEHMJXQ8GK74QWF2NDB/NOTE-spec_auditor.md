# Записка spec_auditor — 01M8MJWNEHMJXQ8GK74QWF2NDB (аудит 3, spec_sha 038790d0…)

## Выяснено
- Решения гейта №1.1–1.8 и №2.1–2.5 внесены в SPEC; ссылки на строки сверены
  с 7d9b026e (cleanup.py:500,531-534,641-655,672-678,716-731; store.py:1262,
  1303-1317; artifact_branch.py:78,645,657; snapshot.py:85,88; doctor
  artifact_branches.py:129,183,210) — совпадают.
- Одна отправка за `kill` держится областью `deferred_sends` (lease.py:376):
  с признаком коммитов паспорта/закрытия нет, при выходе досылать нечего.
- pgid в lease переживает `run_locked(force)` (`store.update_lease` его не
  трогает, store.py:1691-1698) — AC-3 выполним.
- «fetch first» пульт классифицирует как non-fast-forward
  (artifact_branch.py:81) — формулировка AC-16 верна.
- Существующие тесты вне мандата не ломаются (ClosingFailureTest, CAS, kill_cleanup).
- Вердикт: concerns, одно мелкое отклонение К-1: SPEC не говорит, сохраняются
  ли имена трёх мандатных методов (имена говорят «refuses»).

## Не сработало
- Опыт git во временном каталоге — песочница отклоняет `$(mktemp)`.

## Где остановился
- SPEC-AUDIT.md сдан (verdict concerns, status ready).

## Чего не хватило
- Как гейт неослабления трактует переименование мандатного метода
  (advance_gates/mandate.py, test_integrity.py) — не дочитал.
