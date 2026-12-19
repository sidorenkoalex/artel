---
task: 01MA6YHDVED2GVQY3H08E8H38Z
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Подготовка П1 — подтверждённая безопасность уборки канарейки

## Подход

Причина возврата закрыта ANSWER-11: актуальный опыт С2.1 и уборка подтверждены на итоговом комплекте после разрешённой правки setUp profile. В этом шаге сверены HEAD, дерево и все 34 суммы manifest: совпадение полное, рабочая копия чистая. Код, тесты, планка и карта не менялись. Выполненная реализация и исправление формы сохраняются; обновляются PLAN и записка developer.

ANSWER-11 подтверждает 96 passed и 11 subtests passed на четырёх затронутых файлах, все четыре прогона планки и отсутствие оставшихся участников групп через настоящий ps. Его версия совпадает с текущей; прежняя эскалация снята. Подробная сверка и границы применимости — в разделе «Завершение по ANSWER-11». Отказы среды предыдущих шагов ниже оставлены как история, а не как незакрытый блокер.

Исправление формы по ANSWER-10 уже находится в коде: `CanaryProfileTest.setUp` использует литерал 51746253 в обоих местах зерна и создаёт три непустых файла изолированного референса. `config.toml` содержит `forced_login_method = "chatgpt"` и `cli_auth_credentials_store = "keyring"`; AGENTS.md непуст, .zshenv содержит `unsetopt GLOBAL_RCS`. Копирование в self.pult_codex, снимки байтов, Git-ревизии, fake_step, launch и все девять тестовых методов сохранены.

`orchestrator/canary.py:1110` реализует чистое `cleanup_decision`: валидная идентичность и достоверное `not_started` разрешают удаление с причиной `not_started`; после возможного старта требуются оба ID, оба канонических абсолютных пути, `final is True`, состояние `never_started` либо `stopped`. Во всех остальных случаях `unconfirmed`. Успешный старый результат принимается независимо от разрешения удаления.

`_CleanupRun` (`canary.py:1145`) создаёт свежий ID и выделенный pipe. Пишущий fd выше 2 передаётся только ведущему через `pass_fds`; env содержит заново назначенные `ARTEL_CANARY_CLEANUP_FD`, `ARTEL_CANARY_RUN_ID`, `ARTEL_CANARY_CLONE`, `ARTEL_CANARY_ORIGIN`. argv и JSON результата не меняются. Приёмник неблокирующий, читает не более 4097 байтов для проверки лимита 4096, не ждёт EOF, требует завершённый UTF-8 JSON с LF. Противоречивый заявленный источник отвергается; доверенный `source_run_id` назначается по принимающему концу своей попытки. Неполное/неверное сообщение не разрешает удаление. Оба собственных fd закрываются при любом выходе. `final` — обязательство отправителя, исключающее последующий запуск роли; `stopped` означает всю группу роли, не PID.

Чтобы не принять отсутствие опубликованного proc за отсутствие создания, стандартное audit-событие `subprocess.Popen` для запуска переводит его в `unknown` до системного создания (`canary.py:1132`). Возврат процесса устанавливает `started`. Исключение до события оставляет достоверное `not_started`; исключение после события не снимает неизвестность. Env служит адресацией, а не доказательством отсутствия роли. Ранние сигналы по-прежнему откладываются существующим `_SignalDeferral`, их обработчики и исходы не менялись.

До возможного запуска атомарно публикуется собственная запись `<outer_root>/.artel/canary-cleanup/<run_id>.json`: `registered_run` с ID/парой и `retained_pair` с той же идентичностью и `unconfirmed: true`. Она вне удаляемой пары и переживает смерть владельца, в том числе внутри Popen. Для разрешённой уборки удаляются оба каталога и запись; иначе сохраняются прежние адреса и реестр, печатаются причина запрета и путь сведений. Сам реестр сохраняет оба адреса и неизвестность после выхода. Снятие зарегистрированного suite остаётся отдельным действием и не доказывает остановку роли. Восстановление config/профиля и решение об уборке выполняются также при исключении снятия suite.

`orchestrator/doctor/orphans.py:145–184,213` добавляет `cleanup_protected`, чтение только собственного реестра и публичный `orphan_temp_dirs()`. Старое имя делегирует ему; поиск и повторная проверка перед rmtree защищают лишь совпавшую пару. Файл внутри кандидата не становится регистрацией. Прежние защиты владельцев, порядок origin первым и семантика watchdog `cleanup=False` сохранены.

