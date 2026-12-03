---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/test_lint.py, orchestrator/advance_gates/test_form.py, tests/test_test_lint.py, tests/test_test_form.py
budget_usd: 50
---

# SPEC: правило гейта формы — предмет теста настоящие файлы набора

## Контекст
ADR-0033 п.13 (`docs/adr/0033-test-suite-rules.md:31`) запрещает постоянные
тесты о тестах — тесты, предмет которых настоящие файлы `tests/` (их текст,
состав, форма) или исполнение другого настоящего теста; разовые проверки
такого рода по п.11 (`:26`) живут в документах задачи. Правило ничем не
исполняется (находка ревизии CR-2026-12-02-4): 01.12 в `tests/` слиты три
постоянных файла на 622 строки с обходом `tests/`, загрузчиком unittest по
настоящим модулям набора и вызовом чужих тестов. Задача добавляет гейту
формы (`orchestrator/advance_gates/test_form.py`) новое правило
`test_lint.suite_subject_findings`, которое находит такие функции у
добавленных и изменённых функций — по образцу правила случайного входа
`test_lint.random_input_findings` (задача 01M8W8S2RTQNM3BG6YGGKM585K).

## Требования

1. Новое правило формы «предмет теста — настоящие файлы набора» в
   `orchestrator/test_lint.py` — отдельной открытой функцией
   `suite_subject_findings(source, rel, base=None)` по образцу
   `random_input_findings` (`orchestrator/test_lint.py:355`): та же
   сигнатура, вывод той же формы — словарь «`<путь>::<функция>` или
   `<путь>::<Класс>::<метод>` → [«строка N: предмет теста — настоящие файлы
   набора: <признак>; разовая проверка — в документы задачи (ADR-0033
   п.11)»]», отбор функций по базе — внутри самой функции (требование 4).
   Функции — те же, что у `findings` (`top_level_functions`,
   `orchestrator/test_lint.py:229`; тело вместе с вложенными функциями);
   код уровня модуля вне функций правило не проверяет. Корень от `__file__`
   и связанные с ним имена модуля и функции — помощниками `_mentions_file`,
   `_rooted`, `_bound_names`, `_path_parts`; список с `"pytest"` —
   помощниками `_is_child_literal`, `_carries_child`
   (`orchestrator/test_lint.py:606`, `:611`), без копий: если помощнику
   нужен параметр (только литерал `"pytest"`, без признака `…artel.py`), он
   добавляется так, что вывод `_medium_findings` и `size_findings` не
   меняется. Сломанный исходник — `SyntaxError`, как у `findings` и
   `random_input_findings`; база, которая не разбирается, — базы нет
   (судятся все функции).
