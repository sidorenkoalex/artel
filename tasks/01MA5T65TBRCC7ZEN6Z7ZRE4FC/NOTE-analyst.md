## Выяснено
БД: задача spec_writing, прежний пилот 01M9QYWYGT87NBS7FFATAS7SHG — killed. HEAD ветки d190b619643d62fb2edd7502007b439a8651b052 совпадает с исходной редакцией ТЗ, содержит С2.4а в role_prompt.py:292–314. Прямая зона — docs/operator-gates.md; три защищённых документа — одним приложением PLAN. Только разовые проверки и ручной эталон, без tests/.
_pult.artifact_text читает DOCS_REVISION, branch_diff — закоммиченный DIFF_BASE..HEAD (plank_helper.py:89–112); проверку после автокоммита запускает in_dev (fsm_advance.py:950), ревьювер независимо проверяет сохранённую редакцию.
Пример 127 уже держит CuratedHomeTest.test_ac1_node_missing_127_diagnoses_execution_before_conditional_login. CuratedHomeTest наследует unittest.TestCase; другие классы файла наследуют TmpRootTest. Стиль и цепочку вызовов нужно проверять у конкретного места, а не всего файла. Формат С1 удерживает tests/test_invariants.py::test_spec_counterexample_contract (2331–2396), менять его не требуется.

## Не сработало
Команда cat отсутствует в PATH; чтение выполнено через pathlib штатным python3. Большие объединённые выводы обрезались; нужные фрагменты перечитаны адресно.

## Где остановился
SPEC готов, status: ready, 11 AC, budget_usd: 45. AC-1–AC-9 и AC-11 — ручной разовый эталон и свидетельства; AC-10 — исполняемая разовая проверка сохранённого состава через _pult. Долгоживущих тестов нет. Приложения вынесены из прямых zones. Решение о монолите оставлено гейту SPEC.
Проверки: python3 scripts/guard.py <каталог документов>/SPEC.md — GUARD: ок (1 файлов); spec_green_check.check — expected=actual=пустое множество, отказа нет; plan_route_input распознал три пути приложения; git status --short пуст. Код репозитория не менялся, QUESTIONS не создавался.

## Чего не хватило
Потребовалось сопоставить размещение, стиль и закрепление: skills/test-authoring.md:143–169, docs/operator-session.md:274–365, role_prompt.py:292–314.

## Предложения системе
В окружении этого шага cat отсутствует в PATH (exit 127); чтение удалось штатным python3 через pathlib. В справке окружения полезно явно назвать доступный способ чтения файлов.
