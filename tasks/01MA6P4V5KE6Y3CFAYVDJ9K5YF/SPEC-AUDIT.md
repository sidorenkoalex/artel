---
task: 01MA6P4V5KE6Y3CFAYVDJ9K5YF
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "в) пути-признаки (тесты): tests/sandbox.py, tests/test_notes_priority.py"
spec_sha: 5e3e36d37136eca1d515b507361d52d3f0974c48
schema_version: 5
---

# SPEC-AUDIT: Повторная установка уже действующего приоритета

## ТЗ и SPEC

Проверена версия SPEC с указанным blob SHA; SHA256 файла — 090705dfda7f27b6fada8676807ec93c00dfed0558238e0181c24bcd9e628eeb. Рабочая база — `aa49c1e570a11adcab12362858629849fd84f008`, исходное дерево чистое. Команда `artel.py show` подтвердила задачу, ветку и состояние `spec_audit`. ANSWER-файлов нет; в брифе есть решение Оператора №1 `[spec:counterexample]`, его содержание и утверждения о коде проверены ниже. Для вынесения этого вердикта дополнительное решение Оператора не требуется.

| Требование ТЗ | Отражение в SPEC | Вывод |
|---|---|---|
| `TZ.md:13`: повтор, допустимые формы, сохранность текста | `SPEC.md:24`, `:25`, AC-1, AC-3 | Сохранено; новые публичные поверхности задают проверяемое правило, не новую продуктовую возможность |
| `TZ.md:15`: три пути, отсутствие пустых отправок, адресное снятие и собственный журнал | `SPEC.md:25`, `:26`, `:27`, AC-2–AC-5 | Сохранено; очередь действительно требует отдельной правки от `_run` |
| `TZ.md:15`: предохранители и запрет превращать иной отказ в успех | `SPEC.md:26`, `:28`, AC-5 | Требование сохранено; AC-5:81 теперь различает отказ checkout после успешного fetch в обоих путях, прежнее R1 закрыто |
| `TZ.md:17`: предварительный опыт, пин и размещение | `SPEC.md:20`, `:95`, `:105` | Совпадение путей с пином подтверждено; основные исходы опыта независимо воспроизведены ниже |
| `TZ.md:23`: колонка по шапке, две записи одного значения, неоднозначность, сообщения и чужие данные | AC-1, AC-3, AC-4 | Фиксированные примеры и наблюдения соответствуют ТЗ |
| `TZ.md:25`: порядок, зависимый повтор, перестроение после fetch, соседние записи и один push | AC-2, AC-4, таблица AC-5 | Есть явные отрицательные случаи и контроль конкурента с иной целью |
| `TZ.md:18`, `:20`, `:27`: зоны, $25, test_author, два сценария, остальные опыты разовые | Frontmatter, `SPEC.md:84`, `:88`, `:95`, `:126` | Зоны и владелец сохранены; вынесение дополнительных опытов в разовое свидетельство разрешено самим ТЗ |

Решение Оператора №1 отражено в `SPEC.md:78` (сохранён прямой порядок 2→3→2), `SPEC.md:79` (отдельное исчезновение уже наблюдавшегося равенства) и `SPEC.md:86` (две различные модели ошибки: кэш совпадения и исключение записи из entries). Граничный случай задан: перед первым push конкурент меняет только AKEY с 2 на 3, BKEY остаётся 2; после fetch обе записи должны стать реальными сменами. `SPEC.md:84` оставляет разовую проверку developer и передачу через PLAN. Решение не расширяет зоны, число постоянных сценариев или право менять старые тесты. Предыдущих противоречащих решений нет.

Новых требований к другим командам, схеме очереди, гейтам или правам ролей SPEC не вводит. Свойства новых постоянных проверок принадлежат одному автору — test_author; AC-5 назначает developer исполнение разового свидетельства, а не второй постоянный тест того же свойства.

## Факты против кода