`CanaryDriveFailed` получил необязательный признак `timed_out`; низовой тип и сохранение вывода прежние. `_run_one_task` после единственной записи сбоя поднимает `SystemExit(1)` только для timeout (`canary.py:2853`), прерывая последовательную очередь. Ошибки запуска/старого результата не превращаются в timeout.

## Шаги

1. Сверить версию и действующий лок по ANSWER-9/10/11. Выполнено: show подтвердил in_dev и собственную ветку; HEAD/дерево и все 34 суммы совпали с ANSWER-11. REVIEW.md отсутствует.
2. Реализовать правила уборки, канал и адресную защиту пары на обоих рубежах doctor, остановить очередь при timeout. Выполнено предыдущими шагами; код неизменен, С2.1 на итоговом дереве подтверждён ANSWER-11.
3. Адаптировать три разрешённых имитатора и только timeout-ожидание AC-4; закрыть два места формы profile по точечному ANSWER-10. Выполнено ранее, без иных изменений тестов; ANSWER-11 подтверждает форму и сохранение девяти методов.
4. Проверить закрепление, форму и тесты; регенерировать карту при кодовой правке. Выполнено предыдущими шагами и подтверждено ANSWER-11; в текущем шаге сверены суммы. Кодовых правок нет, карта сохранена. Полный набор developer не запускал.
5. Принять актуальный опыт С2.1 после сверки применимости, закрыть эскалацию, проверить артефакты guard и сдать ready. Выполнено: применимость подтверждена, guard прошёл, статус ready.

## Покрытие требований

| Требование SPEC | Шаг | Реализация и свидетельство |
|---|---|---|
| 1 | 2 | cleanup_decision; 44 входа AC-1 и действительная принимающая граница AC-3; ANSWER-11 |
| 2 | 2 | cleanup_protected; 30 входов AC-2, умерший владелец, повторный барьер и контрольная сирота AC-3 |
| 3 | 2–4 | AC-3, точный SystemExit(1) AC-4; мутация возврата поймана в прошлом шаге |
| 4 | 3–5 | Три имитатора; новые разрешённые строки setUp; все потребители AC-5 прошли; ранние группы и уборка подтверждены ANSWER-11 |
| 5 | 3–4 | Только timeout-ветка исторического AC-4; normal/exception/suite сохранены |
| 6 | 2,4 | Четыре полных входа AC-6 доставлены ANSWER-10, повтор и применимость подтверждены ANSWER-11 |
| 7 | 1,4 | Три функции и код вне функций совпадают с действующим локом; новых функций нет |
| 8 | 4–5 | Контракт, матрица, версии, AC-3/5/6/7 и закрытие С2.1 через ANSWER-11 записаны здесь |

## Влияние на систему

Изменены два рабочих модуля, три разрешённых исторических файла и регенерируемая карта. Схема БД, сроки, гейты, защищённые пути и полномочия не менялись. Новые свойства уже держит неизменённый `tests/test_canary_cleanup_contract.py`, постоянных дублей нет. Два сценария задачи — новый AC-3 test_author и изменённый lifecycle AC-4; новых методов developer не добавлял.

Реальный `canary_drive` без поддержки канала остаётся неподтверждённым, даже при коде 0 и валидном результате. Такая пара сохраняется; это может увеличивать объём временных данных. Подготовка не доказывает снятие живой роли. Управление её группой, затраты и история остаются основной П1. При интеграции необходимо повторить различающие наблюдения: чужой источник, точное число строк (в том числе отдельно контроль/SIG_IGN), опасная пара после смерти владельца, повторный барьер doctor, удаление обычной сироты и живость соседней группы. Интеграция П1 не объявляется проверенной.

Откат — отмена кодового коммита задачи силами Оператора. Откат сам по себе не разрешает удалять уже оставленные пары; для них нужно отдельное доказательство безопасности. Итоговая реализация сохранена автокоммитом Пульта `8ebf7e42ddf35abadf8d6782416a00a2a432e53c`; рабочая копия чистая. В текущем шаге меняются только документы developer в каталоге задачи. Бюджет $100 задан Оператором в ANSWER-10; developer его не переоценивает. merge_after не менялся.

## Сверка версий и закрепления до ANSWER-11

