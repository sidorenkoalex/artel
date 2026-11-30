# Записка test_author

## Выяснено
- Все AC — в долгоживущих файлах (SPEC: «в новом долгоживущем файле tests/test_01m70s13qh8bae8jet84dpza7b_*.py»);
  каталог acceptance_tests/ пуст, `plank-run` поэтому отвечает «планки нет» — это ожидаемо, файлы гонялись pytest напрямую.
  - `tests/test_01m70s13qh8bae8jet84dpza7b_protection_rules.py` — малый: AC-1, AC-7, AC-9, AC-10 (48 случаев).
  - `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py` — средний: AC-2…AC-6, AC-8 (145 случаев, ~4.5 мин).
  - `tests/test_01m70s13qh8bae8jet84dpza7b_compose_fifo.py` — большой: случаи канала AC-6, AC-8 (дочерний python,
    `start_new_session`, предел 30 с).
- Песочница среднего/большого: `real_git` + `make_project_repo` + `store.insert_task` + `workspace.ensure`;
  деревья — рабочая копия задачи и «дерево мержа» (`git worktree add --detach` клона во временном каталоге).
  Запись проекта пишется в config.TARGETS (плоский вид, как в role_requests.py); `no_paths` без кавычек (yamlmini).
- Рабочая копия на 1ab39a6e2, origin/main 3a04f06cb: в main COMPOSE_OVERRIDE_RULE «3: … +init», в ветке «2: …».
  Литерал «3: …» для AC-7 взят из `git show 4a90f245:orchestrator/acceptance.py`.
- `config.is_protected_path` не знает маски `<каталог>/**` — AC-1 считает ожидание формулой `is_protected_path`.
- Случай (д): любой `git replace` даёт непустые refs/replace → отказ треб. 11 заслонил бы текст с полем.
  Замена заводится под GIT_REPLACE_REF_BASE=refs/alt-replace/, переменная выставлена процессу теста.
- `os.fork` не годится для потомка: `store.db_usable()` (sqlite mode=ro) в форк-потомке отвечает False.
- Валидация стабом (временная правка acceptance.py и doctor/project_checks.py, откат `git checkout --`): все
  195 случаев зелёные; мутации стаба пойманы: ls-tree без --full-tree (л), проверки git только по realpath (а, и),
  refs/replace не проверяются (ж), недоступная база пропускает сверку (м).
- На коде ветки: малый 47 красных/1 зелёный (AC-7б), средний 121/24, большой 2/0; preflight — все проверки пройдены.

## Не сработало
- Составные команды Bash (`;`, `&&`, `|` с sed) требуют подтверждения — по одной команде.
- Подпроцесс через fork (см. выше).

## Где остановился
- Шаг завершён: три файла в tests/, preflight пройден. Карта кода (docs/codebase-map.md) не регенерирована —
  правка вне tests/ test_author недоступна (пульт откатит); её обновит разработчик/оркестратор.

## Чего не хватило
- Как ведёт себя `store.db_usable` в форк-потомке — нашёл только прогоном стаба.