- `git diff c37b4afaa HEAD -- orchestrator/notes.py tests/test_notes_priority.py` пуст. Ссылка SPEC на проверенную базу и отсутствие нового файла верны. Карта адресно сверена с исходниками: `docs/codebase-map.md:2000` (notes), `:3209` (guard), `:3446` (fixtures), `:3534` (sandbox), `:7180` (пакетный сброс), `:16514` (модуль notes).
- Нормализация убирает внутренние пробелы (`orchestrator/notes.py:504`); текущая смена всегда пересобирает строку, даже при равенстве (`:921`, особенно `:935`). Колонка действительно определяется шапкой найденного раздела, а не фиксированным индексом.
- Обычный вызов: `cmd_note` → `_run` (`orchestrator/notes.py:2044`, `:1882`). Fetch и checkout проверяются отдельно (`:1474`, `:1480`), затем строится текст; окно проверяется до commit/push (`:1916`). Обнаружение повтора не должно оказаться перед этим порядком.
- Сброс: `_flush_pending` отделяет конфигурационные записи от пакета (`orchestrator/notes.py:1840`); заметки идут в `_flush_batch`, конфигурация — через `_attempt`. Пакет строится по текущей голове (`:1738`), коммит каждой записи пока обязателен (`:1743`), пустой коммит исключает запись из текущего сброса (`:1762`), но оставляет её файл. Журнал и снятие успешных записей выполняются после push (`:1781`).
- `sent_line` действительно различает виды отправки (`orchestrator/notes.py:1671`); `_journal_commit` пишет только собственный успешный результат (`:1544`). Наивное присвоение `HEAD` повтору нарушит эти свойства.
- `conftest.py:43` подключает `tests.fixtures`; её сценарные фикстуры не autouse (`tests/fixtures.py:65`, `:79`). `RealGitSandbox` создаёт отдельные пути и БД (`tests/sandbox.py:2198`); `clone_artel_from_origin` создаёт отдельный клон (`:1838`). Публичной подмены транспорта `gitcmd.in_repo` достаточно для регистрации команд и управляемых отказов; менять закрытые функции notes не требуется. Это проверено исполнимым опытом ниже.

Независимый опыт аудитора повторён в текущем шаге на неизменённой базе; дополнительно наблюдались текст и HEAD рабочей копии: `python3 /private/tmp/priority_audit_probe.py`; полный текст сохранён в конце этого артефакта. Каждый случай создавал собственные временные репозитории и БД. Общий предел — 60 с, каждый subprocess — не более 10 с. Git команды notes ограничены корнем песочницы; origin — локальный bare. Окно закрыто пустой БД, журнал настоящий изолированный, в него заранее добавлена запись `sentinel`. Код notes не менялся; подмена транспорта сохраняла настоящий git, кроме явно заданного отказа checkout. Конкурент публиковал отдельный настоящий коммит перед первым push notes. Это проверка базы, не зелёная проверка будущей реализации.

| Опыт | Fetch / commit / push команды notes | Наблюдение на базе |
|---|---|---|
| Прямой повтор канонического 2 | 3 / 3 / 0 | Отказ отправки, одна новая удержанная запись, текст и история прежние |
| Прямой повтор ` П 2  ` запросом `П2` | 1 / 1 / 1 | Лишний коммит, оформление изменено, сообщение об отправке и собственная запись журнала |
| Прямой вызов 1→2, конкурент публикует 2 | 3 / 3 / 1 | Ложный отказ и удержание; в origin только новый коммит автора `Competitor`, собственного журнала нет |
| Удержанный повтор 2 через `--flush` | 1 / 1 / 0 | «коммит записи 001 не создан», удержанная запись остаётся |
| Та же гонка через `--flush` | 2 / 2 / 1 | После fetch повтор остался; в origin только коммит `Competitor` |
| Прямой повтор: fetch успешен, checkout отказал | 1 / 0 / 0 | Отказ приведения дерева и штатный отказ/удержание; нет успеха повтора |
| Удержанный повтор: fetch успешен, checkout отказал | 1 / 0 / 0 | Команда возвратилась без SystemExit, но запись осталась и успех не объявлен |

Во всех случаях `sentinel` сохранён. В обоих случаях отказа checkout `local_text_same=True`, `local_head_same=True`, origin без изменения текста/истории, журнал содержит только `sentinel`. Счётчики не включают подготовку стенда и публикацию конкурента. Сценарий использует явный `--author` конкурента; история вновь подтвердила `Competitor`.

Дополнительно исполнен `python3 /private/tmp/priority_audit_rebuild.py` на том же SHA, с пределами 60 с на сценарий и 10 с на процесс. Исходные файлы, очередь и журнал находятся только в песочницах. Код обоих дополнительных случаев сохранён в конце артефакта.

| Дополнительный опыт | Fetch / commit / push notes | Фактический результат базы |
|---|---|---|
| Решение Оператора: AKEY=2, BKEY=2; очередь AKEY→2, BKEY→3; конкурент меняет AKEY на 3 | 2 / 3 / 2 | Origin и рабочий текст AKEY=3, BKEY=3; остался запрос AKEY→2. История: чужой коммит, затем собственный BKEY; журнал sentinel и только BKEY. Перед вторым fetch оба запроса ещё удержаны, успех повтора не объявлен |
| Дополнительная проверка на границе: AKEY=4, BKEY=1; очередь AKEY→4, BKEY→3; конкурент меняет AKEY на 1 | 2 / 3 / 2 | Origin и рабочий текст AKEY=1, BKEY=3; остался запрос AKEY→4. История и журнал учитывают только собственную смену BKEY поверх конкурента |

