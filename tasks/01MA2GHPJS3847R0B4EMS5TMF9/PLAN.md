---
task: 01MA2GHPJS3847R0B4EMS5TMF9
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Причины ранних отказов и возвратов SPEC в отчёте

## Подход

Три чистые публичные функции в orchestrator/report.py: разбор меток через действующий spec_gate_decision.parse, накопление по общей хронологии событий с отдельным состоянием каждой задачи, безопасное HTML-представление. Возврат считается по переходу, ранняя находка — по задаче, стадии, коду и SHA-256 текста. Парные записи аудита игнорируются. Причины не восстанавливаются из свободного текста.

## Шаги

1. Добавить добровольный формат меток, примеры и методику сравнения десяти задач в docs/operator-gates.md.
2. Реализовать spec_decision_labels, spec_feedback, spec_feedback_html и подключить блок к общей выборке отчёта.
3. Проверить зафиксированные методы AC-2–AC-8 в tests/test_report.py, добавить малый тест только непокрытого свойства и проверить его временной мутацией. Выполнить разовую сверку AC-1/AC-9 в изолированной БД и записать эталон и результаты здесь.
4. Прогнать планку штатной командой, тесты модуля, обновить карту кода и проверить PLAN через guard.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 — добровольная разметка | 1, 3 |
| 2 — аудиты и возвраты | 2, 3 |
| 3 — ранние отказы и редакции | 2, 3 |
| 4 — причины и полнота | 2, 3 |
| 5 — проекты, безопасный HTML, общая выборка | 2, 3 |
| 6 — ручной эталон и наблюдение | 1, 3, 4 |

## Влияние на систему

Меняется только чтение уже выбранных событий и отображение, плюс регламент добровольной разметки. Валидатор, схема, FSM, гейты, лимиты и прежние тесты сохраняются. Зафиксированные методы автора тестов не изменяются; новые методы добавляются внутри существующих классов. docs/codebase-map.md регенерируется штатным генератором. Откат — revert коммита реализации; данные и их формат хранения не меняются. Бюджет и merge_after не меняются.

## Риски

Неполная история не позволяет доказать предыдущий аудит; неподтверждённый исход не считается pass. Неподдерживаемые ранние события не превращаются в ноль дефектов. Приоритет — точность подтверждённых счётчиков и явная неизвестность.

## Предложения системе

Повторный шаг 17.12.2026: SPEC разрешает разработчику новые методы только в tests/test_report.py, но orchestrator/advance_gates/module_code.py::_file_findings отклоняет любой новый метод вне зафиксированного перечня функций задачи. Предыдущая сдача уже отклонена. Стоит согласовать coding-standards и проверку SPEC с ограничением общих файлов; для данной задачи блокер снят штатным amend-tests Оператора (ANSWER-1 от 18.12.2026), тест сохранён.

## Реализация и проверки

В orchestrator/report.py добавлены spec_decision_labels, spec_feedback и spec_feedback_html. _render передаёт им готовые tasks/steps; новых обращений к БД у блока нет. Разбор формы делегирован spec_gate_decision.parse, метки проверяются целиком; версия раннего события проверяется именно как int (bool и float отвергаются). Счётчики причин хранят класс и код раздельно, неизвестные причины не попадают в reasons. SHA нормализуется по регистру hex, но никогда не восстанавливается из входа аудита.

17.12.2026 выполнены:

- `python3 -m pytest tests/test_report.py -p no:cacheprovider -p timeout -o timeout=120`: **74 passed**, 1.23 s.
- Временная мутация `_spec_early_event`: `sha.lower()` заменено на `sha`. `python3 -m pytest tests/test_report.py::MetricsHtmlTest::test_early_revision_hex_case_is_same_digest -p no:cacheprovider -p timeout -o timeout=120`: **1 failed**, `AssertionError: 2 != 1` на unique. Мутация снята.
- После восстановления `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2GHPJS3847R0B4EMS5TMF9 tests/test_report.py`: **74 passed**, exit 0 (pytest 1.07 s, итог раннера 0.56 s).
- Единственный добавленный разработчиком тест — малый метод MetricsHtmlTest.test_early_revision_hex_case_is_same_digest. Он проверяет непокрытую прежней планкой эквивалентность двух hex-записей одного SHA. Семь зафиксированных методов автора тестов и все прежние методы, импорты, помощники остаются без правок.