Источник С2.2 — ANSWER-9, актуальность подтверждена ANSWER-10. Дерево на входе шага чистое. Действующий `tests_locked_sha`: `50b621c4c3deff58233f44fde90075c788a4be6e`; документы снимка `cda7f521e77b0bc78dbe4ff63b72f5eb6393e8e5`; HEAD кода `b2b7b398bfad12aca7b60999569b799690653fa8`; база Пульта `42774f087d2fa0af742163643918e105f92cbd0e`. HEAD не менялся. База SPEC `f3129a1cc61b1dd7ae42a601f768c96989593395` — историческая; старый парсер пина `533f26e604cbcb618f385f0c410ecb98dd14c4ce` зафиксирован в `_legacy_entry.py` планки.

Полные перечни лока, подтверждённые ANSWER-9 и совпавшие с доставленными файлами:

- `acceptance_tests/long_lived.sha256.txt`: присутствует, 0 байтов; SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- `acceptance_tests/long_lived_functions.sha256.txt`: SHA256 `188b75d44ed06fafe6f6fed858ee2e5539521f873cbe91a46e1be8c06ba2f8ef`:

```text
d7ac98f562d5c110658068f7c3b0a18e2d97789781ee4b882b59151d233e9f51  tests/test_canary_cleanup_contract.py::test_ac1_cleanup_requires_complete_final_confirmation
63400ee8f75efac95953cf9902096785180f123f7064f406f39445a064767b94  tests/test_canary_cleanup_contract.py::test_ac2_only_registered_retained_pair_is_protected
f8b01cd22fc28221d3a57b42ac68c0aba34dd62a39af8a247c63e8ecfed78ff8  tests/test_canary_cleanup_contract.py::test_ac3_timeout_retains_pair_across_owner_death_and_stale_doctor_search
```

- `acceptance_tests/long_lived_module_code.sha256.txt`: SHA256 `a2275fb7b176bf19a52269a83a5890ede961f7b45e82fc77d082670b30c189b7`:

```text
965417416cea2103ed03d9bb17921f9558fe934e574e254cbe4bf8e4d42b8313 -  tests/test_canary_cleanup_contract.py
```

В базе нового модуля нет. Все четыре суммы исходника повторно вычислены штатными функциями guard в текущем шаге и совпали; см. `developer-answer10-checks.txt`. Полная сумма нового модуля `7c30c6fa7008c38971de2711e1ba2975f817d1b2795f8f04aa3465e821287e19`. Исторических файлов нет ни в одном перечне текущего лока. Исторические локи из подтверждённой выписки: early `6b3e6b2794d2092b8f0c3709450852c1bd60c821`, lifecycle `647310db13332a65dc03b3716fe17885a2d6e68a`, profile `aa388fd9331a203087c92b923ed5633405cc478d`. Усиление lifecycle `db9617711` сохранено. Прямой доступ к БД/ссылкам Пульта не использовался; состояние in_dev и ветка сверялись штатным show.

## Матрица фактического неослабления

| Область | Что изменилось | Сохранение свойств / подтверждение |
|---|---|---|
| early_signal | Только строка `_EARLY_CHILD`: созданный DRIVE отправляет окончательное сообщение до прежнего отчёта готовности | Все методы и помощники AST-идентичны базе; доставку/порядок сигналов не переносили. Итоговая версия подтверждена ANSWER-11: ранние сигналы и уборка прошли с настоящим ps; прежний локальный EPERM закрыт внешним опытом |
| lifecycle | `_CHILD` отправляет сообщение из самого ведущего, ограниченный pipe-барьер перед публикацией прежнего наблюдения; только timeout-ветка AC-4 требует SystemExit и code 1 | Прежние alive_before_signal, assert_signal_cleanup, normal/exception и suite во всех исходах сохранены; файл прошёл |
| profile | Вложенный `setUp.launch` прежнего шага и два разрешённых ANSWER-10 места подготовки: фиксированное зерно и изолированный референс | raise_at_step остаётся до создания; все девять методов, fake_step и прочие помощники AST-идентичны базе. Остальной setUp изменён только по ANSWER-10; 9 passed отдельно, все девять входов AC-5 прошли |
| Общие утверждения | Не изменялись | Разовая AST-планка test_historical_adaptation: 1 passed; `developer-checks.txt` не обнаружил добавленных/удалённых методов |
| drive/parallel/doctor/origin | Не изменялись | 53 passed, 16 subtests passed; файл `developer-compat.txt` |
| Новый контрактный модуль | Не изменялся | 75 входов прошли, включая реальный AC-3; все суммы лока совпали |