Это независимо подтверждает утверждение Оператора о базе: `orchestrator/notes.py:1772–1775` строит entries до результата push, а запись AKEY без коммита не входит ни в survivors, ни в mismatched. Новый AC-5 требует противоположного результата — заново исполнить AKEY на второй попытке, доставить две собственные смены одним успешным push и не печатать успех повтора. Достижимость опыта и различие наблюдений подтверждены; исправленный код этим опытом не имитировался.

Таблица предварительного опыта в SPEC согласуется с независимо полученными исходами. Чужая записка аналитика не читалась: запрет независимости из миссии соблюдён. Утверждения о выполнении остальных случаев аналитиком не выдаются за собственные результаты аудитора.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация и красная фаза |
|---|---|---|
| AC-1 | Да, малые проверки публичной функции | Сырое сравнение вместо нормализации; пересборка равной строки; первый приоритет вместо выбранного ключа; первая колонка вместо шапки; успех до проверки единственности/диапазона/колонки. До кода — провал `assert hasattr` по правилу `skills/test-authoring.md:339`, без окружения и процессов |
| AC-2 | Да, все 8 сочетаний двух входов | Раннее снятие зависимого повтора, отсутствие завершения после sent, принятие неподтверждённого empty, успех после failed. До кода — тот же явный провал наличия функции; процессов нет |
| AC-3 | Да, одна функция, два варианта | Правило верно, но обычный вызов продолжает делать пустой commit либо нормализует оформление; ловятся попытки команд, история, очередь, вывод и журнал. До кода — штатный отказ/удержание для канонического входа либо лишняя отправка для неканонического; опыт подтвердил оба исхода |
| AC-4 | Да, одна функция, один вариант | Исправлен только `_run`; очищена вся очередь; одинаковый приоритет ошибочно объединяет разные записи; чужой SHA приписан повтору; пакет разбит на несколько push. До кода — равные записи остаются, соседняя правка отправляется; цикл ограничен `MAX_PUSH_ATTEMPTS` |
| AC-5 | Да, разовое свидетельство реализации | Конкурент с иной целью выявляет ложный повтор; отказ push держит зависимую запись; восстановление проверяет доставку; последовательность смен выявляет предварительную фильтрацию; fetch-отказ выявляет успех по старому тексту. Строка :79 отличает кэш совпадения и преждевременное исключение entries от повторной сверки; строка :81 проверяет успешный fetch и отказ checkout отдельно для обычного вызова и flush. Это разовое свидетельство developer, ему не назначается вымышленная красная фаза теста |

Проверка условий требований выполнена по группам отрицаний, частичного исполнения и перестановки:

| Условие | Отрицание или ослабление | Различающий элемент критериев |
|---|---|---|
| Равенство после нормализации | Сравнить исходные строки или переписать оформление | AC-1: `П 2`/`2`, полный исходный документ; AC-3: два варианта оформления |
| Выбранный ключ и его колонка | Взять первого соседа, первый столбец, принять неоднозначность | AC-1: AKEY=1/BKEY=2, перенос колонки, AKEY/BKEY с одинаковым значением и общий KEY |
| Валидность запроса | Принять недопустимое значение, отсутствующий ключ или колонку | Отрицательные входы AC-1; командный контроль AC-5 |
| Подтверждённая свежесть | Принять старое локальное совпадение после отказа получения версии | AC-5:80 — отказ fetch; AC-5:81 — успешный fetch с отказом checkout, оба пути |
| Порядок очереди | Отфильтровать все повторы по начальному origin, переставить записи | AC-5: возврат к исходному приоритету после предыдущей смены; собственный дополнительный пример ниже |
| Достоверное завершение | Снять запись до push; потерять зависимый повтор при восстановлении | AC-2: pending/failed/sent; AC-5: отказ и последующая доставка пакета |
| Адресность снятия | Снять только первый повтор или всю очередь вместе с отказавшей записью | AC-4: два разных ключа и отдельный неоднозначный запрос |
| Полнота непустого пакета | Потерять соседа, отправить частями | AC-4: CKEY, история и ровно один push; AC-5: сосед при перестроении |
| Пустой пакет | Отправить пустую голову либо оставить подтверждённые повторы | AC-2: confirmed+empty; AC-5: два повтора, нулевые commit/push |
| Конкурентная публикация | Не сделать новый fetch, присвоить чужой SHA или принять чужую иную цель | AC-5: конкурент достиг цели/изменил её иначе, файлы и история с авторством |
| Пересверка после конфликта | Сохранить already с первой попытки или убрать запись из entries до исхода push | AC-5:79: равенство исчезает; требуются две собственные смены, пустая очередь, отсутствие сообщения о повторе |
| Вывод и журнал | Подменить лишь текст успеха, очистить чужие данные | AC-3/4: история, попытки команд, сохранность прежних строк журнала; AC-4 отдельно наблюдает настоящую отправку |
| Предохранители и иные команды | Принять повтор при открытом окне; разрешить роль; распространить no-op на doc-commit/apply | AC-5 и существующие проверки матрицы; требования 2/5 сохраняют настоящую смену и другие команды |