2. Признаки (у функции — по находке на каждый признак и строку). Имена,
   связанные присваиванием или импортом, учитываются и на уровне модуля, и
   внутри функции.
   - а) **обход каталога `tests/`**: вызов `glob`, `rglob`, `iterdir`,
     `walk` у пути либо функций os.walk, os.listdir, os.scandir, glob.glob,
     glob.iglob с путём, где путь идёт от `__file__` (прямо или через имя
     модуля или функции). `walk` даёт признак только как функция os.walk
     или метод `walk` у пути (объекта `Path`); `ast.walk` и `walk` прочих
     получателей — не обход каталога, признака не дают при любом аргументе.
     «Путь от `__file__`» (здесь и в 2в(1)) — путь только от голого имени
     `__file__` и от `<модуль>.__file__`, где модуль — пакет `tests` или
     модуль `tests.<имя>`; путь от `<модуль>.__file__` модуля вне `tests`
     (например `orchestrator`) — не путь от `__file__`, признака не даёт.
     Уровень корня: `__file__` с ровно одним шагом
     вверх (`.parent`, `.resolve().parent`, os.path.dirname один раз) —
     каталог `tests/`, обход от него и от любого пути под ним — признак при
     любых литералах; два шага и больше — корень репозитория.
     `Path(__file__).parents[k]` и `Path(__file__).resolve().parents[k]` с
     целым литералом `k` — это k+1 шагов вверх (`parents[0]` — каталог
     `tests/`, `parents[1]` — корень репозитория); `parents` с нелитеральным
     индексом — уровень не определяется, признак. Путь от корня
     репозитория освобождается, только если первый сегмент-каталог его
     литералов — каталог, отличный от `tests`; литералы — части пути (`/`,
     `joinpath`, os.path.join) и шаблон в аргументе `glob`, `rglob`;
     сегмент-каталог — непустой, не `.`, не `..`, без символов шаблона `*`,
     `?`, `[`. Сегмент `..` в литералах пути, корень, уровень которого не
     определяется (имя из переменной цикла, из параметра), и путь без
     литералов — признак. Исключение для переменной цикла: имя переменной
     цикла `for` (оператора или `for` генератора и включения) в пути от
     корня репозитория считается литералом-сегментом, если цикл идёт по
     литеральному кортежу или списку строк либо по имени, связанному на
     уровне модуля или функции с таким литералом, и каждое значение перечня
     — сегмент-каталог, отличный от `tests` (по правилу сегмента выше); тогда
     путь освобождается, как при литерале. Если среди значений перечня есть
     `tests`, шаблон или `..` (или значение — не сегмент-каталог), — признак,
     как прежде. Примеры: `ROOT / "orchestrator"` и
     `ROOT.glob("orchestrator/*.py")` при `ROOT` с двумя шагами вверх — не
     признак; `for d in PULT_DIRS: (ROOT / d).rglob("*.py")` при
     `PULT_DIRS = ("orchestrator", "scripts")` уровня модуля — не признак;
     `ROOT / "tests"`, `ROOT.rglob("*.py")`,
     `Path(__file__).parent / "sub"`, `Path(__file__).parent / ".." /
     "tests"`, `CODE_ROOT / rel` для `rel` из перечня с `"tests"` — признак;
   - б) **вызов тестовой функции другого файла набора**: вызов имени,
     импортированного из модуля `tests.<имя>` (`from tests.<имя> import …`),
     либо атрибута модуля `tests.<имя>`, доступного через
     `import tests.<имя> [as …]` или `from tests import <имя> [as …]`.
     Тестовое имя судится по ПОСЛЕДНЕМУ сегменту вызываемого имени: вызов
     даёт признак, если последний сегмент — тестовое имя (начинается с
     `test` или `Test` либо оканчивается на `Test`) или `run`, `debug` у
     тестового класса. Вызов прочих атрибутов импортированного тестового
     класса (`setUp`, `tearDown`, `setUpClass`, `tearDownClass`, помощники)
     признака не даёт. Сегменты самого пути модуля (`tests`, `test_other`)
     признака не дают. Примеры: `old.test_y()`, `old.ProbeTest("test_z")`,
     `old.ProbeTest.test_x(self)`, `old.ProbeTest("test_z").run()` —
     признак; `RealPultGitTest.setUp(self)` при
     `from tests.test_git_fixation import RealPultGitTest`,
     `old.ProbeTest.helper()`, `tests.test_other.gh_spy()` и
     `test_other.helper()` — не признак. Модуль самого файла (`rel`) и
     модули песочниц (функция `is_sandbox_source_path`) признака не дают;
   - в) **запуск pytest или загрузчика unittest по настоящему файлу
     набора**:
     (1) вызов pytest.main (с учётом `pytest_aliases`) с аргументом-списком,
     либо вызов, первый позиционный аргумент или аргумент `args=` которого
     — список или кортеж, несущий `"pytest"`: литерал элементом, имя,
     связанное с таким списком, или раскрытие `*имя` такого имени внутри
     списка. Такой список — запуск, только если вызов — функция модуля
     `subprocess` (или имя, импортированное из него) либо pytest.main, или
     если в списке (с раскрытыми `*имя`) `"pytest"` стоит первым элементом
     либо сразу после элемента `"-m"`; иначе список с `"pytest"` — не
     запуск (кортеж-перечень значений вроде
     `rng.choice(("full-suite", "pytest", "tests"))` признака не даёт).
     Признак — если запуск и среди
     элементов того же списка (включая раскрытые `*имя`) есть путь от
     `__file__`, имя, связанное с ним, или строковый литерал, равный `tests`
     либо начинающийся с `tests/`. Исключение (требование 3 главнее):
     относительный строковый литерал `tests` или `tests/…` признака не
     даёт, если у того же вызова есть именованный аргумент `cwd=`, выражение
     которого упоминает имя `tmp_path` или `tmp_path_factory`, вызов функции
     модуля `tempfile` или имя, связанное с вызовом функции модуля
     `tempfile`. Связанным с таким вызовом считается имя цели `with … as`,
     где выражение `with` — такой вызов, и имя, присвоенное выражению,
     которое упоминает такое имя или `tmp_path`/`tmp_path_factory` (по
     цепочке присваиваний внутри функции). Путь от
     `__file__` в списке остаётся признаком при любом `cwd=`. Иначе
     именованные аргументы (`cwd=`, `env=`) признака не дают и не снимают:
     `cwd=str(Path(__file__).parent)` при запуске pytest по файлу из
     `tmp_path` — не признак;
     (2) вызов `loadTestsFromModule`, `loadTestsFromName`,
     `loadTestsFromNames`, `discover` с аргументом: строковым литералом
     `tests.…` или `tests/…`; именем, связанным с таким литералом; вызовом
     importlib.import_module от такого литерала или имени; именем, связанным
     с таким вызовом; именем, импортированным из `tests.<имя>`, или модулем
     `tests.<имя>`; у `discover` — также путём от `__file__`. Вызов
     `loadTestsFromTestCase` — признак, если аргумент — имя, импортированное
     из `tests.<имя>` (кроме модулей песочниц и своего файла), или атрибут
     модуля `tests.<имя>`.
