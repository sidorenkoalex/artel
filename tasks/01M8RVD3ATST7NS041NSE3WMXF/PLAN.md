---
task: 01M8RVD3ATST7NS041NSE3WMXF
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: amend-tests в общем файле модуля и флаг --accept-module-code (Т6а-2)

## Подход
Одна функция обзора общих файлов `_review_shared` (`orchestrator/amend.py`)
делает все проверки требований 1, 3, 4, 6 до первой записи и возвращает
итог `_SharedReview` (новый перечень функций общих файлов, строки перечня
кода вне функций, принятые файлы, добавленные функции, узлы прогона,
тексты функций задачи для трассируемости). Её зовут обе формы команды:
`_cmd_amend_tests` (новая голова — байты рабочей копии, эталон чужих
функций — голова кодовой ветки) и `_cmd_amend_tests_from_branch` (новая
голова — блоб головы кодовой ветки, эталон — база ветки `gitcmd.diff_base`).
Пути исполнения записи (`_amend_plank_only`, `_amend_with_long_lived`,
ветка `--from-branch`) получают итог необязательным именованным аргументом
`shared` и лишь добавляют его строки в перечни, вывод и журнал — так
пересчёт Т5 по перечню файлов и путь только планки не теряют строк общих
файлов. Блобы читаются байтами `acceptance_gates.blob_bytes`; сумма кода
вне функций — `guard.code_outside_tests_digest`; находка (а) Т6а-1 — из
`module_code.module_code_findings` на голове кодовой ветки (закоммиченная
правка → нужен флаг) и `module_code._file_findings` по байтам рабочей копии
(правка только рабочей копии → без флага).

Нормализация дампа (требование 7) — `guard.normalize_ast_dump`: проход по
тексту с пропуском строковых литералов `repr`, снятие полей `имя=[]` только
вне литералов; на форме 3.13 тождественна, поэтому суммы Т6а-1 прежние.

Флаг `--accept-module-code` в `orchestrator/artel.py` передаётся в
`cmd_amend_tests` только при наличии — без флага вызов побайтно прежний.

## Шаги
1. `scripts/guard.py`: `normalize_ast_dump` + вызов из тела
   `code_outside_tests_digest` (AC-4).
2. `orchestrator/artel.py`: флаг, справка, описание команды.
3. `orchestrator/amend.py`: `_review_shared` и помощники; подключение в
   обе формы и оба пути записи; отказ без флага `_refuse_module_code_flag`;
   отказ незакоммиченной правки общего файла при `--from-branch`
   (`_refuse_dirty_shared`) вне условия `long_diverged`; статические
   проверки головы кодовой ветки вынесены в `_refuse_code_head_static`
   (вызов из `_check_code_head_long_lived` прежний по смыслу).
4. Регенерация `docs/codebase-map.md`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 3 |
| 2 | 3 |
| 3 | 2, 3 |
| 4 | 3 |
| 5 | 3 |
| 6 | 3 |
| 7 | 1 |
| 8 | 3 (`shared` пуст → `review is None`, прежний путь) |
| 9 | 1–3 (имена и подписи закрытых функций прежние, новые аргументы — именованные с дефолтом) |

Проверка: `tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py` (39
passed), `tests/test_01m8rvd3atst7ns041nse3wmxf_normalize_dump.py` +
`tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py` (52 passed);
соседние: `test_amend.py`, `test_amend_remove.py`,
`test_01m8rmm0e4vhef5cdce1nrey70_outside_digest.py`,
`test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py` (100 passed),
`test_amend_long_lived.py`, `test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py`
(28 passed), `test_01m5gxzk..._amend_labelled.py`,
`test_01m5hj3y..._amend_plank_only.py`, `test_01m4jd36..._amend_pult.py`,
`test_01m4kaj0..._amend_network_scope.py`, `test_01m5mvsp..._amend_lint.py`,
`test_01m42nbc..._amend_cleanup.py` (48 passed).

Итерация 2 (ревью R1-F1): `_cmd_amend_tests_from_branch` передаёт тексты
функций задачи общих файлов (`review.trace`) в трассируемость
`_branch_traceability_errors` — требование 5 теперь выполнено в обеих
формах. Свойство не покрыто залоченными файлами задачи (их тест
трассируемости — только форма из рабочей копии), поэтому добавлен свой
тест `tests/test_amend_shared_traceability.py`: AC-2 покрыт лишь
добавленной функцией общего файла, обе формы команды × обе формы лока —
4 passed; мутация «`review.trace` не передан» краснит оба случая
`--from-branch`. Вместе с `amend_shared`, `test_amend_long_lived.py`,
`..._amend_functions.py` — 71 passed.

## Влияние на систему
- Сужается отказ «за пределами» (`_cmd_amend_tests`): правка общего файла
  задачи с перечнем функций проходит, но только под проверками чужих
  функций, повторного определения и флага — записано в «Матрице
  неослабления» SPEC (решение 5 гейта SPEC). Правка иных файлов `tests/` —
  прежний отказ.
- `code_outside_tests_digest`: значение на 3.13 прежнее (нормализация
  тождественна), тесты Т6а-1 зелёные без правки.
- Гейт Т6а-1, сверка перечня Т5, `is_long_lived`, файлы «только чтение» не
  менялись. Задача без общих файлов идёт прежним путём (`review is None`).
- Откат — revert merge-коммита задачи; формат перечня кода вне функций —
  формат Т6а-1, новых хранилищ нет.

## Риски
- `_review_shared` использует закрытый `module_code._file_findings` для
  находки (а) по байтам рабочей копии: публичная `module_code_findings`
  читает только git. Модуль — только чтение; при смене подписи
  `_file_findings` форма из рабочей копии сломается громко (TypeError), не
  молча.

## Предложения системе
- `python3 -c "from orchestrator import checkpoint"` падает циклическим
  импортом (`checkpoint → fixation → workspace → lease → artifact_branch →
  fixation.FIXATION_AUTHOR_NAME`): файл тестов, импортирующий `checkpoint`
  первым (`tests/test_01m5hj3yfbvk8tsr7vq7jpyj7c_amend_plank_only.py`),
  не собирается в одиночном прогоне — проходит только после других модулей.
  Класс «тест зелёный лишь при определённом порядке сбора».
- Сторож роли отклоняет `pytest -n` (xdist) как полный прогон даже на трёх
  явно названных файлах — долгие файлы задачи (4 мин) приходится гнать
  последовательно.