Самостоятельный различающий пример текущего шага: origin содержит AKEY=4 и независимый BKEY=4; очередь AKEY→1, AKEY→4, AKEY→4. Последовательное применение текущего построителя даёт AKEY=4; ошибочная предварительная фильтрация запросов, совпадающих с начальным origin, оставляет только AKEY→1 и даёт AKEY=1. В сценарии оба вычисления исполнены, `distinguishes=true`, BKEY сохранён. Вход отличается от примера аналитика и включает дополнительный зависимый повтор. AC-5 уже ловит этот класс ошибки возвратом к исходному значению; дополнительного требования нет. Модель проверяет порядок преобразований, не завершение очереди и не журнал.

Дополнительная независимая модель для перестройки: на свежем документе AKEY=1/BKEY=1 последовательно применены запросы AKEY→4, BKEY→3; получены AKEY=4/BKEY=3. Модель кэшированного совпадения AKEY применяет только BKEY→3 и даёт AKEY=1/BKEY=3. Обе модели исполнены текущим чистым построителем, `distinguishes=true`. Вместе с первым самостоятельным примером это проверяет две разные ошибки — фильтрацию до обработки очереди и перенос равенства между попытками. Первая ловится AC-5:78, вторая теперь AC-5:79; до дополнения второй пример не был гарантирован прямым порядком 2→3→2. Проверка моделей не доказывает будущие сообщения или снятие файлов: их отдельно требует опыт реализации AC-5.

Случай прежнего R1 также исполнен заново: локальный AKEY=2, запрос П2, настоящий fetch успешен, публичный транспорт возвращает отказ только на checkout. Правильное наблюдение — запись удержана, нет commit/push, сообщения об исполненном повторе и изменений текста/HEAD рабочей копии. Ошибочная реализация, проверяющая свежесть только по fetch и читающая оставшееся дерево после неуспешного checkout, объявит совпадение. Теперь именно этот вход обязателен для обоих путей в `SPEC.md:81`, а наблюдения явно противоположны ошибочному успеху. Поэтому R1 закрыто проверяемым критерием, а не только декларацией сохранения защиты. Опыты на базе не заменяют будущего свидетельства реализации AC-5.

Декларация зелёных AC сверена независимо: AC-1/2 отсутствуют в коде; AC-3/4 содержат новое поведение; AC-5 — факт выполнения разового опыта. `spec_green_check.check` вернул `expected=set(), actual=set(), reason_code=None`. Отсутствие необязательного раздела «Зелёный с рождения» при явном «нет» корректно (`skills/spec-authoring.md:207`). У AC-1/2 есть поверхности решения, у AC-3/4 обоснован тип подключения, у AC-5 — отсутствие постоянного теста. Сопоставляется результат команды с выводом функции на том же входе, а не сам факт вызова.

Красная фаза выполнима безопасно: AC-1/2 не запускают процессов; AC-3/4 работают в общем изолированном стенде, без рекурсивных хуков и запуска чужого тестового набора. Проверка наличия новых функций должна следовать действующему скилу автора тестов. Самостоятельный опыт ограничил время и использовал публичный транспорт; такого опыта не требуется превращать в третий постоянный сценарий.

## Зоны

`SPEC.md:7` совпадает с `TZ.md:18`: `orchestrator/notes.py`, `tests/test_notes_priority.py`. Оба пути не защищены по `config.is_protected_path`; `PROTECTED_PATHS` сверены в `orchestrator/config.py:879`. Тестового файла в базе нет, `guard.module_test_files` вернул именно `tests/test_notes_priority.py` (`scripts/guard.py:4973`). Путь явно выбран Оператором, тематическое назначение и причина отдельного файла названы в `SPEC.md:95`; существующий подходящий модуль менять запрещает ТЗ.

Новый файл допускает pytest-функции, свои импорты и подготовку окружения; нет наследования или существующих классов, ограничивающих дописывание. Малые тесты не берут сценарных фикстур; AC-3/4 берут их явно. Объявлены ровно две функции-сценария (`SPEC.md:90`), с 2 и 1 вариантами; это соответствует `targets.yaml:48`. Сценариев, которые пришлось бы менять среди существующих тестов, не обнаружено. Поиск прямых вызовов изменяемых помощников и публичных команд выполнен по `tests/`; дополнительные потребители в проверках области проекта, окружения роли, окна по строкам мьютекса и связей бэклога используют вставку, doc-commit, apply или set-state, поэтому специальный исход set-priority не меняет их ожидаемый результат; одни лишь упоминания `_attempt` других модулей не приняты за зависимости notes.

