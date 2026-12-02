"""Пометки эскалации критериев: SPEC требует долгоживущих тестов модуля, импорт которого guard запрещает долгоживущим файлам.

Группа: разовый
Красен до реализации: тестов в файле нет — только пометки escalate; тесты критериев написаны в tests/test_artifact_branch.py и tests/test_auto.py и красны на базе провалом проверки «имя есть».

Противоречие. SPEC (общие условия «Критериев приёмки», ADR-0033 п.7, А6)
велит писать AC-1 — AC-4, AC-6 в новый долгоживущий файл модуля
tests/test_artifact_branch.py, AC-5 — в tests/test_auto.py; AC-3 требует
заглушить gitcmd.subprocess.run, AC-5 — вызвать
artifact_branch.repeated_hook_refusal. Выход из tests_writing отклоняет
оба файла: scripts/guard.py:4135 (_GIT_MODULES = orchestrator.gitcmd,
orchestrator.artifact_branch) и :4277–4279 — признак «git-модуль» на
строке импорта (предпроверка: tests/test_artifact_branch.py:13,
tests/test_auto.py:12); правило — ADR-0020 п.2 «импорт
gitcmd/artifact_branch … в долгоживущем файле — отказ». Тест модуля
artifact_branch без импорта artifact_branch невозможен; обход через
importlib/чужой модуль — обман проверки, не решение.

Варианты ответа (дефолт — 1):
1. Оператор снимает признак «git-модуль» для импорта модуля, который файл
   тестов модуля из зон проверяет (правка guard/ADR-0020 отдельной задачей
   или мандатом), — файлы tests/ остаются как написаны.
2. Тесты переносятся в планку acceptance_tests/ (группа «разовый»
   вопреки природе свойства) — SPEC правится: общие условия и А2.
3. Иное решение Оператора.
"""

# AC-1: escalate — долгоживущий tests/test_artifact_branch.py обязан импортировать orchestrator.artifact_branch, guard отклоняет импорт признаком «git-модуль» (scripts/guard.py:4135, ADR-0020 п.2): снять признак для файла тестов модуля из зон или перенести тесты в разовую планку?
# AC-2: escalate — то же противоречие: hook_refusal_text — функция artifact_branch, её долгоживущий тест в tests/test_artifact_branch.py отклоняется признаком «git-модуль»; снять признак или перенести в разовую планку?
# AC-3: escalate — то же противоречие, сверх того AC-3 требует заглушки gitcmd.subprocess.run (импорт orchestrator.gitcmd — тот же признак «git-модуль»); снять признак или перенести в разовую планку?
# AC-4: escalate — то же противоречие: repeated_hook_refusal — функция artifact_branch, долгоживущий тест отклоняется признаком «git-модуль»; снять признак или перенести в разовую планку?
# AC-5: escalate — tests/test_auto.py по AC-5 вызывает artifact_branch.repeated_hook_refusal (и берёт PUSH_REASON_HOOK) — импорт artifact_branch отклоняется признаком «git-модуль»; снять признак или перенести в разовую планку?
# AC-6: escalate — то же противоречие: journal_push_outcome — функция artifact_branch, долгоживущий тест отклоняется признаком «git-модуль»; снять признак или перенести в разовую планку?