Полный набор tests/ не запускался. Сквозной сценарий остаётся один — зафиксированный AC-8.

## Ручной эталон и сверка AC-9

Разовый опыт выполнен 17.12.2026 через `python3 -` в рабочей копии: чистые функции на словарях, затем SQLite `:memory:`. Живая БД не использовалась для примеров. Ниже ожидания заданы из SPEC до вызова функций; все равенства проверены assert, команда завершилась exit 0. X = spec:counterexample, Y = spec:green-list. Каждый возврат в примерах состоит из входа в spec_gate и перехода operator в spec_writing; разметка передаётся после штатного префикса «возврат из spec_gate: » в действующей форме решения.

| Пример и вход | Ручной эталон | Фактический результат |
|---|---|---|
| T901: решения X,X,Y в первом возврате, X во втором; T902: X | 3 возврата, 5 решений, 5 размеченных решений, 4 пары переход–причина | 3 / 5 / 5 / 4 |
| X в предыдущем примере | decisions=4, returns=3, task_returns={T901:2,T902:1}; повтор внутри T901 и между задачами | Совпало |
| Y — вторая причина того же класса spec | decisions=1, returns=1, task_returns={T901:1}; отдельная строка | Совпало |
| T901–T910: по одному A2 profile_unavailable, analyst_submit, fsm, действие «решение Оператора», SHA текста x | raw=10, unique=10, returns.total=0 | 10 / 10 / 0 |
| T901: SHA(x), повтор SHA(x) с другим explanation, SHA(x\n), null, null | raw=5, unique=2, unknown_revision=2 | 5 / 2 / 2 |
| pass → spec_gate → возврат Оператора; рядом парная запись вердикта | первый pass=1, operator=1, after_pass=1, automatic_fail=0 | Совпало |
| concerns → spec_gate без возврата | первый concerns=1, operator=0, automatic_fail=0 | Совпало |
| fail → spec_writing | первый fail=1, automatic_fail=1, operator=0 | Совпало |
| Исчерпанный fail → spec_gate | первый fail=1, automatic_fail=0 | Совпало |
| Три возврата: старый текст с [spec:x]; валидный файл с [unknown:x] [spec:x]; валидный файл без меток | full=0, partial=1, unknown=2; known=2, labelled=1 | Совпало; причина не угадана из старого текста |
| По одному X в alpha/T901 и beta/T902, steps.target второго равен alpha | По одной задаче с X в каждом проекте, межзадачного повтора внутри проекта нет | Совпало |
| Проект p<script>, задача T<901>; TEXT_MARKER, CLAIM_MARKER, CHECK_MARKER и EXPLANATION_MARKER в свободных полях | Экранированные проект/ID; ни одного свободного маркера в новом HTML | Совпало |
| tasks=[], steps=[] | projects={}, понятное сообщение об отсутствии данных | Совпало |

Пять решений первого примера — именно решения, не пять независимых дефектов. Десять ранних находок не складываются с возвратами. Зафиксированные тесты дополнительно проверяют всю таблицу A2/D2, смену каждого компонента ключа, пропущенные и негодные SHA, неверные actor/action/version/stage/code, перезапись pass новым аудитом, full/partial/unknown и отсутствие новых выборок steps по task_id.

### Свидетельство parse → journal → _all_steps

Использована форма с одним решением:

```text
# Решение Оператора на гейте SPEC

## Решения
### Решение 1
Текст: [spec:counterexample] [spec:green-list] TEXT_MARKER
Утверждения о коде и поведении: опыт: CLAIM_MARKER
Чем проверяется: AC-9; не меняет файлов; CHECK_MARKER
Существующие тесты: нет
Прежние решения: первое решение
Зоны: выполнимо в зонах SPEC
```

Воспроизведение опыта: `sqlite3.connect(':memory:')`, row_factory=sqlite3.Row, `store.create_schema(conn)`, `store.insert_task(conn, 'T901', 'Изолированная сверка', 'spec_writing', 'task/t901', 'alpha', 10.0)`. Текст выше — source. `spec_gate_decision.parse(source)` вернул одно решение. `store.journal(conn, 'T901', 'operator', 'решение', source, session_id='ac9')` и `report._all_steps(conn, store.all_tasks(conn))` вернули текст без изменений; spec_feedback насчитал **0 решений**, поскольку перехода нет.