AC-3 исполнил одну пару A: настоящий поиск doctor получил A/origin/C до регистрации, остановился на барьере; команда создала клон и собственную запись, ведущий молчал; сторонний отправитель имел только fd B и установил EBADF для фактического fd A, предъявив на B полную декларацию A. Рабочий приёмник передал в cleanup_decision отсутствие подтверждения; timeout дал код 1, один запуск и одну не-green строку. После действительной смерти владельца повторная проверка сохранила A/origin, удалила C с подложным файлом; новый поиск исключил A. Отдельный возможный исполнитель и соседняя группа были живы до уборки стенда. Эти утверждения исполнены неизменённым тестом, а не заменены готовыми словарями. Численные fd/ID в stdout успешного теста не опубликованы; не выдумываются.

## История проверок до ANSWER-10

Ниже сохранена история до ANSWER-10; её отказы и недостающие выписки закрыты внешним опытом, описанным в следующем разделе. Это не результаты повторного запуска в текущем шаге.

Среда: Darwin, Python 3.13.12, pytest 9.1.1, pytest-timeout 2.4.0. Команды исполнялись в переднем плане с timeout 120 с на тест. Никаких моделей, сети и рабочей канарейки; процессы/БД/клоны — изолированные стенды.

1. `python3 -m pytest tests/test_canary_cleanup_contract.py -k 'ac1 or ac2' -p no:cacheprovider -p timeout -o timeout=120 -q`: 74 passed, 1 deselected, 0.18 с.
2. `python3 -m pytest tests/test_canary_cleanup_contract.py tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: 7 failed, 91 passed, 5 errors, 9 subtests passed, 71.05 с. Все отказы — `/bin/ps` EPERM в пяти ранних методах (AC-1/2/3/8/11), в том числе teardown. Контракт, lifecycle, profile зелёные. Краткая выписка отказа — `developer-process-refusal.txt`.
3. `python3 -m pytest tests/test_canary_drive.py tests/test_canary_parallel.py tests/test_01m4beg0003ch0qa1gy0pxat03_clone_marker.py tests/test_01m4axpy1py4ps1yafamd47vby_canary_doctor.py tests/test_01m4g8mnepecnx1tcedw4t4rpx_origin_sweep.py tests/test_canary_doctor_owner.py tests/test_gate_owner_marker.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: 53 passed, 16 subtests passed, 34.69 с; `developer-compat.txt`.
4. Штатный `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_timeout_expectation.py`: 1 passed, код 0. Все три исхода и suite сохранены.
5. Та же команда с `test_legacy_compatibility.py`: 1 passed, код 0, четыре входа с/без codex-home и с/без сообщения. Повтор только для извлечения печатного свидетельства с `PYTEST_ADDOPTS=-rP` также зелёный, но stdout успешного теста не доставлен (`developer-ac6.txt`); временный report.xml удалён раннером. Полные фактические argv/ID/пути/JSON не подменены реконструкцией.
6. Та же команда с `test_historical_adaptation.py::test_ac5_historical_assertions_and_profile_methods_are_preserved`: 1 passed, код 0. Штатная выкладка убрана пультом.
7. Временная мутация только кода: timeout в `_run_one_task` снова возвращает управление. Адресный прогон `python3 -m pytest tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short` дал `AssertionError: SystemExit not raised`, 1 failed, 1 passed, 2 subtests passed, код 1 (`developer-mutation.txt`). После восстановления той же командой — 1 passed, 3 subtests passed, 14.15 с (`developer-restored.txt`). Тесты при мутации не правились.
8. `form_findings` по фактическому diff от подтверждённой базы: шесть находок в неизменённых строках родительского setUp profile. Это чистое вычисление правила, не запуск перехода FSM; подробности в `developer-checks.txt`. Заявки мутации у изменённых тестов присутствуют. AST-проверка: setUp вне launch неизменён.
9. `python3 scripts/codebase_map.py` — код 0; `git diff --check` — код 0. `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/NOTE-developer.md` — код 0, `GUARD: ок (2 файлов)`; записка штатно пропущена как свободный текст.

