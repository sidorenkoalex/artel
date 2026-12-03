# Записка developer

## Выяснено
- Правка кода готова (коммит abe3ce650): `orchestrator/appendix_tree.py:272` — `Path(tempfile.mkdtemp(...)).resolve()` + комментарий; карта регенерирована. Долгоживущий файл + `tests/test_appendix_tree.py`: 9 passed.
- Переход `in_dev -> verifying` отклонён гейтом формы: случайный вход без закреплённого зерна в ЗАЛОЧЕННОМ файле test_author `tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py` (строки 46, 48, 119). Разработчик его править не вправе.

## Не сработало
- Сдача `ready` — гейт формы откажет при любом коде.

## Где остановился
- PLAN.md: status: escalate, вопрос — `amend-tests` (зерно литералом / убрать random) или возврат в tests_writing. После правки теста — снять escalate, сдать ready без правок кода.

## Чего не хватило
- preflight test_author не ловит правило «случайный вход без зерна», которое ловит гейт формы на in_dev.