3. Граница «не находка» (п.13: код пульта, проверяющий тесты, на образцах):
   путь под `tmp_path`, `tempfile` или корнем песочницы config.ROOT; модуль,
   загруженный из временного файла (importlib.util.spec_from_file_location);
   строка вида `"tests/test_probe.py"`, переданная как метка в функцию
   пульта, а не элементом списка запуска pytest, либо элементом списка
   запуска pytest при `cwd=` от временного каталога (требование 2в(1));
   текст образца внутри
   строкового литерала; импорт из `tests.<имя>` фикстуры или помощника, имя
   которых не тестовое; вызов тестовой функции своего же файла; дочерний
   `artel.py`.
4. Отбор добавленных и изменённых функций — внутри
   `test_lint.suite_subject_findings` по аргументу `base`, тем же сравнением
   узлов, что у `random_input_findings` (`orchestrator/test_lint.py:366-387`):
   функция, чей узел (`ast.dump` без номеров строк) совпадает с узлом
   функции того же адреса в базе, находки не даёт; без базы судятся все
   функции. Отбор «функции, новые или изменённые относительно базы» — один
   помощник в `orchestrator/test_lint.py`, им пользуются и новое правило, и
   `random_input_findings`; копии отбора в новом правиле нет. Поведение
   `random_input_findings` не меняется: тесты
   `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py` и
   `tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py` остаются зелёными без
   правок. `guard.lint_errors_from_files`, `test_lint.findings` и их вывод не
   меняются; `scripts/guard.py` задача не правит.
5. `test_form.form_findings` зовёт новое правило напрямую, третьим вызовом
   `test_lint` рядом с правилом случайного входа: находки
   `test_lint.suite_subject_findings(head, path, base)` строками
   «`<ключ>: <текст>`» (как у `random_input_findings`,
   `orchestrator/advance_gates/test_form.py:53-56`) добавляются к находкам
   ожидания, живых файлов, стиля и случайного входа — для каждой
   разбираемой головы, включая `tests/sandbox.py` (исключения для него у
   нового правила нет). Отсюда правило действует во всех четырёх
   вызывающих местах `form_findings` на их прежних условиях (артель, не
   канарейка): на `in_dev → verifying` (`orchestrator/fsm_advance.py`) и на
   гейте мержа (`orchestrator/fsm_merge_gate.py:211`) — для добавленных и
   изменённых функций любого файла ветки, на выходе из `tests_writing`
   (`orchestrator/advance_gates/tests_writing.py:721-723`) и в
   предварительной проверке (`orchestrator/preflight.py:198-200`) — для
   функций, дописанных в файл тестов модуля, как у А5 поправки ADR-0033.
   Действие отказа, класс отказа, порядок гейтов и обработка сбоя git не
   меняются.