Полный tests/ не запускался. После подтверждённого EPERM ранние сценарии, полный AC-5 и AC-7 повторно не запускались, ps не подменялся. Снятие записанных групп в teardown вызывается до ps, но успешное ожидание их отсутствия данным опытом не доказано. Повышение привилегий не запрашивалось.

## История шага ANSWER-10 и его проверок

ANSWER-10 проверил код `b2b7b398bfad12aca7b60999569b799690653fa8`, дерево `1056224755afd6980c0fbe4d78b26e2e52120fc8`, документы `162937eed8e5dfb12e1a8491f1f66dc27bfd4118`, пин `533f26e604cbcb618f385f0c410ecb98dd14c4ce`. На этой версии четырёхфайловый прогон: 96 passed, 11 subtests passed; AC-5 21 passed, AC-6 1 passed на четырёх входах, AC-7 11 passed, AC-4 1 passed, все rc 0. Исполнитель использовал настоящий ps, изолированные HOME/TMPDIR и временные копии без внешнего origin; после каждой команды не осталось участников её группы, копии удалены. Эти свидетельства больше не считаются недоставленными.

На входе текущего шага совпали все 34 суммы. После правки изменены только `code/tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py` и `code/docs/codebase-map.md`; у карты только built_at_sha. Остальные 32 суммы, включая рабочие модули, ранний/lifecycle стенды, закреплённый модуль и всю планку, совпали. Поэтому прежние наблюдения AC-3/4/6/7 и незатронутые части AC-5 имеют неизменный код; новый целостный опыт/уборка после правки передаётся по прямому условию ANSWER-10. Его готовность не выводится из зелёности прежней версии.

1. `python3 -m pytest tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: **9 passed, 10.50 с**, rc 0. Лог `developer-answer10-profile.txt`.
2. `form_findings` по четырём тестовым файлам фактического diff от базы `42774f087d2fa0af742163643918e105f92cbd0e`: **[]**. AST всех девяти методов и остальных помощников profile совпадает с HEAD; единственный изменённый метод — setUp. Суммы закреплённого модуля совпали. Отчёт `developer-answer10-checks.txt`. Первая диагностическая заготовка передала str вместо bytes двум функциям guard и завершилась TypeError; после исправления входа проверка выполнена успешно, код guard не менялся.
3. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py preflight 01MA6YHDVED2GVQY3H08E8H38Z`: rc 2, «preflight проверяет только выход из tests_writing». Это отказ применимости команды при in_dev, не красная проверка формы и не разрешение менять состояние. Лог `developer-answer10-preflight.txt`.
4. `PYTEST_ADDOPTS='-k profile' python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_historical_adaptation.py`: фактически собраны **все 21**, **5 failed, 16 passed, 42.03 с**, rc 1. Лог `developer-answer10-ac5.txt`. Все девять profile, четыре lifecycle, два ранних случая без проверки ps и статическая сверка AST прошли. Пять отказов — параметры early AC-1, AC-2, AC-3, AC-8, AC-11 функции `test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation`: `/bin/ps`, PermissionError/EPERM, в том числе teardown. Фильтр окружения не применился; это не выборочный результат 10 passed. Повтор и подмена ps не делались. Сигналы снятия групп вызваны стендом, ожидание их отсутствия не доказано.
5. `python3 scripts/codebase_map.py` и `git diff --check`: rc 0. Выкладку планки убрал Пульт; каталог задачи в worktree отсутствует. Полный tests/ и мерж не выполнялись. `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/NOTE-developer.md`: rc 0, `GUARD: ок (2 файлов)`; записка штатно пропущена как свободный текст.

### Разовые наблюдения AC-3/5/6/7, доставленные ANSWER-10

AC-3: настоящий поиск A/origin/C до регистрации; регистрация команды до запуска; отдельные каналы A/B, фактический A недоступен стороннему отправителю (EBADF), B принимает его декларацию A. Приёмник A не получил подтверждения. Timeout — SystemExit(1), одна красная строка, ноль запусков второго задания. После смерти владельца повторная проверка сохранила оба каталога A и удалила C с подложным файлом; новый поиск исключил A. Живость возможного отдельного исполнителя и соседней группы удержана до уборки. Основание — выполненные утверждения на идентичном рабочем коде и закреплённом AC-3, а не реконструкция численных fd/ID, которых этот тест не печатает.