Затем записаны `store.journal(conn, 'T901', 'fsm', 'state -> spec_gate', session_id='ac9')` и `store.journal(conn, 'T901', 'operator', 'state -> spec_writing', 'возврат из spec_gate: ' + source, session_id='ac9')`. Повторный _all_steps сохранил detail дословно; spec_feedback вернул **1 возврат, known=1, labelled=1, transition_code_pairs=2**. Соединение закрыто. Валидатор и схема не менялись.

### Разовая сверка документа AC-1

В docs/operator-gates.md, разделе «Добровольные метки причин и наблюдение по отчёту», присутствуют пять классов, ASCII-форма кода, размещение в начале «Текст», отдельные counterexample/green-list, добровольность и сохранение основания в действующих полях. Есть примеры двух решений одного возврата, нескольких кодов и повторной метки, а также допустимого решения без меток. Описаны состав/период базовой и следующих десяти задач, раздельные счётчики, частоты на задачу, распределение причин и ограничения сравнения неизвестных данных. Содержательную приёмку AC-1/AC-9 выполняет Оператор по manual-маркерам; разработчик представил свидетельства и не менял отметки приёмки.

## Заключительная сверка

`python3 scripts/codebase_map.py` завершился exit 0. `git diff --check` — exit 0. AST-сравнение tests/test_report.py с HEAD после исключения единственного нового метода показало полное совпадение: зафиксированные методы, прежние методы, импорты, помощники и структура классов не менялись. Проверка guard.test_functions_without_mutation_claim(base, head) не нашла методов без заявки мутации.

Адреса поставки: docs/operator-gates.md:217; orchestrator/report.py:181 (метки), :279 (сводка), :357 (HTML), :1689 (подключение); tests/test_report.py:631 (новый малый тест). Изменены только три зоны SPEC и регенерируемая docs/codebase-map.md. Код оставлен в worktree для автокоммита пульта; merge не выполнялся.

`python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2GHPJS3847R0B4EMS5TMF9/PLAN.md`: **GUARD: ок (1 файлов)**, exit 0; status: ready.

## Закрытие эскалации по ANSWER-1

18.12.2026 ответ Оператора снял причину возврата: дополнительный метод MetricsHtmlTest.test_early_revision_hex_case_is_same_digest закреплён через amend-tests, ручные пометки AC-1 и AC-9 сохранены. По ANSWER-1 последовательность локов: 55793b73 → 9356eced → e23fcf31. Тест не удалён и не изменён. Повторная правка реализации не требуется.

В текущем шаге `artel.py show 01MA2GHPJS3847R0B4EMS5TMF9` подтвердил in_dev, проект artel и ветку задачи; REVIEW.md отсутствует, рабочее дерево чистое. Сверка штатными guard.parse_long_lived_functions_manifest и guard.long_lived_function_digests подтвердила совпадение всех восьми сумм зафиксированных методов tests/test_report.py, включая дополнительный тест регистра hex.

`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2GHPJS3847R0B4EMS5TMF9 tests/test_report.py`: **74 passed**, exit 0, pytest 1.12 s. Это проверка модуля отчёта штатным раннером после обновления фиксации. Полный набор не запускался. Прежняя мутационная проверка и ручной эталон выше сохраняются; повторная мутация закреплённого теста не выполнялась. AC-1 и AC-9 требуют ручного вердикта Оператора; разработчик их не утверждал.

В этом шаге изменены только PLAN.md и NOTE-developer.md в каталоге документов задачи. Код и тесты сохранены, регенерация карты не требуется. Активных вопросов эскалации нет; PLAN возвращён в status: ready.