6. Подсказка `_hint` гейта формы
   (`orchestrator/advance_gates/test_form.py:69-77`) дополняется фразой
   «предмет теста — настоящие файлы набора: разовая проверка — в документы
   задачи (ADR-0033 п.11)»; остальной текст подсказки не меняется.
7. Существующие тесты не меняются. Файлы
   `tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py`,
   `tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py`,
   `tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py`,
   `tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py` не трогаются: их
   неизменённые функции находок не дают.
8. В PLAN — одноразовый замер (не тест): правило по всем файлам `tests/`
   базы без отбора по функциям — число находок по признакам и таблица
   адресов с пометкой «тест о тестах» или «ложная находка». Ложная находка
   у теста кода пульта на образцах во временной песочнице — дефект правила,
   исправляется в этой задаче до сдачи.
9. Приложением PLAN (защищённые пути, правка — только приложением для
   Оператора):
   - `skills/test-authoring.md`, перечень правил долгоживущего файла (после
     пункта о литерале `tasks/`): функция `tests/` не обходит каталог
     `tests/` от `__file__`, не вызывает тестовую функцию другого файла
     `tests/` и не запускает pytest или загрузчик unittest по настоящему
     файлу набора — такую проверку пиши разовой в документах задачи
     (ADR-0033 пп.11, 13), а образцы для кода пульта, проверяющего тесты,
     держи во временной песочнице; находку даёт гейт формы.
   - `skills/spec-authoring.md`, раздел «Проверки, которые держит пульт»:
     критерий, предмет которого — настоящие файлы `tests/` (их состав, текст,
     исполнение другого теста), — разовый, в документах задачи; долгоживущий
     тест на него гейт формы отклоняет (ADR-0033 пп.11, 13).
   - `skills/spec-audit.md`, пункт «в) Проверяемость критериев»:
     долгоживущий критерий, тест которого обязан обходить `tests/`, вызывать
     чужой тест или запускать pytest либо загрузчик unittest по настоящему
     файлу набора, — отклонение: такой критерий разовый (ADR-0033 пп.11, 13).

## Критерии приёмки

Общее для всех критериев (из ТЗ): тесты — стиль pytest, малые, входы
фиксированы (поправка ADR-0033 02.12.2026, А1, А5); тесты обращаются только
к открытым именам. Признаки правила (AC-1–AC-3) и отбор по базе (AC-4,
первая часть) — на `orchestrator.test_lint.suite_subject_findings` от
строк-образцов без git и без БД пульта (в AC-1–AC-3 — без аргумента `base`),
в новом файле модуля `tests/test_test_lint.py`; место правила (AC-4, вторая
часть) и подключение (AC-5) — на
`orchestrator.advance_gates.test_form.form_findings` и `form_gate` с
подменой `gitcmd`, как в `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py`,
в новом файле модуля `tests/test_test_form.py`. Тест каждого критерия на
коде базы падает провалом проверки (`skills/test-authoring.md`, «Краснота —
провалом проверки»): в AC-1–AC-4 сначала
`assert hasattr(test_lint, "suite_subject_findings")`, затем вызов; во
второй части AC-4 первым утверждается находка нового правила в выводе
`form_findings` (на базе её нет); в AC-5 первым утверждается
`assert refusal is not None`, и только затем читаются поля отказа. Образцы
— строки исходника с путём `tests/test_probe.py`; тесты правила сами не
обходят `tests/`, не вызывают чужих тестов и не запускают pytest — новое
правило их не находит. Каждый тест — со строкой «Ловит мутацию: …».

