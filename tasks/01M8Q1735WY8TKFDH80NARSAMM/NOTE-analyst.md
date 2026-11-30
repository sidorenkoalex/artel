# Записка analyst — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- ТЗ достаточно, SPEC написан, status: ready, guard ок. budget_usd 35 (рамка ТЗ).
- Поверхность решения: `outcome_integrity.base_report_search(repo, target, point, job, ancestors) -> dict`
  (ключи sha, job_id, outcomes, line, reason); журнал пишет вызывающий гейт, не функция.
  Флаг `ancestors` = is_artel(target) и нет `ci_base: branch` — проверяется подключением (AC-7).
- Расхождение ТЗ и ADR-0032: ТЗ зовёт тесты правила «малыми» в настоящем git, но линт размеров
  (`orchestrator/test_lint.py` size_findings) запрещает малому git/subprocess, и у файла одна метка
  модуля. Все AC — средние, файл тестов — `size("medium")`; объяснено в «Контексте» SPEC.
- Текущий поиск: `_ci_base_report` (outcome_integrity.py:1165) бросает `_NoBaseReport(text, at_point)`;
  `at_point` нужен `_ci_base_unfit` — при переходе на dict-поверхность сохранить внутреннюю обёртку.

## Не сработало
- Первый прогон guard: неклассифицированный путь orchestrator/test_lint.py — добавлен в «Не входит».

## Где остановился
- Шаг завершён.

## Чего не хватило
- Правило «малый — без настоящего git» нашлось в ADR-0032 п.2 и test_lint.HEAVY_SANDBOX_ROOTS, не в ТЗ.
