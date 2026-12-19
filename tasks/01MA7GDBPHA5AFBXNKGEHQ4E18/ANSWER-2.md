---
task: 01MA7GDBPHA5AFBXNKGEHQ4E18
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Толкование AC-3 по вопросам test_author из NOTE-test_author.md, редакция b774f8e3801dec36574c25adf06e1797347bae06. Варианты 1А и 2А. SPEC, зоны и бюджет без изменений. Сохранить буквальное сравнение. Использовать одну новую функцию AC-3 в tests/test_measure.py. Ожидаемые строки в тесте задаются самостоятельными литералами.

### 1. mutations_diff

На входе список словарей. Поле number — целое, file, function, kind и patch — строки. Это вход форматирования, он не диктует внутреннюю схему плана. Номер 2 относится к заявленной мутации и подаётся первым. Форматирование идёт по возрастанию номера. Заголовок начинается с # mutation-, номер дополнен нулями слева минимум до трёх знаков. Текст патча сохраняется, лишних пустых строк между блоками нет. В примере каждый патч уже заканчивается LF.

~~~python
mutations = [
    {"number": 2, "file": "orchestrator/calc.py", "function": "price",
     "kind": "заявленная mutation-001.diff",
     "patch": "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n def price(n):\n-    return n * 9\n+    return n * 8\n"},
    {"number": 1, "file": "orchestrator/calc.py", "function": "price",
     "kind": "возврат None",
     "patch": "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n def price(n):\n-    return n * 9\n+    return None\n"},
]
expected_diff = (
    "# mutation-001 orchestrator/calc.py::price возврат None\n"
    "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n"
    " def price(n):\n-    return n * 9\n+    return None\n"
    "# mutation-002 orchestrator/calc.py::price заявленная mutation-001.diff\n"
    "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n"
    " def price(n):\n-    return n * 9\n+    return n * 8\n"
)
~~~

### 2. outcomes_text

Назначать t1, t2 и далее по первому появлению полного id. Вывести всю шапку в этом порядке, затем все исходы в порядке входа. После # один пробел, между коротким и полным именем табуляция, между полями данных табуляция. Разделитель строк LF, в том числе после последней. Никакой дополнительной строки заголовков. Сохранить значения control, file, others из measure.py и текст исхода. Числовой номер мутации и номер прогона — десятичные без дополнения нулями.

~~~python
z = "tests/test_z.py::test_price[два слова]"
a = "tests/test_a.py::test_note"
records = [
    {"mutation":"control","scope":"file","seed":"s1","run":1,"id":z,"outcome":"passed"},
    {"mutation":"control","scope":"others","seed":"s1","run":1,"id":a,"outcome":"passed"},
    {"mutation":1,"scope":"file","seed":"s1","run":1,"id":z,"outcome":"passed"},
    {"mutation":1,"scope":"others","seed":"s1","run":1,"id":a,"outcome":"failed"},
]
expected_tsv = (
    "# t1\ttests/test_z.py::test_price[два слова]\n"
    "# t2\ttests/test_a.py::test_note\n"
    "control\tfile\ts1\t1\tt1\tpassed\n"
    "control\tothers\ts1\t1\tt2\tpassed\n"
    "1\tfile\ts1\t1\tt1\tpassed\n"
    "1\tothers\ts1\t1\tt2\tfailed\n"
)
~~~

Эти примеры проверяют только форматирование, четыре строки не изображают полный замер. Первый id идёт последним по алфавиту. Сортировка вместо порядка появления, потеря пробела или кириллицы, выдача полных id в данных и неверная нумерация отличимы по двум литералам.

Проверка сессии на пине 533f26e604cbcb618f385f0c410ecb98dd14c4ce. Вызваны mutation_sites и mutation_patch для price, получен первый патч. Проверены разбор обоих патчей через patch_targets, постоянные значения областей и контроля, взаимно однозначное восстановление исходных четырёх записей из литерала TSV. Это проверка данных примера. Команды measure и новых функций на этом пине пока нет.
