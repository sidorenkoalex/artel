---
task: 01MA7GDBPHA5AFBXNKGEHQ4E18
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-5: ответ Оператора

## Ответы

Вариант А по вопросу из NOTE-test_author.md на 30452289bda6d4cb3857ae8a94dac2638a8f384f. Выписка сессии при Операторе от 19.12.2026. Задача 01MA7GDBPHA5AFBXNKGEHQ4E18.

Действующего и прежнего закрепления планки этой задачи нет. Источник — чтение строки задачи в БД пульта в режиме только чтения. tasks.tests_locked_sha IS NULL, состояние escalated из tests_writing. История переходов по artel.py log и PASSPORT.md подтверждает, что перехода tests_writing → in_dev ещё не было. Речь об отсутствии лока, а не об ошибке чтения его документов.

- Код ветки task/01ma7gdbpha5afbxnkgehq4e18-tb1a-3-measure-karta-ispolneni — 8824ae50fda9a5224ec5bac2a85a4d5620cfbeff.
- База по orchestrator.gitcmd.diff_base в клоне проекта — 3716b67587e8b728126df41d800467803440d8f8. Совпадает с git merge-base ветки и origin/main.
- Документы на момент сверки — 30452289bda6d4cb3857ae8a94dac2638a8f384f. Утверждённый SPEC имеет git blob 51f5845f4f9b5663f516b8398db00fb6f6b5da3a. Ответ не меняет SPEC.
- SHA-256 tests/test_measure.py на указанной голове — 24e475da5cd57f6565419812723502ee8245e195af2b1e8049c4d998989a0b56. Байты файла базы сохранены целиком в начале файла ветки. Только дополнение из 225 строк.
- Для этой задачи ни один путь не закреплён целиком, ни одна отдельная функция не закреплена, принятой строки кода вне функций нет. Привязанных к локу acceptance_tests/long_lived.sha256.txt, acceptance_tests/long_lived_functions.sha256.txt и acceptance_tests/long_lived_module_code.sha256.txt нет, поскольку лок не создавался.

Область сверки — tasks/01MA7GDBPHA5AFBXNKGEHQ4E18/acceptance_tests/markers.py, планируемый в том же каталоге test_measure_command.py и четыре новые функции AC-1–4 в tests/test_measure.py. Их имена по diff:
- test_ac1_measure_command_role_and_dispatch
- test_ac2_measure_command_argument_boundaries
- test_ac3_measure_command_output_formats
- test_ac4_measure_command_mutation_outcomes

Продолжить первичную подготовку планки по SPEC и ANSWER-1–4. Сохранить уже написанные проверки AC-1–4 и ручные AC-8/9, снять отработанный маркер эскалации и закончить разовые AC-5–7. Выписка не даёт права менять существующие проверки, выходить из зон или ослаблять требования. Если версия лока, база или код изменились, актуальность сведений сверяется заново по правилам С2.2.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство | Чем покрыто после | Решение |
|---|---|---|---|---|
| Доставка выписки | Проверка по действующему tests_locked_sha, docs/operator-session.md, раздел о дополнительных проверках | Да | Установлено отсутствие лока в БД, прежний код сверён с базой | Не менять правила фиксации |
| Завершение черновика | tests/test_measure.py, четыре функции AC-1–4 и весь базовый файл | Да | Существующие функции сохраняются | Дописать разовый файл AC-5–7 по SPEC |
| Ручные наблюдения | acceptance_tests/markers.py, AC-8 и AC-9 | Да | Ручные проверки ещё предстоят | Сохранить исполнителей и требования |