AC-5: прежние подтверждения своего канала и ошибки до создания доставлены в полном разделе ANSWER-10 «Свидетельства test_historical_adaptation.py». В том числе profile AC-9: `a5d21f1a08cc49a3903633b06b16c7be` — started, собственное final/never_started, confirmed, удаление; `1b13737052c541b7aaef6b5fb7f42837` — not_started, confirmation null, прежнее удаление и RuntimeError. На новом профиле оба пути снова прошли в AC-5, вместе с восемью остальными методами; новые ID успешных проверок раннер не опубликовал.

AC-7: все значения ниже — из ANSWER-10, не из повторного запуска. Полные строки БД, адреса и состояния находятся там же; рабочий код и стенды не менялись.

| Вход | run_stamp | До → после | Исход |
|---|---|---|---|
| after_fork TERM | 20261219T132739Z | 0 → 1 | 143, SIGTERM, red |
| after_fork HUP | 20261219T132742Z | 0 → 1 | 129, SIGHUP, red |
| before_fork TERM | 20261219T132746Z | 0 → 1 | 143, SIGTERM, red |
| before_fork HUP | 20261219T132750Z | 0 → 1 | 129, SIGHUP, red |
| raise_oserror TERM | 20261219T132753Z | 0 → 1 | 143, SIGTERM, red |
| raise_runtime TERM | 20261219T132754Z | 0 → 1 | 143, SIGTERM, red |
| after_fork SIGINT | 20261219T132754Z | 0 → 0 | -2, без строки |
| Контроль без сигнала | 20261219T132758Z | 0 → 1 | 0, drive_failed, red |
| Унаследованный SIG_IGN + SIGINT | 20261219T132758Z | 1 → 2 | 0, drive_failed, red; равен контролю |
| lifecycle TERM | 20261219T132759Z | 0 → 1 | SIGTERM, red |
| lifecycle HUP | 20261219T132803Z | 0 → 1 | SIGHUP, red |
| sequential timeout | 20261219T132806Z | 0 → 1 | 1, drive_failed, red; второй запуск 0 |

AC-6: четыре старых строгих argv приняты без нового флага, каждый реальный процесс завершился кодом 0. SHA всех четырёх `90b5a402923334082476105dbb46bf5f2986daa9`, task_id `01LEGACYFIXTURE`; принятый старый payload и metrics неизменны: outcome killed, escalated false, steps [], metrics steps 1/cost_usd 0.0/review_iterations 0/escalations []/dev_retries 0/outcome killed/kill_note «штатно»/test_author_visited false/ceiling_exhausted false/ceiling_raise null. JSON сохранён/прочитан и принят без problem. Полные исходные объекты со всеми фактическими путями/argv/result/confirmation и диагностикой — ANSWER-10, раздел «Свидетельства test_legacy_compatibility.py». Фактические argv и решения перенесены ниже без сортировки/усечения:

```json
{"profile": false, "confirmed": false, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hkldne54/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "run_id": "6e307034188449f2a6fc65c5e4a0b8ba", "sha": "90b5a402923334082476105dbb46bf5f2986daa9", "code": 0, "decisions": [{"run": {"run_id": "6e307034188449f2a6fc65c5e4a0b8ba", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hkldne54", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-8hlue668", "process_state": "started"}, "confirmation": null, "result": {"remove": false, "reason": "unconfirmed"}}], "clone_exists": true, "origin_exists": true, "diagnostics": "[canary] безопасная уборка неизвестна (unconfirmed); удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hkldne54; /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-8hlue668; сведения: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/canary-cleanup/6e307034188449f2a6fc65c5e4a0b8ba.json\n"}
```

```json
{"profile": false, "confirmed": true, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hqvyevxu/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "run_id": "9acf7d5016064c178f647d044ef0037a", "sha": "90b5a402923334082476105dbb46bf5f2986daa9", "code": 0, "decisions": [{"run": {"run_id": "9acf7d5016064c178f647d044ef0037a", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hqvyevxu", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-9r79kem2", "process_state": "started"}, "confirmation": {"source_run_id": "9acf7d5016064c178f647d044ef0037a", "run_id": "9acf7d5016064c178f647d044ef0037a", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-hqvyevxu", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-9r79kem2", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}], "clone_exists": false, "origin_exists": false, "diagnostics": ""}
```