Заключительная проверка текущего PLAN: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2GHPJS3847R0B4EMS5TMF9/PLAN.md` — **GUARD: ок (1 файлов)**, exit 0. `git diff --check` — exit 0.

## Доработка по ревью R1-F1

План текущей итерации: сохранить проверку действующей формы через parse, извлекать поле «Текст» с исходными комментариями и границами токенов; проверить оба контрпримера и соседние случаи образования меток удалением комментариев. Затем прогнать tests/test_report.py штатным plank-run, регенерировать карту и проверить артефакты guard. Зафиксированные тесты не меняются. Проверки контрпримеров — разовые малые проверки чистых функций, их входы и результаты будут сохранены здесь: добавление нового метода общего файла уже требовало amend-tests (ANSWER-1).

### Результат исправления R1-F1, 18.12.2026

В orchestrator/report.py:181 добавлен _spec_source_text_fields: после успешного parse структура полей определяется по тексту без комментариев, а значения извлекаются из оригинала по карте позиций. Комментарии не склеивают токены, не создают допустимые причины и не скрывают обычный текст перед меткой. spec_decision_labels читает эти исходные значения. Действующий spec_gate_decision.py не менялся. Изменения текущего шага: report.py и регенерированная docs/codebase-map.md; tests/test_report.py без изменений.

Разовый малый unittest через `python3 -` (без БД, файлов и процессов) проверил девять вариантов. Во всех случаях проверены labels, complete, coverage, transition_code_pairs, decisions и набор reasons. В форме каждого примера также был комментарий с фиктивными «### Решение 99» и «Текст: [spec:hidden]»: они не создают решения. Результат: **1 test OK**, девять subTest, exit 0.

| Значение «Текст» (завершается обычным текстом) | Метки | complete | Полнота возврата |
|---|---|---|---|
| `[spec:counter<!--note-->example]` | нет | False | unknown |
| `[spec:counter<!--note-->example] [spec:green-list]` | spec:green-list | False | partial |
| `[sp<!--note-->ec:counterexample] [spec:green-list]` | spec:green-list | False | partial |
| `[spec:counterexample<!--note-->]` | нет | False | unknown |
| `[spec:counterexample]<!--note--> [spec:green-list]` | spec:green-list | False | partial |
| `[spec:counterexample] <!-- [spec:hidden] --> [spec:late]` | spec:counterexample | True | full |
| `<!-- [spec:hidden] --> [spec:late]` | нет | False | unknown |
| `[spec:counterexample]` и `[spec:green-list]` на соседних строках | обе | True | full |
| `[spec:counter<!-- multi` + перевод строки + `line -->example] [spec:green-list]` | нет: пробельный разделитель завершает первый токен, затем начинается обычный текст | False | unknown |

Первые два ряда — ровно контрпримеры ревью: соответственно 0 и 1 пар переход–причина; в обоих known=1, labelled соответственно 0 и 1. Ни один не получает full. Многострочное значение без комментария сохраняет две допустимые метки. Действие возврата во всех случаях — operator/state -> spec_writing после fsm/state -> spec_gate.

Дополнительная мутационная проверка в памяти: временный patch.object возвращал из _spec_source_text_fields поля после spec_gate_decision.parse, воспроизводя прежнюю ошибку. Два subTest с контрпримерами R1-F1 дали **2 failures**: лишняя counterexample. После выхода из patch те же проверки дали **1 test OK**. Файлы при мутации не менялись. Это разовые проверки исправления; закреплённые методы и их суммы сохранены. Нового долгоживущего теста без amend-tests не добавлено.

`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2GHPJS3847R0B4EMS5TMF9 tests/test_report.py`: **74 passed**, pytest 1.12 s, exit 0, timeout 120 секунд. Полный набор не запускался. `python3 scripts/codebase_map.py` и `git diff --check`: exit 0. R1-F1 размечено fixed в реестре REVIEW; окончательное принятие остаётся ревьюверу.

Риск: помощник повторяет распознавание структурных границ действующей формы, поэтому при изменении формата spec_gate_decision.parse его нужно сверять вместе с читателем отчёта. Поведение валидатора, схема БД, FSM и защищённые тесты не менялись. Откат текущей доработки — revert её коммита.

Заключительная проверка текущей итерации: `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/REVIEW.md` — **GUARD: ок (2 файлов)**, exit 0. PLAN status: ready; REVIEW status: changes_requested сохранён, разработчик изменил только запись R1-F1 на fixed. Код оставлен для автокоммита пульта, merge не выполнялся.

## Доработка R1-F1 после ревью итерации 2

План: перед разбором токенов маскировать содержимое HTML-комментариев, сохраняя исходные пробельные границы и недопустимость затронутых токенов. Проверить четыре контрпримера ревью и смежные случаи, включая многострочные и незакрытые комментарии, чистыми функциями; проверить мутацией возврат к прежнему split. Прогнать закреплённый модуль штатным plank-run, обновить карту и проверить артефакты guard. Новые методы tests/test_report.py без amend-tests не добавляются; разовые проверки и их воспроизведение сохраняются в PLAN.

### Результат исправления R1-F1, итерация 2

В orchestrator/report.py:232–240 перед split каждый непробельный символ HTML-комментария заменяется на недопустимый для метки символ NUL. Исходные пробельные границы сохраняются. Поэтому токен, пересечённый комментарием, остаётся недопустимым, а токен из тела комментария не начинается с квадратной скобки и завершает начальную последовательность. Незакрытый комментарий маскируется до конца поля. Маска существует только внутри разбора и в HTML не попадает. Проверка формы через spec_gate_decision.parse и извлечение исходных полей сохранены.

Четыре входа из REVIEW дают ожидаемые результаты: первый — labels=[], unknown; второй — только spec:green-list, partial; третий и четвёртый — labels=[], unknown. В каждом из двух последних вариантов known=1, labelled=0, transition_code_pairs=0 на один возврат. Отдельные запуски на двух задачах подтверждают отсутствие ложного межзадачного повтора hidden.

Разовый малый unittest проверил 18 вариантов: прежние и новые контрпримеры, соседние комментарии, переносы, табуляцию и Unicode-пробел, незакрытый комментарий, маркеры комментария внутри комментария, повтор метки, неизвестный класс, обычный текст перед меткой, комментарий с фиктивным решением. Проверяются labels/complete, coverage, decisions, число возвратов и пар, все строки reasons и отсутствие hidden в HTML. Итог: **1 test OK, 18 subTest**, exit 0.

Мутация в памяти отключила только маску комментариев, сохранив извлечение исходного поля: **7 failures, 0 errors**. После выхода из patch тот же тест снова **OK**. Первая попытка обвязки мутации через Mock(wraps=re) подменила числовую константу DOTALL и дала 18 ошибок стенда; она не была доказательством красноты. В приведённом ниже успешном опыте SimpleNamespace сохраняет реальные атрибуты re. Код файлов при мутации не менялся.

Новых долгоживущих методов не добавлено: общий файл закреплён, ограничение и штатный путь amend-tests уже зафиксированы в «Предложения системе» и ANSWER-1. Эти 18 вариантов — разовые свидетельства исправления, не расширение зафиксированной планки.

Воспроизводимый код опыта (в рабочем каталоге передать в `python3 -`; использует только синтетические строки и словари):

```python
import io
import re
import signal
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from orchestrator import report, spec_gate_decision

