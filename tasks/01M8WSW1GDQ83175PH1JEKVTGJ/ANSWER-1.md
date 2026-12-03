---
task: 01M8WSW1GDQ83175PH1JEKVTGJ
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Основание: находка ревизии 02.12 CR-2026-12-02-2 (ТЗ `TZ-CR2-fewer-git-calls.md`) и слово Оператора о мандате на тесты этой задачи, дословно: «CR-2 - даю мандат заранее» (03.12, сессия анализа). Вторая функция добавлена по отклонению О-1 SPEC-AUDIT (первая редакция SPEC, spec_sha 274b7e7d): требование 6 SPEC (одно чтение головы ссылки в `store.record_fixation`) убирает один вызов git из точного списка теста шага разработчика. Этот ответ несёт только мандат тестов; расширение зон на `tests/test_review_package.py` задаётся полем `zones` SPEC по решению гейта (решение 1 файла decision-CR2-spec-gate-1.md), не строкой ответа: на гейте SPEC команда `answer` строку «Расширение зон разрешено: …» отклоняет.

1. Что разрешено. Правка двух функций, каждой — ровно под своё требование SPEC:
   - `tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file` (требования 2–3: документы задачи читаются одним `git cat-file --batch`, путь без ответа пакета — прежним `gitcmd.show`) — к подмене `artifact_branch.gitcmd.show` (возврат `(None, "сбой чтения")`) добавляется подмена пакетного чтения только через `gitcmd.carpentry` для подкоманды `cat-file`, отдающая «нет ответа»; подменять сам помощник чтения (`read_files`) запрещено — подменённый `gitcmd.show` обязан действительно вызываться запасным путём; строка «Ловит мутацию» дополняется путём пакетного чтения.
   - `tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package` (требование 6: голова ссылки документов читается при фиксации один раз) — из ожидаемого списка вызовов удаляется ровно один элемент `["-C", clone, "rev-parse", "--verify", "--quiet", ref]`, стоящий сразу после `["-C", clone, "rev-parse", "--verify", "--quiet", f"refs/heads/{code_branch}"]` (строки 1288–1289 на 97c8d1f3); в комментарии над списком (строки 1212–1218) снимаются слова о втором чтении головы ссылки («и голова ссылки ещё раз», «Последний — голова ссылки документов для поля `артефакты=`…»).

2. Что не разрешено. В первой функции — утверждение `assertRaises(OSError)`, роль `spec_auditor`, сценарий (коммит `SPEC.md` в ссылку, каталог выкладки), имя функции; прочие функции классов `MaterializeTaskDirTest` и `ConflictGuardStateGuardTest`, код уровня модуля файла. Во второй функции — утверждение `assertEqual` и его вид, все прочие элементы ожидаемого списка и их порядок, сообщение «diff разработчику не собирается», проверки `assertNotIn`/`assertEqual` о пакете и журнале, проверка приватной ссылки подтяжки, имя функции; прочие функции файла `tests/test_review_package.py`, класс `FakeGit`, `setUp` и код уровня модуля. Любой другой существующий тест, который краснеет от новых путей чтения или записи, мандатом не покрыт — эскалация.

## Мандат

Ослабление тестов разрешено: tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file, tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file (строка 104) — точка подмены: к `gitcmd.show` добавляется отказ пакетного чтения | проверяющая роль не стартует с неполной выкладкой: нечитаемый документ ссылки — `OSError` (orchestrator/artifact_branch.py:1114) | да — документ нечитаем и для пакета, и для запасного `show`; утверждение `OSError` прежнее. Без правки функция краснеет: документ читается пакетом, `show` не вызывается, отказ не наступает | tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file (правленая); разовый AC-7 планки (эквивалентность с эталоном прежней реализации в четырёх режимах песочниц, включая отказ у проверяющей роли и нерасшифрованный blob) | ок |
| tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package (строки 1288–1289) — из точного списка вызовов git шага разработчика удаляется второе чтение головы ссылки документов (`fixation.external_artifact_sha`, orchestrator/store.py:1475) | шаг роли developer не собирает ревью-пакет и не читает diff ветки: точный список вызовов git шага (tests/test_review_package.py:1244–1291), любой лишний `show`/`diff` краснеет | да — список остаётся точным, утверждение `assertEqual` прежнее, все прочие элементы и порядок прежние; уходит только повтор чтения той же головы, sha в `артефакты=` тот же, что `sha=`. Без правки функция краснеет (опыт на копии дерева 97c8d1f3: «Second list contains 1 additional elements») | tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package (правленая, точный список); tests/test_01m484rnv3qbdy3b0m16j916zp_artel_docs_ref.py:244 (значение `артефакты=` против головы ссылки на настоящем git, без правки); разовый AC-4 (один `rev-parse` ссылки, `sha=` и `артефакты=` совпадают) | ок |

Независимая проверка: отдельный проверяющий (03.12) сверил мандат с SPEC (spec_sha 274b7e7d) и решением decision-CR2-spec-gate-1.md по коду origin/main 320baf15: перечень элементов совпадает с тем, что сломают требования 2–3 и 6, других тестов с точным списком вызовов или подменой чтения документов поиск не нашёл (полный набор с требованиями 2–3 опытом не исполнялся); строка 2 — свойство сохраняется: удаляется только повтор `rev-parse`, точное `assertEqual` прежнее, `артефакты=` держит tests/test_01m484rnv3qbdy3b0m16j916zp_artel_docs_ref.py:244; строка 1 — свойство сохраняется только при подмене через `gitcmd.carpentry`, подмена `read_files` теряла бы ловлю дефекта запасного пути — по его замечанию вариант с `read_files` из мандата исключён. Матрица подтверждена.