Новый постоянный тест принадлежит test_author; разработчику не передано право дописывать залоченные проверки. Это первое написание новой планки до фиксации, запроса будущего лока не требуется. AC-5 сохраняется документами задачи и PLAN; защищённое приложение и расширение песочницы не нужны. Регенерация карты при будущей правке Python — штатная обязанность разработчика; аудитор Python-код проекта не менял.

## Матрица неослабления

Существующих тестов, которые должны сломаться именно от требуемого нового поведения, не найдено. Проверки настоящей смены получают отличное значение: `tests/test_notes_module.py:621`, `:1495`; генератор команд `tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py:187` явно исключает текущий приоритет. Подмена `_run` в `tests/test_notes_module.py:1596` проверяет алиас append и не зависит от результата повтора. Раздел «Меняемое поведение» отсутствует обоснованно: мандат на изменение существующих утверждений не нужен и не выдан.

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Сравнение приоритета | Диапазон и формы: `tests/test_notes_module.py:1487`, `:1503` | Да | Эти тесты неизменны; новые примеры AC-1 | Сохранить |
| Поиск колонки | Отказ без П: `tests/test_notes_module.py:1516`; поиск по шапке `orchestrator/notes.py:930` | Да | Прежний тест и AC-1 с перестановкой колонки | Сохранить |
| Выбор строки | Единственность `_find_unique_row`, вызов `orchestrator/notes.py:929` | Да | AC-1: отсутствующий/неоднозначный ключ и две независимые строки; AC-4 | Сохранить |
| Равный приоритет | Сейчас пересборка и попытка commit, `orchestrator/notes.py:935`, `:1923` | Ложный отказ заменяется исполненным повтором | Новые AC-1/3/4, разовые AC-5; прежний тест на ложный отказ не найден | Предмет задачи |
| Реальная смена | `tests/test_notes_module.py:615`, `:1487`; `tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py:195` | Да | Те же тесты; реальная смена в AC-5 | Сохранить |
| Окно тишины | `tests/test_notes_module.py:873`, `:921`, `:974`, `:1011` | Да | Прежние тесты; взаимодействие с повтором — AC-5 | Сохранить |
| Запрет роли | `orchestrator/notes.py:1989`; `tests/test_notes_module.py:764` | Да | Прежний тест и контроль AC-5 | Сохранить |
| Fetch-отказ | `orchestrator/notes.py:1476`, `:1619` | Да | Разовые случаи обоих путей AC-5:80 | Сохранить |
| Checkout-отказ после fetch | Отдельные проверки `orchestrator/notes.py:1480`, `:1623` | Да | Разовые случаи обоих путей AC-5:81; опыт аудитора подтверждает выполнимость. `tests/test_doc_commit_module.py:1439` остаётся отдельной проверкой успешного checkout | Сохранить; R1 закрыто без третьего постоянного сценария |
| Порядок и единый push | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:376` | Да | Прежний тест, AC-4; зависимый повтор и перестановка — AC-2/5 | Сохранить |
| Независимые и негодные записи | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:419` | Да | Прежний тест, AC-4 и AC-5 | Сохранить |
| Перестройка после конкурента | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:464` | Да | Прежний тест; новый повтор после конфликта — AC-5 | Сохранить |
| Предел попыток и удержание при отказе push | `orchestrator/notes.py:220`; `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:668` | Да | Прежний тест, AC-2 и зависимый повтор AC-5 | Сохранить |
| Собственные SHA и журнал | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:595` | Да | Прежний тест; отсутствие SHA у повтора и чужие данные — AC-3/4/5 | Сохранить |
| Поведение иных команд при равенстве и сверке базы | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:784`, `:812`, `:839`, `:861` | Да | Эти тесты неизменны; их отказы нельзя заменить общим успешным no-op | Сохранить |
| Снятие недописанного файла перед соседом | `tests/test_doc_commit_module.py:1606` | Да | Тот же тест; специальный исход set-priority не требует изменения ветки OSError | Сохранить |
| Отдельный гейт конфигурационных записей | `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py:508` | Да | Тот же тест; `_attempt` не заменяется пакетным no-op | Сохранить |
| Несовпадение ожидаемого состояния set-state | `tests/test_01m8pzxp66p23h805j15461kda_backlog_link_flow.py:746`, `:809`, `:835` | Да, это другая команда | Те же тесты: адресное снятие и журнал, удержание при отказе push, обычная замена состояния; новый already их не заменяет | Сохранить |
| Лок существующих тестов, зоны и предел сценариев | `targets.yaml:36`, `:48`; запрет ТЗ:17 | Да | Новый точный путь, два объявленных сценария, существующие тесты не меняются | Сохранить |

Выборочная проверка базы: 14 passed за 23.01 с в текущем шаге, без пропусков. Исполнены три функции `test_row_set_priority_*` (7 параметризованных случаев), `test_ac2_each_note_kind_prints_one_sent_line[set-priority]`, весь `BatchHeadReferenceTest` (5 методов) и `test_half_written_record_does_not_become_batch_head_for_next`. Команда запуска сохранена ниже; предел процесса pytest — 60 с. Это подтверждает состояние выбранного покрытия базы, не будущей реализации. Полный набор не запускался.

## Пути обхода гейтов

Подмена только сообщения не проходит AC-3/4: они требуют наблюдать попытки команд, файлы, историю и очередь. Исправление только `_attempt` не проходит AC-4. Очистка всей очереди не проходит её неоднозначный ключ; досрочное снятие зависимого повтора не проходит AC-2/5. Использование исходного origin для предварительной фильтрации не проходит последовательность AC-5 и собственный пример аудитора. Подмена вызова функции вместо сравнения результатов противоречит виду подключения AC-3/4. Перенос дополнительных сценариев в tests нарушит явный предел и владельца.

Ранее незакрытый путь R1 — считать fetch достаточным подтверждением и игнорировать отказ checkout — теперь обнаруживается отдельными опытами AC-5:81. Распространение успешного повтора на иные команды запрещено требованием 5 и противоречит сохранённым тестам `--apply`/`doc-commit`. Перенос already с первой попытки и исключение равного запроса из entries теперь отдельно обнаруживаются AC-5:79. Подмена свидетельства сдаваемой реализации прежним опытом базы противоречит AC-5:70: нужны SHA реализации, воспроизводящий сценарий и наблюдения всех перечисленных случаев. Непроверяемого обхода среди разобранных условий не найдено.

## Вердикт

**pass — отклонений нет; status: ready.** Проверен SPEC `5e3e36d37136eca1d515b507361d52d3f0974c48` на коде `aa49c1e570a11adcab12362858629849fd84f008`.

Прежнее R1 закрыто: `SPEC.md:81` задаёт успешный fetch с отказом checkout и отдельные ожидаемые результаты обычного вызова и очереди; `SPEC.md:84` сохраняет владельца developer и канал PLAN. Адреса защит подтверждены: `orchestrator/notes.py:1480`, `:1623`. Оба опыта независимо повторены в этом шаге: 1 fetch, 0 commit/push, удержанный запрос, неизменные origin, текст/HEAD рабочей копии и журнал без ложного успеха.

Отклонение `[spec:counterexample]` снято: `SPEC.md:78–79`, `:86` различают прямую последовательность и исчезновение совпадения после конфликта. Независимый опыт воспроизвёл дефект базы из решения Оператора; критерий требует противоположных итоговых файлов, очереди, истории и сообщений. Два постоянных сценария и прежний владелец AC-5 сохранены. Новых отклонений нет.

Соответствие ТЗ, проверяемость всех AC, права записи, владельцы, два постоянных сценария и неослабление существующих проверок сверены. Дополнительный ANSWER для этого вердикта не требуется; решение Оператора №1 учтено и проверено. SPEC, ТЗ и код не менялись; будущая реализация и её свидетельство AC-5 этим аудитом не подтверждаются.

Проверка артефакта: `python3 scripts/guard.py <каталог документов задачи>/SPEC-AUDIT.md` — `GUARD: ок (1 файлов)`. Финальная сверка: `git status --short` пуст; blob SHA SPEC и SHA256 ТЗ совпали с брифом.

## Предложения системе

- Для независимого опыта note нет штатной команды локального стенда; использован временный сценарий. Предложение совпадает с наблюдением `SPEC.md:143`: команда стенда с запретом настоящих путей и сохраняемым свидетельством. Полный сценарий включён ниже, поэтому знание не остаётся только во временном файле.
- Сохранённое наблюдение предыдущего прохода: в PATH роли отсутствовал `cat`; чтение продолжено через sed/python3. Проверить достаточность объявленного набора утилит либо явно описать поддерживаемые команды чтения. В текущем шаге отказ не воспроизводился; на вердикт не влияет.

## Воспроизводимость

Рабочий каталог запуска — worktree этой задачи на указанном SHA. Сохранить следующий блок как `/private/tmp/priority_audit_probe.py` и выполнить `python3 /private/tmp/priority_audit_probe.py`. Это диагностический сценарий без тестовых функций, а не планка приёмки; код и данные настоящего проекта он не изменяет.

```python
import contextlib
import io
import json
from pathlib import Path
import signal
import subprocess
import sys
from unittest import mock