AC-1. Обход каталога: находка с адресом функции, номером строки и признаком
у `for p in Path(__file__).parent.glob("test_*.py")`, у
`(ROOT / "tests").rglob("*.py")` при
`ROOT = Path(__file__).resolve().parent.parent` уровня модуля, у
`os.walk(os.path.dirname(__file__))`, у `(CODE_ROOT / rel).rglob("*")` в
цикле `for rel in ("orchestrator", "tests")` при
`CODE_ROOT = Path(__file__).resolve().parent.parent`, у
`for d in PULT_DIRS: (ROOT / d).rglob("*.py")` при
`PULT_DIRS = ("orchestrator", "tests")` уровня модуля и `ROOT` с двумя
шагами вверх, у `(Path(__file__).parent / "sub").glob("*")`, у
`(Path(__file__).parent / ".." / "tests").glob("*")`, у
`Path(__file__).parents[0].glob("test_*.py")`; нет находки у
`(ROOT / "orchestrator").rglob("*.py")`, `ROOT.glob("orchestrator/*.py")`,
`Path(__file__).resolve().parents[1].glob("orchestrator/*.py")`,
`for d in PULT_DIRS: (ROOT / d).rglob("*.py")` при
`PULT_DIRS = ("orchestrator", "scripts")` уровня модуля и `ROOT` с двумя
шагами вверх,
`tmp_path.rglob("*")`, `(config.ROOT / "tests").glob("*.py")`,
`Path(orchestrator.__file__).resolve().parent.rglob("*.py")`, у
`tree = ast.parse((ROOT / "orchestrator" / "x.py").read_text())` с
последующим `ast.walk(tree)` при `ROOT` с двумя шагами вверх. Ловит
мутацию: признак обхода снят либо не видит корня через имя модуля; литерал
каталога вне `tests/` не освобождает путь; литерал под корнем уровня
`tests/` или сегмент `..` освобождает путь; шаблон `glob` не учитывается;
`parents[1]` даёт ложную находку (`parents[k]` считается уровнем «не
определяется»); `parents[0]` принят за корень репозитория; цикл по перечню
каталогов вне `tests` даёт находку; перечень с `tests` освобождается;
`__file__` модуля вне `tests` принят за каталог `tests/`; `ast.walk` от
разобранного файла пульта даёт находку (`walk` судится по аргументу у
любого получателя).
Поверхность решения: orchestrator.test_lint.suite_subject_findings(source, rel) -> dict

AC-2. Вызов чужого теста: находка у `from tests.test_other import test_x` с
вызовом `test_x(...)`, у `import tests.test_other as old` с вызовом
`old.test_y(...)`, у `old.ProbeTest("test_z")`, у
`old.ProbeTest.test_x(self)`, у импорта
`from tests.test_other import test_x` внутри функции с вызовом `test_x()`;
нет находки у импорта фикстуры `from tests.test_other import gh_spy` без
вызова её как теста, у `import tests.test_other` с вызовом
`tests.test_other.gh_spy()`, у `RealPultGitTest.setUp(self)` при
`from tests.test_git_fixation import RealPultGitTest`, у вызова
`wait_processes_gone` из модуля песочниц `tests/sandbox.py`, у
`from tests.sandbox import TmpRootTest` с вызовом `TmpRootTest()` и с
вызовом `TmpRootTest.setUp(self)` в файле `tests/test_probe.py` (модуль
песочниц; тестовое имя `TmpRootTest` проверяет исключение именно вызов
`TmpRootTest()`), у `from tests.test_probe import test_x` с вызовом
`test_x()` в самом файле `tests/test_probe.py` (`rel`, свой файл). Ловит
мутацию: признак смотрит только `from … import` или только атрибут модуля;
импорт внутри функции не виден; сегменты пути модуля считаются тестовым
именем; тестовое имя судится по первому сегменту после модуля (ложная
находка у `setUp` базового класса); вызов тестового метода импортированного
класса не виден; модуль песочницы даёт находку; вызов тестовой функции
своего файла через импорт даёт находку.
Поверхность решения: orchestrator.test_lint.suite_subject_findings(source, rel) -> dict

