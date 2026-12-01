# Записка test_author — 01M8SY8BHP1ZE2MDBVDPCZAB82

## Выяснено
- Все AC — долгоживущие; планки в acceptance_tests/ нет (plank-run
  отвечает «планки нет» — штатно, трассируемость preflight пройдена).
- tests/test_01m8sy8bhp1ze2mdbvdpczab82_main_verdict.py (малый, AC-1..AC-3):
  подмена публичных `ci.gh` и `ci.first_parent_line`; ответ gh —
  SimpleNamespace (в малом файле `subprocess` запрещён guard'ом размера).
- tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py (средний, AC-4):
  `real_git`, подмена `ci.gh` и `ci.branch_status`; `patch_pult_sleep` —
  пауза бросает MainCiWait «ожидание CI main». Ожидаемое — вывод
  `ci.main_line_status(sha, repo=config.ROOT)` на тех же check-run'ах.
- Красная фаза: AC-1 — AttributeError `main_check_verdict`; AC-2/3 —
  исход «идёт»/нет строки «считаю завершённой»; AC-4 (а)(б) — пауза 90 с
  вызвана, pin-update — «CI не подтверждён»; AC-4 (в) зелёный с рождения.
- Стаб (main_check_verdict на check_finished, селекторы подписей на
  check_finished, строки reread через `_with_reread` по прогонам проверок,
  вошедших в вердикт) — все 14 зелёные 6 прогонов подряд; стаб откачен.
- В долгоживущем файле нельзя упоминать `gitcmd` — линия main подменена
  через `ci.first_parent_line`.

## Не сработало
- `capture(fn, **kw)` — capture не принимает именованные аргументы, нужна lambda.

## Где остановился
- Готово: preflight пройдена, файлы в рабочей копии (незакоммичены — коммитит пульт).

## Чего не хватило
- Ничего существенного.