```json
{"profile": true, "confirmed": false, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-78islntr/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/.artel-canary-codex/.codex"], "run_id": "67fb13aeda00495abb8ad35e9b231fc1", "sha": "90b5a402923334082476105dbb46bf5f2986daa9", "code": 0, "decisions": [{"run": {"run_id": "67fb13aeda00495abb8ad35e9b231fc1", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-78islntr", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-ydqt1zr2", "process_state": "started"}, "confirmation": null, "result": {"remove": false, "reason": "unconfirmed"}}], "clone_exists": true, "origin_exists": true, "diagnostics": "[canary] безопасная уборка неизвестна (unconfirmed); удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-78islntr; /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-ydqt1zr2; сведения: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/canary-cleanup/67fb13aeda00495abb8ad35e9b231fc1.json\n"}
```

```json
{"profile": true, "confirmed": true, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-7peqnpwf/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-home/.artel-canary-codex/.codex"], "run_id": "f2b23e15fb5b49f49a7b7e164c9e8676", "sha": "90b5a402923334082476105dbb46bf5f2986daa9", "code": 0, "decisions": [{"run": {"run_id": "f2b23e15fb5b49f49a7b7e164c9e8676", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-7peqnpwf", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-chqdpq33", "process_state": "started"}, "confirmation": {"source_run_id": "f2b23e15fb5b49f49a7b7e164c9e8676", "run_id": "f2b23e15fb5b49f49a7b7e164c9e8676", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-7peqnpwf", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-z251krtl/tmp/tmp9mx08910/.artel/compat-tmp/artel-canary-origin-chqdpq33", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}], "clone_exists": false, "origin_exists": false, "diagnostics": ""}
```

## Риски

Песочница роли ограничивает ps; опыт и положительное ожидание уборки итогового комплекта подтверждены внешним исполнителем в ANSWER-11 после сверки версии. При последующей смене кода, планки или среды требуется новая оценка применимости; прежний результат автоматически на другую версию не переносится. Реальный ведущий без протокола остаётся неподтверждённым. Вне Пульта реестр не защищает от произвольного ручного rmtree; авария может оставить консервативную запись. Ни отказ среды, ни смерть владельца не дают права удалить пару.

## Предложения системе

1. Бриф первого developer не нёс подтверждённый tests_locked_sha/базу/перечни после фиксации, что вызвало отдельный круг; ANSWER-9 закрыл его. Включать выписку С2.2 в бриф.
2. Доступные роли процессные стенды требуют ps, запрещённого песочницей. Нужен штатный маршрут опыта с версией дерева и подтверждённой уборкой вне ограничения.
3. `plank-run` не публикует stdout успешных тестов и удаляет временный XML; прежняя попытка `PYTEST_ADDOPTS=-rP` результата не изменила. В этом шаге `PYTEST_ADDOPTS=-k profile` также не дошёл до выбора: собрались все 21 проверки и повторился EPERM в ранних сценариях. Нужны штатные выбор параметров и сохранение полного свидетельства без внедрения плагина.
4. Мандат на вложенный `setUp.launch` затрагивает целый setUp для `test_form.form_findings`; неизменяемые по мандату строки становятся находками. Сверять эту совместимость до approve.
5. ANSWER-10 требует preflight после правки developer, но `artel.py preflight` допускает только tests_writing: на in_dev получен код 2. Нужна штатная предпроверка дерева developer; состояние и сам гейт не обходились. Доступная проверка формы выполняется чистой штатной функцией form_findings.


## Завершение по ANSWER-11

Блокирующий вопрос прежнего PLAN закрыт вариантом A в ANSWER-11. Применимость проверена в этом шаге до изменения документов: `git status --short` пуст; `git rev-parse HEAD HEAD^{tree}` вернул соответственно `8ebf7e42ddf35abadf8d6782416a00a2a432e53c` и `4f4352be87e1090aa2aa4e5cbb8b06d11449fbb5`. Это точные код и дерево опыта С2.1. Команда `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA6YHDVED2GVQY3H08E8H38Z` подтвердила состояние in_dev и собственную ветку. REVIEW отсутствует, выкладки планки в worktree нет.