AC-3. Запуск pytest и загрузчика: находка у
`subprocess.run([sys.executable, "-m", "pytest", "tests/test_other.py"])`,
у вызова с `head = [sys.executable, "-m", "pytest"]` и
`files = [f"{Path(__file__).resolve().parent.name}/test_other.py"]` в
`[*head, *files]`, у `pytest.main([str(Path(__file__).parent / "test_other.py")])`,
у `unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(MODULE))`
при `MODULE = "tests.test_other"` уровня модуля, у
`unittest.TestLoader().loadTestsFromTestCase(ProbeTest)` при
`from tests.test_other import ProbeTest`, у
`subprocess.run([sys.executable, "-m", "pytest", "tests/test_probe.py"], cwd=str(Path(__file__).parent))`,
у `run_tool([sys.executable, "-m", "pytest", "tests/test_other.py"])`
(своя функция, `"pytest"` сразу после `"-m"`);
нет находки у
`subprocess.run([sys.executable, "-m", "pytest", str(tmp_path / "test_probe.py")])`,
у того же вызова с `cwd=str(Path(__file__).parent)`, у
`subprocess.run([sys.executable, "-m", "pytest", "tests/test_probe.py"], cwd=tmp_path)`,
у `with tempfile.TemporaryDirectory() as raw:`, затем
`holder = str(Path(raw).resolve())` и
`subprocess.run([sys.executable, "-m", "pytest", "tests"], cwd=holder)`,
у `rng.choice(("full-suite", "pytest", "tests"))`,
у загрузчика по модулю из `spec_from_file_location` во временном каталоге, у
`form_findings([("tests/test_probe.py", None, SOURCE)])`. Каждая находка
AC-1–AC-3 оканчивается текстом «разовая проверка — в документы задачи
(ADR-0033 п.11)». Ловит мутацию: признак требует литерал `"pytest"` прямо в
вызове (имя-список или `*head` не видно); вызов `import_module` в аргументе
загрузчика не виден; `loadTestsFromTestCase` с классом чужого файла не даёт
находки; именованный `cwd=` с путём от `__file__` при списке без пути набора
даёт находку; `cwd=` от временного каталога не снимает признак
относительного литерала (ложная находка у образца во временной песочнице);
признак снимает любой `cwd=`; цель `with … as` от `tempfile` и имя от неё
не снимают признак; перечень значений со словом `pytest` даёт находку;
обёртка с `-m pytest` не видна; метка-строка `tests/…` вне аргументов pytest
даёт находку; подсказка о п.11 потеряна.
Поверхность решения: orchestrator.test_lint.suite_subject_findings(source, rel) -> dict

AC-4. Отбор по функциям и место правила. Первая часть
(`tests/test_test_lint.py`): `test_lint.suite_subject_findings(head,
"tests/test_probe.py", base)`, где база уже содержит функцию с обходом
`tests/` от `__file__`, а голова добавляет функцию с вызовом чужого теста,
— ровно одна находка, у добавленной функции; функция, в которую добавлен
обход, — находка; функция, только сдвинутая вниз, — нет; та же голова с
базой, которая не разбирается, — находки у всех функций с признаком. Вторая
часть (`tests/test_test_form.py`): те же тройки в `form_findings` — среди
находок ровно одна находка нового правила, у добавленной функции; та же
тройка с путём `tests/sandbox.py` — находка; `guard.lint_errors_from_files`
на тех же тройках находок нового правила не содержит. Ловит мутацию:
правило проверяет неизменённые функции (существующие файлы получили бы
отказ); `form_findings` не передаёт правилу базу файла; неразбираемая база
снимает все находки; правило добавлено в `test_lint.findings` или
`lint_errors_from_files` (сломалась бы проверка защищённых файлов и
планки); `tests/sandbox.py` освобождён. Вынос общего помощника отбора,
меняющий поведение `random_input_findings`, ловят тесты
`tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py` (в том числе
`test_ac4_base_spares_unchanged_functions`, `:491`) — они остаются зелёными
без правок.
Поверхность решения: orchestrator.test_lint.suite_subject_findings(source, rel, base) -> dict
Поверхность решения: orchestrator.advance_gates.test_form.form_findings(triples) -> list

