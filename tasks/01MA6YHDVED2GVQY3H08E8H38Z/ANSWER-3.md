---
task: 01MA6YHDVED2GVQY3H08E8H38Z
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-3: ответ Оператора

## Ответы

Ослабление тестов разрешено: tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception
Основание: ADR-0002, ADR-0033 А7а и отдельное решение Оператора от 19.12.2026 по AC-4, SPEC 991786e12e6ad15fc6c16618ae36f41453c2ad85. Точный исход при таймауте меняется с возврата на SystemExit(1), отличимый от normal и прежнего исключения. Разрешение только на это усиление ожидания в одной ветке метода. Удаление, перенос, переименование, ослабление, сокращение подслучаев или изменение других проверок не разрешены. Оставить normal с возвратом, проброс RuntimeError, проверку наличия и завершения suite при каждом исходе и отметку живых процессов до сигнала. Границы правки имитаторов определены отдельно в ANSWER-1 и ANSWER-2.
Независимая проверка: проверяющий итоговой SPEC 991786e12e6ad15fc6c16618ae36f41453c2ad85 подтвердил только один указанный метод, сохранение свойств и всех трёх ветвей. Шесть строк матрицы совпадают с ANSWER-1 и проверенной SPEC.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Обычное завершение, строки 235–242 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4, normal возвращается без исключения |
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Исключение ведущего, строки 235–242 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4, RuntimeError пробрасывается |
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Отличимость таймаута от обычного исхода, строки 235–242 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4, только timeout теперь требует SystemExit с точным кодом 1 вместо возврата, произвольная ошибка не подходит |
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Остановка зарегистрированной группы при normal, строки 243–245 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4 не теряет проверку наличия и смерти suite при normal |
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Остановка зарегистрированной группы при timeout, строки 243–245 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4 не теряет проверку наличия и смерти suite при timeout |
| tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception | Остановка зарегистрированной группы при exception, строки 243–245 | Сохраняется в указанной редакции | не покрыто | ок при условии: AC-4 не теряет проверку наличия и смерти suite при exception |