signal.alarm(30)
cases = [
    ("[spec:counter<!--note-->example]", [], False),
    ("[spec:counter<!--note-->example] [spec:green-list]",
     [("spec", "green-list")], False),
    ("[spec:counter<!-- [operator:hidden] -->example]", [], False),
    ("[spec:counterexample]<!-- [operator:hidden] -->", [], False),
    ("[spec:counter<!--\n[operator:hidden]\n-->example]", [], False),
    ("[spec:counter<!-- [operator:hidden] -->example] [spec:green-list]", [], False),
    ("[spec:counter<!--note-->example] [spec:green-list] [spec:green-list]",
     [("spec", "green-list"), ("spec", "green-list")], False),
    ("[spec:counterexample] <!-- [operator:hidden] --> [spec:late]",
     [("spec", "counterexample")], True),
    ("<!-- [operator:hidden] --> [spec:late]", [], False),
    ("[spec:counterexample]\n[spec:green-list]",
     [("spec", "counterexample"), ("spec", "green-list")], True),
    ("[unknown:x] [spec:green-list]", [("spec", "green-list")], False),
    ("[spec:counterexample] ordinary [operator:hidden]",
     [("spec", "counterexample")], True),
    ("[sp<!--note-->ec:counterexample] [spec:green-list]",
     [("spec", "green-list")], False),
    ("[spec:counterexample<!--note-->] [spec:green-list]",
     [("spec", "green-list")], False),
    ("[spec:counter<!--first--><!--second-->example] [spec:green-list]",
     [("spec", "green-list")], False),
    ("[spec:counter<!-- [operator:hidden]", [], False),
    ("[spec:counter<!--\t[operator:hidden]\u2003-->example]", [], False),
    ("[spec:counter<!-- [operator:hidden] <!-- [rules:hidden] -->example]",
     [], False),
]
def document(value):
    return (
        "# Решение Оператора на гейте SPEC\n\n## Решения\n"
        "<!--\n### Решение 99\nТекст: [other:hidden]\n-->\n"
        "### Решение 1\nТекст: " + value + " текст\n"
        "Утверждения о коде и поведении: опыт: изолированная сверка\n"
        "Чем проверяется: AC-2; не меняет файлов\n"
        "Существующие тесты: нет\n"
        "Прежние решения: первое решение\n"
        "Зоны: выполнимо в зонах SPEC\n"
    )