AC-5. Подключение (один сценарий): ветка задачи артели добавила в
существующий файл `tests/` функцию с вызовом `old.test_y(...)` — `form_gate`
отказывает (`assert refusal is not None` первым) действием «переход
отклонён: форма тестов»; деталь отказа равна тексту «нарушения формы tests/
(N): » с находками `form_findings` на тех же тройках через «; », и среди
этих находок есть находка нового правила у добавленной функции; подсказка
содержит «разовая проверка — в документы задачи (ADR-0033 п.11)». Ловит
мутацию: `form_findings` не зовёт новое правило; гейт строит деталь мимо
`form_findings`; подсказка не дополнена. Критерий подключения гейта к
функции решения `form_findings` (ADR-0032): ТЗ задаёт ровно один сценарий
отказа через `form_gate` с подменой `gitcmd`; связка с четырьмя
вызывающими местами (требование 5) не меняется задачей и держится их
прежними тестами.

## Решения Оператора на гейте SPEC (возврат 1)

Утверждения решений сверены с кодом ветки: `cwd=tmp_path` —
`tests/test_fixtures_plugin_conditional.py:64-68`;
`RealPultGitTest.setUp(self)` — `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:53`, `:185`;
`TmpRootTest` — `tests/sandbox.py:1881`; `parents[1]` —
`tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:79`;
`loadTestsFromTestCase` — `tests/test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py:189`.
Все проверки — на строках-образцах (временный дублёр), не на настоящих
файлах `tests/`.

- Решение 1 (`cwd=` от временного каталога) — требования 2в(1), 3; AC-3.
- Решение 2 (тестовое имя по последнему сегменту) — требование 2б; AC-2.
- Решение 3 (исключения модуля песочниц и своего файла) — требование 2б;
  AC-2.
- Решение 4 (`parents[k]`) — требование 2а; AC-1.
- Решение 5 (`loadTestsFromTestCase`) — требование 2в(2); AC-3.

## Решения Оператора на гейте SPEC (возврат 2)

Утверждения решений сверены с кодом ветки:
`tests/test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py:670`
(`with tempfile.TemporaryDirectory() as raw:`, следом `holder = str(Path(raw).resolve())`, далее запуск pytest
по `"tests"`);
`tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py:168`
(`s.rng.choice(('full-suite', 'pytest', 'tests'))` — перечень значений без
запуска); `tests/test_01m4jmmh70nwjg72g422bfy1kc_bare_python3_guard.py:94-95`
(`for directory in PULT_DIRS for path in (ROOT / directory).rglob("*.py")` —
цикл генератора, поэтому исключение требования 2а покрывает и `for`
генератора и включения). Все проверки — на строках-образцах (временный
дублёр), не на настоящих файлах `tests/`. Противоречий с решениями
возврата 1 нет; решение 1 уточняет решение 1 возврата 1.

- Решение 1 (цель `with … as` от `tempfile` и имя от неё) — требование
  2в(1); AC-3.
- Решение 2 (сужение «списка с `pytest`») — требование 2в(1); AC-3.
- Решение 3 (переменная цикла по перечню каталогов вне `tests`) —
  требование 2а; AC-1.

## Решения Оператора на гейте SPEC (возврат 3)

Утверждения решений сверены с кодом ветки:
`tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py:284`
(`package = Path(orchestrator.__file__).resolve().parent`, обход
`package.rglob("*.py")` на `:287`); `orchestrator/test_lint.py:148`
(`_mentions_file` видит атрибут `__file__` любого модуля — поэтому
сужение «пути от `__file__`» задаёт требование 2а, а не помощник как есть).
Все проверки — на строках-образцах (временный дублёр), не на настоящих
файлах `tests/`. Противоречий с решениями возвратов 1 и 2 нет; решение 1
уточняет решение 1.4 (корень от `__file__` через имя модуля).

- Решение 1 (`<модуль>.__file__` только у `tests` и `tests.<имя>`) —
  требование 2а (определение действует и для 2в(1)); AC-1, образец
  `Path(orchestrator.__file__).resolve().parent.rglob("*.py")`.
- Решение 2 (`walk` — только os.walk и метод пути) — требование 2а; AC-1,
  образец `ast.walk(tree)` от `ast.parse((ROOT / "orchestrator" /
  "x.py").read_text())`.
- Решение 3 (справочные адреса) — раздел «возврат 2» выше; файлов кода не
  меняет.

## Оценка объёма и деление