sys.path.insert(0, str(Path.cwd()))
signal.alarm(60)
original_run = subprocess.run
def bounded_run(*args, **kwargs):
    kwargs['timeout'] = min(kwargs.get('timeout') or 10, 10)
    return original_run(*args, **kwargs)
subprocess.run = bounded_run
from orchestrator import config, gitcmd, notes, store
from tests.sandbox import RealGitSandbox, clone_artel_from_origin

def document(value):
    return ('## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n'
            f'| AKEY | {value} | alpha |\n| BKEY | 4 | beta |\n')

def case(name, value, flush=False, conflict=False, checkout_fail=False):
    sb = RealGitSandbox()
    sb.setUp()
    try:
        backlog = sb.root / notes.BACKLOG_REL
        backlog.parent.mkdir(parents=True, exist_ok=True)
        before = document(value)
        backlog.write_text(before)
        sb.git('add', notes.BACKLOG_REL)
        sb.git('commit', '-qm', 'initial document')
        origin = sb.add_synced_origin()
        clone = clone_artel_from_origin(origin)
        base = sb.git('-C', str(origin), 'rev-parse', 'main').strip()
        local_before = (clone / notes.BACKLOG_REL).read_text()
        local_head_before = sb.git('-C', str(clone), 'rev-parse', 'HEAD').strip()
        pending = config.ROOT / '.artel/notes-pending'
        pending.mkdir(parents=True, exist_ok=True)
        if flush:
            (pending/'001.json').write_text(json.dumps(
                {'kind':'set-priority', 'key':'AKEY', 'text':'2'}))
        store.journal(store.db(), None, 'operator', 'sentinel')
        counts = dict(fetch=0, commit=0, push=0)
        real_in_repo = gitcmd.in_repo
        published = False
        def transport(repo, *args, **kwargs):
            nonlocal published
            assert Path(repo).resolve().is_relative_to(sb.root.resolve()), repo
            for kind in counts:
                if kind in args:
                    counts[kind] += 1
            if checkout_fail and 'checkout' in args:
                return subprocess.CompletedProcess(args, 1, '', 'audit checkout refused')
            if conflict and 'push' in args and not published:
                published = True
                backlog.write_text(document('2'))
                sb.git('add', notes.BACKLOG_REL)
                sb.git('-c','user.name=Competitor','-c','user.email=other@example.invalid',
                       'commit','--author=Competitor <other@example.invalid>',
                       '-qm','competitor target')
                sb.git('push','-q','origin','main')
            return real_in_repo(repo, *args, **kwargs)
        output = io.StringIO()
        error = None
        with mock.patch.object(gitcmd, 'in_repo', transport), contextlib.redirect_stdout(output):
            try:
                notes.cmd_note(['--flush'] if flush else
                               ['--set-priority','AKEY','--text','П2'])
            except SystemExit as exc:
                error = str(exc)
        after = sb.git('-C',str(origin),'show','main:'+notes.BACKLOG_REL)
        history = sb.git('-C',str(origin),'log','--format=%an:%s',base+'..main').splitlines()
        journal = [r[0] for r in store.db().execute('SELECT action FROM steps ORDER BY rowid')]
        print(json.dumps(dict(case=name,error=error,output=output.getvalue(),counts=counts,
                              same_text=after==before,history=history,
                              local_text_same=(clone / notes.BACKLOG_REL).read_text()==local_before,
                              local_head_same=sb.git('-C',str(clone),'rev-parse','HEAD').strip()==local_head_before,
                              pending=len(list(pending.glob('*.json'))),journal=journal),ensure_ascii=False))
    finally:
        if not sb.doCleanups():
            raise RuntimeError('sandbox cleanup failed')