class CommentLabels(unittest.TestCase):
    def test_labels_and_returns(self):
        for value, labels, complete in cases:
            with self.subTest(value=value):
                text = document(value)
                self.assertEqual(len(spec_gate_decision.parse(text)), 1)
                self.assertEqual(report.spec_decision_labels(text), {
                    "known": True, "decisions": [
                        {"number": 1, "labels": labels, "complete": complete}
                    ]})
                tasks = [{"id": task, "target": "alpha"}
                         for task in ("T901", "T902")]
                steps = []
                for task in tasks:
                    for actor, action, detail in [
                        ("fsm", "state -> spec_gate", ""),
                        ("operator", "state -> spec_writing",
                         "возврат из spec_gate: " + text),
                    ]:
                        steps.append(dict(id=len(steps) + 1, task_id=task["id"],
                                          actor=actor, action=action, detail=detail))
                summary = report.spec_feedback(tasks, steps)
                project = summary["projects"]["alpha"]
                coverage = "full" if complete else "partial" if labels else "unknown"
                self.assertEqual(project["coverage"],
                                 {key: 2 if key == coverage else 0
                                  for key in ("full", "partial", "unknown")})
                self.assertEqual(project["decisions"],
                                 {"known": 2, "labelled": 2 if labels else 0})
                self.assertEqual(project["returns"]["total"], 2)
                self.assertEqual(project["transition_code_pairs"], 2 * len(set(labels)))
                self.assertEqual(
                    {(r["class"], r["code"]): (r["decisions"], r["returns"],
                                               r["task_returns"])
                     for r in project["reasons"]},
                    {label: (2, 2, {"T901": 1, "T902": 1}) for label in set(labels)})
                self.assertNotIn("hidden", report.spec_feedback_html(summary))

def run():
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(CommentLabels))
    return result, output.getvalue()

result, output = run()
print("Исправление: " + output)
assert result.wasSuccessful()
real_sub = re.sub
proxy = SimpleNamespace(**vars(re))
proxy.sub = lambda pattern, repl, string, *args, **kwargs: (
    string if pattern == r"<!--.*?(?:-->|$)"
    else real_sub(pattern, repl, string, *args, **kwargs))
with patch.object(report, "re", proxy):
    result, output = run()
    print("Мутация без маски комментариев:",
          len(result.failures), "failures,", len(result.errors), "errors")
    assert result.failures and not result.errors
result, output = run()
print("После снятия мутации: " + output)
assert result.wasSuccessful()

```

Проверки 18.12.2026:

- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2GHPJS3847R0B4EMS5TMF9 tests/test_report.py` — **74 passed**, pytest 1.16 s, exit 0; timeout 120 секунд.
- `python3 scripts/codebase_map.py` — exit 0.
- `git diff --check` — exit 0.
- Diff кода: только orchestrator/report.py (8 добавленных строк, одна заменённая) и штатно регенерированная docs/codebase-map.md. tests/, валидатор, схема и FSM не менялись. Полный набор tests/ не запускался.

R1-F1 размечено fixed с описанием исправления; статус REVIEW остаётся changes_requested, принятие — за ревьювером. Риск и откат прежние: читатель зависит от формы валидатора; откат — revert коммита доработки. Код оставлен в worktree для автокоммита пульта; merge не выполнялся.


Заключительная проверка итерации 2: `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/REVIEW.md` — **GUARD: ок (2 файлов)**, exit 0. PLAN status: ready; активных вопросов эскалации нет.