Повторная локальная сверка SHA256 дала **34 совпадения из 34**, расхождений нет. Manifest `developer-answer10-sha256.txt` имеет сумму `3a2c6e3e6c8ad0e0ecf3fee4efa955058d059f11f99845d1d3cbd2c5fcaa0eb3`; подперечень acceptance_tests с LF — `8e2f8818ce1bb7c0e117a8e9cbf355006c9af65bd9f68638f09f2579dbb3ddfa`. Доставленный ANSWER-11 совпал с брифом: SHA256 `84b7a96cb3d41751c071fdeabb7cc95a435ed7a096eb0200f1054985a143737f`. Проверенные им документы — `31e435db3b3b8cc77ce2fbee53ea351bbac8f47c`; база `42774f087d2fa0af742163643918e105f92cbd0e`, пин `533f26e604cbcb618f385f0c410ecb98dd14c4ce`, лок `50b621c4c3deff58233f44fde90075c788a4be6e`. ANSWER-11 подтверждает актуальность выписки ANSWER-9 и отсутствие изменений планки относительно лока. Перечни целых файлов, трёх функций и кода вне функций приведены выше и не менялись. Дополнительных проверок в tests/ developer не добавляет.

Принятые результаты исполнителя С2.1 на **этом же дереве**, не новые локальные запуски developer:

| Проверка | Результат | Время | Код |
|---|---|---|---|
| cleanup_contract, early_signal, lifecycle, profile: четыре файла командой pytest из PLAN | 96 passed, 11 subtests passed | 70.19 с | 0 |
| plank-run test_historical_adaptation.py (AC-5) | 21 passed | 42.84 с | 0 |
| plank-run test_signal_row_matrix.py (AC-7) | 11 passed | 38.90 с | 0 |
| plank-run test_legacy_compatibility.py (AC-6, четыре входа) | 1 passed | 2.10 с | 0 |
| plank-run test_timeout_expectation.py (AC-4) | 1 passed | 13.53 с | 0 |

Среда исполнителя: macOS, Python 3.13.12, pytest 9.1.1, реальный ps; изолированные временные копии Пульта и кода без внешнего origin, отдельные HOME/TMPDIR. Прогоны без фильтров, предел 120 с на тест и внешний предел 600 с, отдельная группа каждой команды. Временный обработчик pytest_runtest_logreport только читал stdout готовых отчётов; проверки не подменялись. После каждой команды подтверждены отсутствие оставшихся участников группы, чистота, ссылка и отсутствие выкладки; временные копии удалены. Дополнительный `/bin/ps -axo pid=,pgid=` после удаления копии подтвердил отсутствие участников всех 14 групп AC-5: 2158, 2163, 4805, 4808, 6882, 6887, 7149, 7150, 96022, 96024, 97809, 97810, 99637, 99640. Это закрывает требование уборки отдельно от зелёности тестов.

ANSWER-11 доставил наблюдения всех потребителей AC-5: собственные окончательные подтверждения после успешного создания, прежние ранние сигналы/ошибки и девять методов profile. Для profile AC-9 успешный запуск `7fb96f8012324def9150c4c2e6578ec2` получил собственное `final: true`, `role_state: never_started` и решение `confirmed`; ошибочный запуск `e39cd523bd13490e896c264cc50e749e` остался `not_started`, сообщение отсутствует, причина удаления `not_started`. Прежние утверждения удаления, RuntimeError и восстановления окружения прошли. Ранний after_fork_raise сохранил `process_state: unknown` и разрешение только по собственному окончательному подтверждению; отсутствие опубликованного процесса не стало доказательством безопасности.

Предыдущие подробные AC-3/4/6/7, включая полные старые argv и точные приращения строк, сохранены выше. ANSWER-11 явно подтвердил их применимость и повторил все прогоны на итоговой версии. Численные значения старого опыта остаются помеченными как ANSWER-10; новые ненапечатанные argv/ID/строки не реконструируются. Контракт канала, сохранение неизвестной пары после смерти владельца, удаление контрольной сироты и граница будущей П1 не изменились.

В этом шаге код и тесты не менялись, поэтому повторять уже подтверждённые прогоны и регенерировать неизменную карту не требуется. Изменение, закрывающее возврат, — принятие актуального доказательства после сверки версии и снятие прежнего статуса escalate. Полный набор, приёмка и мерж остаются Пульту. `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/NOTE-developer.md` завершился rc 0: `GUARD: ок (2 файлов)`; записка штатно пропущена как свободный текст. `git diff --check` — rc 0; кодовая рабочая копия чистая. PLAN переведён в ready, активных вопросов эскалации нет.