case('direct canonical', '2')
case('direct noncanonical', ' П 2  ')
case('direct conflict', '1', conflict=True)
case('flush canonical', '2', flush=True)
case('flush conflict', '1', flush=True, conflict=True)
case('direct checkout refused after fetch', '2', checkout_fail=True)
case('flush checkout refused after fetch', '2', flush=True, checkout_fail=True)

# Independent order example: compare sequential transformation with a
# faulty preliminary filter against the original published document.
original = document('4')
ordered = original
filtered = original
for value in ['1','4','4']:
    ordered, _ = notes._apply_set_priority(ordered,'AKEY',value)
    if value != '4':
        filtered, _ = notes._apply_set_priority(filtered,'AKEY',value)
print(json.dumps({'independent_order': {'correct':ordered,'prefilter_mutation':filtered,
                                      'distinguishes':ordered!=filtered}},ensure_ascii=False))
```

Выборочный прогон сохранённого покрытия:

```sh
python3 - <<'PYTEST_RUN'
import subprocess, sys
subprocess.run([
    sys.executable, '-m', 'pytest', '-q',
    'tests/test_notes_module.py::test_row_set_priority_both_forms_write_the_digit',
    'tests/test_notes_module.py::test_row_set_priority_range_is_not_widened_by_the_letter_form',
    'tests/test_notes_module.py::test_row_set_priority_section_without_priority_column_refuses_instead_of_cell_zero',
    'tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py::test_ac2_each_note_kind_prints_one_sent_line[set-priority]',
    'tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py::BatchHeadReferenceTest',
    'tests/test_doc_commit_module.py::test_half_written_record_does_not_become_batch_head_for_next',
], timeout=60, check=True)
PYTEST_RUN
```

Дополнительный сценарий текущего прохода: сохранить как `/private/tmp/priority_audit_rebuild.py`, выполнить из worktree `python3 /private/tmp/priority_audit_rebuild.py`. Печатает наблюдения базы и сравнение двух моделей; новых постоянных тестов не создаёт.

```python
import contextlib
import io
import json
from pathlib import Path
import signal
import subprocess
import sys
from unittest import mock