Сработавший сигнал: `budget_usd` ≥ $30 ($50 — рамка Оператора из ТЗ:
«Рамка: $50 — три признака со многими формами записи, общий с
`random_input_findings` помощник отбора по базе в `test_lint`, общий с
`_medium_findings` разбор списка pytest и разовый замер по всем `tests/` с
исправлением ложных находок»; калибровка по таблице для 5 критериев и 4
файлов зоны дала бы $40). Иные сигналы не срабатывают: 4 файла зоны, 5
критериев, прогноз диффа мал.

**Обоснование монолита** (материал для решения Оператора): правило
(`orchestrator/test_lint.py` + `tests/test_test_lint.py`) и его подключение
(`orchestrator/advance_gates/test_form.py` + `tests/test_test_form.py`) —
одна смена механики гейта формы. Нарезка на две части технически возможна
(первая — правило и его тесты, вторая — подключение и подсказка), обе
мержимы с зелёной планкой, но первая часть оставляет в main мёртвое правило,
которое ничем не исполняется — ровно то состояние п.13, которое задача
устраняет, — а вторая часть сводится к трём строкам `form_findings` и фразе
подсказки при цене не ниже планки $25. Две задачи стоили бы больше одной
($25 + $25 против $50) без выигрыша в обозримости.

## Не входит

- Правка и снятие существующих тестов о тестах, в том числе четырёх файлов
  требования 7 (решение Оператора 01.12.2026).
- Чтение текста настоящего файла `tests/` без обхода каталога
  (`Path(__file__).read_text()`, inspect.getsource чужого теста) — кандидат
  в бэклог по итогам замера требования 8.
- Пути от config.ROOT и иных корней, не идущих от `__file__` (тот же предел,
  что у правила живых файлов).
- Код уровня модуля вне функций: обход вида
  `FILES = sorted(ROOT.rglob("*.py"))` с последующим `parametrize` правило не
  видит (пример — `tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py:117`);
  кандидат в бэклог по итогам замера требования 8.
- Дочерние `artel.py suite-run`, `mutation-run` и прочие команды пульта.
- Смена поведения правила случайного входа
  (`test_lint.random_input_findings`) — задача лишь выносит его отбор по
  базе в общий помощник (требование 4).
- Перевод `guard.lint_errors_from_files` и `_method_dumps`
  (`scripts/guard.py:4552-4560`) на общий помощник отбора `test_lint` —
  `scripts/guard.py` только для чтения.
- Файлы планки и `amend-tests` (разовые тесты в документах задачи п.11
  разрешает), задачи внешних проектов и канарейка.
- Только чтение: `orchestrator/` вне зон, `scripts/guard.py`,
  `docs/backlog.md`, `docs/adr/0033-test-suite-rules.md`,
  `tests/test_invariants.py`, `tests/sandbox.py` и все существующие файлы
  `tests/`, названные в ТЗ.
- Зелёность существующих тестов (в том числе `DeterministicTestsLintTest` и
  `ProtectedTestFilesFormTest` в `tests/test_invariants.py`,
  `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py`,
  `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py`,
  `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py`,
  `tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py`,
  `tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py`,
  `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py`) — полный зелёный
  набор `tests/` её держит пульт, отдельного критерия нет.

## Материалы

- ТЗ: `tasks/01M8XRC92XWVHVVWW1T4Q6B2R8/TZ.md` (факты 1–11 с адресами по
  `origin/main` c556311b).
- `docs/adr/0033-test-suite-rules.md` — пп.11, 13 и поправка 02.12.2026
  (А1–А7в, А5 — `:72-78`).
- Образец правила и отбора по базе — `orchestrator/test_lint.py:355-393`
  (`random_input_findings`); подключение — `orchestrator/advance_gates/test_form.py:53-56`.
- Образец теста гейта с подменой `gitcmd` —
  `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py`.
- Приложением PLAN (защищённые пути, требование 9; в ветку не коммитятся,
  накладывает Оператор): `skills/test-authoring.md`,
  `skills/spec-authoring.md`, `skills/spec-audit.md`.
- Документы задачи `tasks/` — разовые проверки по ADR-0033 п.11 и сам
  замер требования 8 (PLAN), не зона кода.
