# Записка test_author

## Выяснено
- Прошлая попытка сдала шаг без тестов (отказ трассируемости AC-1…AC-12) — теперь покрыты все 12.
- Долгоживущие (файлы модулей из зон, стиль pytest, `pytestmark = pytest.mark.size("small")`):
  tests/test_ci_suite_parts.py — AC-1…AC-4; tests/test_forge.py — AC-7 (suite_job_seconds);
  tests/test_ci.py — AC-7 (full_suite_part), AC-8; tests/test_plan_appendix_ci.py — дописаны
  методы test_ac5_* (4 исхода) и test_ac6_* (2) в класс WorkflowErrorsTest.
- Разовые (acceptance_tests): test_ac9_ac10_ci_suite_parts_end_to_end.py (вложенный pytest,
  3 файла по одному на часть при parts=3; случайные пути с зерном), test_ac11_ac12_wiring.py
  (ci_suite_report с подменами check_runs/targets.target/_gh_attempt_archive; verifying_status
  и branch_status с подменами head_sha/check_runs, ci.gh — отказ).
- На базе все красны AssertionError (find_spec/hasattr/«файл публикации не записан»/«0 != 1»);
  13 зелёных на базе — прежние тесты test_plan_appendix_ci.py.
- Стаб-валидация: временный стаб (scripts/ci_suite_parts.py, правки ci.py/forge.py/
  plan_appendix_ci.py) — 57 + 6 тестов зелёные; стаб снят (git checkout + task-rm).
- preflight: все проверки «пройдена».

## Не сработало
- `ls`, `sed` в Bash — нет/требуют подтверждения; python3 -c и grep работают.

## Где остановился
- Шаг завершён: планка и долгоживущие файлы готовы, preflight пройден.

## Чего не хватило
- Как guard относится к вспомогательным методам при дописывании в существующий класс — не стал рисковать, код AC-5 продублирован в четырёх методах без помощника.