sys.path.insert(0, str(Path.cwd()))
signal.alarm(60)
real_run = subprocess.run
def bounded_run(*args, **kwargs):
    kwargs['timeout'] = min(kwargs.get('timeout') or 10, 10)
    return real_run(*args, **kwargs)
subprocess.run = bounded_run
from orchestrator import config, gitcmd, notes, store
from tests.sandbox import RealGitSandbox, clone_artel_from_origin

def document(a, b):
    return ('## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n'
            f'| AKEY | {a} | alpha |\n| BKEY | {b} | beta |\n')

def probe(name, initial_a, initial_b, foreign_a, target_b):
    sb = RealGitSandbox()
    sb.setUp()
    try:
        backlog = sb.root / notes.BACKLOG_REL
        backlog.parent.mkdir(parents=True, exist_ok=True)
        before = document(initial_a, initial_b)
        backlog.write_text(before)
        sb.git('add', notes.BACKLOG_REL)
        sb.git('commit', '-qm', 'initial document')
        origin = sb.add_synced_origin()
        clone = clone_artel_from_origin(origin)
        base = sb.git('-C', str(origin), 'rev-parse', 'main').strip()
        pending = config.ROOT / '.artel/notes-pending'
        pending.mkdir(parents=True, exist_ok=True)
        requests = [('AKEY', initial_a), ('BKEY', target_b)]
        for i, (key, value) in enumerate(requests):
            (pending / f'{i:03}.json').write_text(json.dumps(
                {'kind':'set-priority', 'key':key, 'text':value}))
        store.journal(store.db(), None, 'operator', 'sentinel')
        counts = dict(fetch=0, commit=0, push=0)
        real_transport = gitcmd.in_repo
        snapshots = []
        out = io.StringIO()
        def transport(repo, *args, **kwargs):
            assert Path(repo).resolve().is_relative_to(sb.root.resolve()), repo
            for kind in counts:
                if kind in args:
                    counts[kind] += 1
            if 'fetch' in args and counts['fetch'] == 2:
                snapshots.append({'pending':sorted(p.name for p in pending.glob('*.json')),
                                  'output':out.getvalue()})
            if 'push' in args and counts['push'] == 1:
                backlog.write_text(document(foreign_a, initial_b))
                sb.git('add', notes.BACKLOG_REL)
                sb.git('-c','user.name=Competitor','-c','user.email=other@example.invalid',
                       'commit','--author=Competitor <other@example.invalid>',
                       '-qm','competitor changes A')
                sb.git('push','-q','origin','main')
            return real_transport(repo, *args, **kwargs)
        with mock.patch.object(gitcmd, 'in_repo', transport), contextlib.redirect_stdout(out):
            notes.cmd_note(['--flush'])
        after = sb.git('-C',str(origin),'show','main:'+notes.BACKLOG_REL)
        history = sb.git('-C',str(origin),'log','--reverse','--format=%an:%s',base+'..main').splitlines()
        journal = [r[0] for r in store.db().execute('SELECT action FROM steps ORDER BY rowid')]
        # Compare revalidation with a cached equality model using the same
        # existing text transformation. No production implementation is patched.
        correct = document(foreign_a, initial_b)
        for key, value in requests:
            correct, _ = notes._apply_set_priority(correct, key, value)
        cached, _ = notes._apply_set_priority(document(foreign_a, initial_b), 'BKEY', target_b)
        print(json.dumps(dict(case=name,counts=counts,before=before,after=after,
                              local=(clone/notes.BACKLOG_REL).read_text(),history=history,
                              pending=[json.loads(p.read_text()) for p in sorted(pending.glob('*.json'))],
                              output=out.getvalue(),journal=journal,snapshots=snapshots,
                              correct_model=correct,cached_model=cached,
                              distinguishes=correct!=cached),ensure_ascii=False))
    finally:
        if not sb.doCleanups():
            raise RuntimeError('sandbox cleanup failed')

probe('operator disappearance', '2', '2', '3', '3')
probe('independent disappearance at boundary', '4', '1', '1', '3')
```
