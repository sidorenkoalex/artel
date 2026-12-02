# Записка test_author — 01M8W8RT0K7WCHN46FJC6WQEMT

## Выяснено
- Прошлая попытка сдала пустую планку (отказ трассируемости по всем AC); начато с нуля.
- Гейт F2P действует у самой артели (targets.yaml: компонент default, junit-xml, failure_errors [AssertionError, Failed: DID NOT RAISE]) — долгоживущие тесты на базе обязаны падать assert'ом; файл планки AC-9 с маркером «Зелёный с рождения:» обязан пройти.
- Долгоживущему файлу импорт из tests.* разрешён (закрытые имена проверяются только у orchestrator/scripts): песочница — `FailToPassSandbox` из tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py через `tests.fixtures._sandbox`.
- Профиль в `CriterionFile` обязан быть хешируемым (NamedTuple); SimpleNamespace — TypeError.
- Подключение автогейта (AC-7) — `fsm.cmd_advance` из `review` на `light_transition` с подменой `gates.policy`, `fsm.guard_refuses`, `acceptance.acceptance_suite`.
- Сухой сбор планки требует хотя бы одной записи: у сценария «пометка вместо теста» шпион дополняется вспомогательным тестом без метки (`helper_records`).

## Сделано
- tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py — AC-1…AC-5, AC-7 (20 тестов).
- tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_advance.py — AC-6 (4 состояния), AC-8.
- acceptance_tests/test_ac9_mutation_claim.py — AC-9, маркер «Зелёный с рождения:», группа «разовый».
- На базе: 25 долгоживущих красные утверждением; планка 2 passed. Под временным стабом реализации (снят, `git checkout -- orchestrator/`) все 25 зелёные. preflight — все пункты пройдены.

## Не сработало
- `ls` в Bash нет; запись во /tmp требует подтверждения — скрипт стаба клал в worktree и убирал `task-rm`.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Дольше всего искал, как в долгоживущем файле получить песочницу F2P без копии: ответ — импорт класса из чужого тестового файла tests/ разрешён guard'ом.
