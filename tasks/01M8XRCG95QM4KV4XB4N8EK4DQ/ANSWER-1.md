---
task: 01M8XRCG95QM4KV4XB4N8EK4DQ
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Основание: отказ гейта неослабления задачи 01M8XRCG95QM4KV4XB4N8EK4DQ (CR-3б) на `in_dev -> verifying` 03.12 11:40Z: «параметризация изменена» у трёх тестовых функций. Тексты их декораторов `parametrize` и тела не менялись; гейт видит новую строку модуля — атрибут песочницы `BASE_FILES = {SHARED: SHARED_SOURCE}` (требование 4 SPEC, перенос базы из `setUp` в атрибут класса), которая читает те же имена модуля, что и значения параметризации (`SHARED`, производные `FIRST`, `SECOND`, `OTHER`, `OTHER_METHOD`), и через неё подтягивает в набор строку `SHARED_SOURCE = …` с прежним текстом. Мандат CR-3б Оператор дал заранее: «CR-3б - даю мандат заранее» (03.12). Права этапа (решение Оператора 02.12). Этот ответ несёт только мандат тестов.

1. Что разрешено. Только признание находок «параметризация изменена» у трёх функций ниже, вызванных переносом базы песочницы в атрибут класса. Тексты декораторов, значения параметров, тела, утверждения и имена функций не меняются и не разрешаются к изменению.

## Мандат

Ослабление тестов разрешено: tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py::test_ac4_changed_function_refused_at_every_boundary, tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac3_second_def_of_base_function_outside_manifest, tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac4_second_def_of_task_function_refused

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py::test_ac4_changed_function_refused_at_every_boundary — в модуле появилась строка атрибута `FunctionsSandbox.BASE_FILES = {SHARED: SHARED_SOURCE}`; декоратор `parametrize` (строка 374) и тело не менялись | отказ перечня функций на каждой границе при изменённой, удалённой функции и удалённом файле (tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py:374–379) | да — значения параметров и утверждения прежние, база песочницы та же | tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py::test_ac4_changed_function_refused_at_every_boundary без изменения текста; равенство базы — разовые AC-1, AC-4 задачи | ок |
| tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac3_second_def_of_base_function_outside_manifest — то же, атрибут `ModuleCodeSandbox.BASE_FILES = {SHARED: SHARED_SOURCE}`; декоратор (строка 567) и тело не менялись | находка гейта кода вне функций при втором определении функции базы вне перечня (tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:567–573) | да | tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac3_second_def_of_base_function_outside_manifest без изменения текста; AC-1, AC-4 задачи | ок |
| tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac4_second_def_of_task_function_refused — то же; декоратор (строка 703) и тело не менялись | отказ при втором определении функции задачи (tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:703–707) | да | tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py::test_ac4_second_def_of_task_function_refused без изменения текста; AC-1, AC-4 задачи | ок |

Независимая проверка: проверяющий без контекста сессии (03.12): синтаксические деревья трёх функций (декоратор, значения параметров, тело, имя) на 7ae1e481 и 617f0122f совпадают полностью; все присваивания уровня модуля (`SHARED`, `SHARED_SOURCE`, `FIRST`, `SECOND`, `OTHER`, `OTHER_METHOD`) и импорты не изменились; функции гейта `_module_statements` и `_bindings` из scripts/guard.py, вызванные на обеих фиксациях, дают на ветке прежние строки плюс ровно две — новую `<Класс>.BASE_FILES = {SHARED: SHARED_SOURCE}` и прежнюю по тексту `SHARED_SOURCE = …`, подтянутую через неё; база песочницы (файл, сообщение коммита, планка, начальное состояние) прежняя; три теста на коде ветки в отдельной копии — 7 passed; строки матрицы «остаётся / ок» подтверждены.
