---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/artifact_branch.py, orchestrator/auto.py, tests/test_artifact_branch.py, tests/test_auto.py, tests/test_artifact_branch_server_retry.py, tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py
budget_usd: 45
diff_forecast_kib: 30
---

# SPEC: отказ серверной проверки при отправке документов — своя причина и остановка на повторе

## Контекст
Причину отказа отправки ссылки документов задачи определяет классификатор
`orchestrator/artifact_branch.py:456` (`_classify_push_failure`) по тексту
потока ошибок git. Отказ серверного хука (`[remote rejected] … (pre-receive
hook declined)`) сейчас попадает в «прочее rejected» и записывается как
«non-fast-forward»: запись журнала (`_journal_push_outcome`,
`orchestrator/artifact_branch.py:512`, ветка `:538–542`) опрашивает origin и
советует «свести merge-коммитом», хотя сервер отвергает содержимое коммитов и
сведение истории не помогает. Цикл `auto` (`orchestrator/auto.py:1077`,
`_auto_cycle`) по таким отказам не останавливается: 06.11 одна задача внешнего
проекта получила 11 одинаковых отказов за 14 минут, шаги ролей оплачены
впустую, задача ликвидирована. Задача вводит отдельную причину «отказ серверной
проверки» с текстом сервера и верным советом и останавливает `auto` на втором
подряд таком отказе.

## Требования

1. Новая причина отказа отправки — константа
   `artifact_branch.PUSH_REASON_HOOK = "отказ серверной проверки"`.
2. Классификатор возвращает `PUSH_REASON_HOOK`, когда в тексте (регистр не
   важен) есть строка `[remote rejected]`, у которой текст в скобках
   оканчивается словами `hook declined` (`(pre-receive hook declined)`,
   `(hook declined)`, `(protected branch hook declined)`). Признак проверяется
   после признаков локального отказа git и признаков ответа 5xx и до правила
   «прочее `rejected` — non-fast-forward». Слова `hook`, `declined`, `rejected`
   вне скобок строки `[remote rejected]` (в строках `remote:` сервера)
   признаком не считаются. Сеть не опрашивается. Классификатор доступен
   публичным именем `artifact_branch.classify_push_failure` (решение ANSWER-1).
   Закрытое имя `artifact_branch._classify_push_failure` сохраняется —
   псевдонимом или обёрткой публичной функции с тем же поведением; удалять или
   переименовывать его нельзя, его вызовы в существующих тестах
   (`tests/test_artifact_branch_push.py:23`, помощник `classify`
   `tests/test_artifact_branch_server_retry.py:25`) не правятся (решение 1
   гейта SPEC).
3. Новая публичная функция `artifact_branch.hook_refusal_text(stderr: str) -> str`
   — текст сервера: строки потока ошибок, начинающиеся с `remote:`, без этого
   префикса и без пробелов по краям, пустые пропускаются; затем — текст в
   скобках каждой строки `[remote rejected]` в порядке появления (строки нет —
   ничего не добавляется); элементы соединены через `; `, итог обрезан до 500
   знаков.
4. Запись журнала об отказе причины `PUSH_REASON_HOOK` — одна строка действия
   «push артефактной ветки FAILED» с текстом
   `отказ серверной проверки: <hook_refusal_text(stderr)> — <совет>`, где совет
   — константа `artifact_branch.PUSH_HOOK_ADVICE`: «сервер отклонил содержимое
   коммитов; повтор той же отправки не пройдёт — устрани причину, названную
   сервером». Совет не содержит слов «свести», «merge», «force». Для этой
   причины sha локальной ссылки и sha в origin не читаются: git не вызывается,
   сеть не опрашивается. Повтора отправки, как у «сервер», нет. Запись журнала
   об исходе доступна публичным именем `artifact_branch.journal_push_outcome`
   (решение ANSWER-1).
5. Новая публичная функция
   `artifact_branch.repeated_hook_refusal(rows, since: int) -> str | None`.
   `rows` — записи журнала задачи по порядку (поля `action`, `detail`),
   `since` — индекс первой записи, которую считать новой. Исходы отправки —
   записи действий «push артефактной ветки» и «push артефактной ветки FAILED»;
   прочие записи пропускаются. Функция возвращает `detail` последнего исхода,
   если два последних исхода — отказы с текстом, начинающимся с
   `PUSH_REASON_HOOK`, и последний из них стоит на индексе не меньше `since`;
   иначе `None`. Текст сервера двух отказов не сравнивается.
6. Цикл `auto` после записи старта запоминает число записей журнала задачи и на
   верху каждой итерации (`orchestrator/auto.py:1119`), сразу после проверки
   команды stop, вызывает
   `repeated_hook_refusal` с журналом задачи и запомненным числом. Непустой
   исход — остановка с алертом (поле alert истинно): причина «отправка
   документов задачи дважды подряд отклонена серверной проверкой — <detail>»,
   подсказка называет `artel.py log <id>` и повторный запуск
   `artel.py auto <id>` после устранения причины (текст подсказки — собственный
   либо через модуль подсказки цикла; сам тот модуль не меняется). Остановка
   идёт штатной остановкой цикла с алертом attention; состояние задачи не
   меняется, эскалации нет. Отказ, записанный до старта этого вызова `auto`,
   может быть первым из двух, но два таких отказа сами остановку не вызывают:
   после перезапуска `auto` роль получает один шаг на проверку исправления.
7. Не меняются: причины «non-fast-forward», «сервер», «сеть», «нет origin», их
   порядок, тексты записей и совет «свести merge-коммитом» для
   «non-fast-forward»; повтор отправки при 5xx; правило досылки успеха после
   отказа; число записей журнала на одну отправку (одна запись на отказ);
   отправка ветки кода и гейт мержа; команда `run` вне цикла `auto`.
8. Докстринги модуля и функций `orchestrator/artifact_branch.py`, где
   перечислены причины (`:1–36`, `:456–464`), называют новую причину.
9. Существующие тесты, фиксирующие прежнюю классификацию отказа хука,
   правятся мандатом Оператора на гейте SPEC (`answer`; решение ANSWER-1,
   ADR-0033 А7а) при том же виде утверждения — см. «Матрица неослабления»:
   - `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry`
     — `:120`: ожидаемое значение `artifact_branch.PUSH_REASON_NON_FAST_FORWARD`
     → `artifact_branch.PUSH_REASON_HOOK` при том же `assertEqual`; число
     попыток и пауз (`:121–123`) не меняется; докстринг метода (`:111–112`,
     «причина — последнего ответа (non-fast-forward)») правится вместе с
     `:120` под тем же мандатом и называет новую причину (решение 6 гейта
     SPEC);
   - `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success`
     — `:346`: `startswith(PUSH_REASON_NON_FAST_FORWARD)` →
     `startswith(PUSH_REASON_HOOK)`; `:347`: `endswith("— свести merge-коммитом")`
     → `endswith(PUSH_HOOK_ADVICE)`; докстринг функции (`:334–335`, «одна
     запись отказа прежнего текста») правится под тем же мандатом — только
     слова о прежнем тексте отказа (решение 2 третьего возврата гейта SPEC,
     ANSWER-2); прочие утверждения функции (одна запись отказа на команду,
     одна запись успеха после снятия хука) не меняются.
   Под мандатом ANSWER-2 оба докстринга (`:334–335` и `:111–112`) меняются
   только в словах о прежней причине отказа.

## Критерии приёмки

Общие условия тестов (ТЗ; ADR-0033, поправка 02.12.2026, А1, А5): стиль
pytest, малые, фиксированные входы — литералы `parametrize`, без случайных
входов, без сети и сетевых адресов (адрес `origin` в образцах — путь, например
`../origin.git`), без настоящих пауз. Модули импортируются целиком, первая
строка каждого теста — `assert hasattr(artifact_branch, "<имя>"), "… ещё нет"`,
чтобы на коде базы тест падал провалом проверки. AC-1 — AC-4 и AC-6 — в новом
файле тестов модуля `tests/test_artifact_branch.py`; AC-5 — в новом файле
тестов модуля `tests/test_auto.py`. Долгоживущий сценарий в смысле А2 — один
(AC-5).

Образец отказа хука для тестов (`HOOK`):
`remote: === COMMIT REJECTED ===        \nremote: Error: commit author does not match the pushing account        \nTo ../origin.git\n ! [remote rejected]     refs/artifacts/x -> refs/artifacts/x (pre-receive hook declined)\nerror: failed to push some refs to '../origin.git'`.

Соотношение с правлеными функциями (требование 9): они остаются сторожами
прежнего утверждения в новом значении. AC-1 и AC-3 их не дублируют, а
проверяют новые свойства: границы признака, его порядок относительно
локального отказа git и 5xx, текст сервера в записи, отсутствие обращения к
git.

AC-1. Классификатор отказа отправки на переборе литералов (`parametrize`)
возвращает: `PUSH_REASON_HOOK` — для `HOOK`;
`" ! [remote rejected] a -> a (hook declined)"`;
`" ! [remote rejected] a -> a (protected branch hook declined)"`;
`" ! [remote rejected] main -> main (Pre-Receive Hook Declined)"` (прописные
буквы — «регистр не важен», требование 2).
`PUSH_REASON_NON_FAST_FORWARD` — для
`" ! [rejected]        a -> a (fetch first)\nerror: failed to push some refs"`;
`"non-fast-forward updates"`;
`" ! [rejected] a -> a (fetch first)\n ! [remote rejected] b -> b (pre-receive hook declined)"`;
`" ! [remote rejected] a -> a (failed to update ref)"`;
`" ! [remote rejected] a -> a (missing necessary objects)"`;
`"remote: hook declined the push\n ! [remote rejected] a -> a (failed to update ref)"`.
`PUSH_REASON_SERVER` — для
`"remote: Internal Server Error\n ! [remote rejected] a -> a (Internal Server Error)"`;
`" ! [remote rejected] a -> a (failed)"`;
`"remote: Internal Server Error\n ! [remote rejected] a -> a (pre-receive hook declined)"`.
`PUSH_REASON_NETWORK` — для
`"fatal: unable to access '../origin.git': could not resolve host"`.
Ловит мутацию: признак хука проверяется раньше локального отказа git или
раньше признаков 5xx; признак ищется подстрокой `hook` в любом месте текста;
ветка хука убрана (отказ хука снова «non-fast-forward»); признак хука
сопоставляется с неприведённым текстом — прописные буквы дают другую причину.
Поверхность решения: orchestrator.artifact_branch.classify_push_failure(stderr: str) -> str

AC-2. Текст сервера из потока ошибок: `HOOK` → ровно
`"=== COMMIT REJECTED ===; Error: commit author does not match the pushing account; pre-receive hook declined"`;
40 строк вида `remote: ` и 30 знаков `x` после префикса, без строки
`[remote rejected]` → длина итога ровно 500; две строки `[remote rejected]` с
`(pre-receive hook declined)` и `(hook declined)` без строк `remote:` → ровно
`"pre-receive hook declined; hook declined"`; `"remote: a\nremote: \nremote: b"`
(без строки `[remote rejected]`) → ровно `"a; b"`. Ловит мутацию: префикс
`remote:` или хвостовые пробелы остаются; текст в скобках не добавлен или
берётся только из первой строки отказа; обрезки нет; пустая строка `remote:`
даёт пустой элемент или при отсутствии `[remote rejected]` добавляется пустая
часть — итог не равен `a; b`.
Поверхность решения: orchestrator.artifact_branch.hook_refusal_text(stderr: str) -> str

AC-3. Запись журнала об отказе причины `PUSH_REASON_HOOK` при
`stderr = HOOK`: соединение с БД и запись журнала подменены записывающими
заглушками (`monkeypatch` на модуль `store`); порождение процесса git —
`gitcmd.subprocess.run` (единая точка запуска процессов модуля `gitcmd`: через
неё идут `gitcmd.git`, `gitcmd.read` в обход `gitcmd.git`, функции sha и
`artifact_branch._git`) — заглушкой-провалом, которая валит тест при любом
вызове (требование 4 «git не вызывается»); если реализация введёт в
`orchestrator/artifact_branch.py` собственный вызов `subprocess.run`, тем же
провалом заглушается и `artifact_branch.subprocess.run` (на коде базы модуль
`subprocess` не импортирует). Ровно одна запись, действие
«push артефактной ветки FAILED», текст равен
`f"{PUSH_REASON_HOOK}: {hook_refusal_text(HOOK)} — {PUSH_HOOK_ADVICE}"`; в
тексте нет «свести», «merge», «origin sha»; в `PUSH_HOOK_ADVICE` нет «свести»,
«merge», «force». Ловит мутацию: отказ хука журналируется веткой
non-fast-forward (опрос origin, совет свести историю); запись отказа хука
порождает процесс git любым путём модуля `gitcmd`; текст сервера не
попадает в запись.
Поверхность решения: orchestrator.artifact_branch.journal_push_outcome(task_id: str, branch: str, ok: bool, reason: str, stderr: str, repo: Path, attempts: int = 1) -> None (выход — записи журнала задачи)

AC-4. Повтор отказа хука по журналу на переборе литералов списков записей
(словари `action`, `detail`; `H` — отказ «push артефактной ветки FAILED» с
текстом, начинающимся с `PUSH_REASON_HOOK`; `OK` — успех «push артефактной
ветки»; `N` — отказ «non-fast-forward…»; `X` — посторонняя запись):
`[H, X, H]`, `since=2` → `detail` последнего `H`; `[H, H]`, `since=1` → он же;
`[H, H]`, `since=2` → `None`; `[H, OK, H]`, `since=0` → `None`;
`[H, N, H]`, `since=0` → `None`; `[H]`, `since=0` → `None`; `[]`, `since=0` →
`None`. Ловит мутацию: `since` не учитывается; успех или другой отказ между
двумя отказами хука не сбрасывает счёт; хватает одного отказа.
Поверхность решения: orchestrator.artifact_branch.repeated_hook_refusal(rows: list[dict], since: int) -> str | None

AC-5. Сценарий подключения (требование 6) в двух состояниях задачи, где цикл
`auto` принимает это решение: состояние с агентской ролью и `verifying`.
Песочница цикла `auto` без агента и сети — подмена запуска шага роли
заготовленным шагом, как класс `FakeRun` в `tests/test_auto_cycle.py`, либо
фикстура `light_transition` (`tests/fixtures.py`); статус CI — подмена
`ci.verifying_status`, паузы опроса — без настоящего сна.
(а) Задача в состоянии с ролью; в журнале до старта — две записи отказа `H`;
подменённый шаг роли пишет в журнал ещё одну запись `H` и состояние не
меняет. Команда `auto` задачи запускает ровно один шаг роли и останавливается.
(б) Задача в `verifying`; в журнале до старта — одна запись `H`; подменённый
статус CI на первом опросе пишет в журнал запись `H` и возвращает «проверки
идут» (задача остаётся в `verifying`). Команда `auto` останавливается на верху
следующей итерации до ветки `verifying` (`orchestrator/auto.py:1131`): статус
CI опрошен ровно один раз (повторный опрос валит тест, а не уходит в ожидание
CI).
В обоих вариантах: последняя запись «auto остановлен» содержит «серверной
проверкой» и строку, которую сам тест получает вызовом
`artifact_branch.repeated_hook_refusal` на журнале задачи (записи до этой
остановки, `since` — индекс записи сразу после записи старта `auto`); вывод
команды (подсказка остановки) содержит `artel.py log <id>` и
`artel.py auto <id>` с номером этой задачи; открыт алерт `attention` задачи;
состояние задачи прежнее. Ловит мутацию: проверка не вызвана из цикла
(шагов больше одного, до лимита); `since` не передан (остановка до первого
шага); текст отказа не попал в причину остановки; остановка без алерта;
проверка повтора стоит после ветки `verifying` или рядом с пределом шагов —
задача в `verifying` не останавливается; подсказка остановки потеряна или
без номера задачи. Строки поверхности нет: критерий проверяет связку цикла с
уже названной поверхностью AC-4 — последовательность шагов цикла и записей
журнала, отдельного нового решения в нём нет; цикл — единственная команда,
принимающая это решение (команда `run` вне цикла — «Не входит»).

AC-6. Неизменность записи «non-fast-forward» (требование 7): запись журнала
об отказе причины `PUSH_REASON_NON_FAST_FORWARD` при
`stderr = " ! [rejected]        a -> a (fetch first)\nerror: failed to push some refs"`,
с заглушками `store` как в AC-3 и заглушками `gitcmd.branch_head_sha` →
`"aaa"`, `gitcmd.remote_branch_sha` → `"bbb"`: ровно одна запись «push
артефактной ветки FAILED», текст начинается с `PUSH_REASON_NON_FAST_FORWARD`,
содержит «локальный sha aaa, origin sha bbb» и оканчивается
«— свести merge-коммитом». Ловит мутацию: ветка хука поглотила
non-fast-forward (совет хука или без sha); совет «свести merge-коммитом»
пропал. Свойство держит и неизменный
`tests/test_artifact_branch_push.py:162–178`; критерий дублирует его в файле
тестов модуля — см. «Матрица неослабления».
Поверхность решения: orchestrator.artifact_branch.journal_push_outcome(task_id: str, branch: str, ok: bool, reason: str, stderr: str, repo: Path, attempts: int = 1) -> None (выход — записи журнала задачи)

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry` `:120`: `assertEqual(reason, artifact_branch.PUSH_REASON_NON_FAST_FORWARD)` → `assertEqual(reason, artifact_branch.PUSH_REASON_HOOK)` | повтор «сервер» прекращается на ответе другой причины, возвращается причина последнего ответа — `tests/test_artifact_branch_server_retry.py:110–123` | остаётся | тот же метод `:120–123` в новом значении (вид `assertEqual`, точное значение; попытки и паузы прежние); классификация хука — AC-1 | ок (мандат на гейте SPEC, ANSWER-1) |
| то же `:120` | отказ хука классифицируется как «non-fast-forward» — `tests/test_artifact_branch_server_retry.py:120` | исчезает вместе с механизмом (требование 2 меняет классификацию намеренно) | — | ок |
| `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success` `:346`: `startswith(PUSH_REASON_NON_FAST_FORWARD)` → `startswith(PUSH_REASON_HOOK)` | причина в записи отказа при настоящем хуке origin — `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:346` | остаётся | та же функция `:346` в новом значении; AC-1, AC-3 | ок (мандат на гейте SPEC, ANSWER-1) |
| то же, `:347`: `endswith("— свести merge-коммитом")` → `endswith(PUSH_HOOK_ADVICE)` | совет в записи отказа при настоящем хуке — `:347` | остаётся | та же функция `:347` в новом значении; AC-3 | ок (мандат на гейте SPEC, ANSWER-1) |
| то же, `:347` | совет «свести merge-коммитом» в записи «non-fast-forward» — `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:347` (при настоящем хуке) и `tests/test_artifact_branch_push.py:162–178` (`test_journals_both_sha_direction_and_the_merge_hint`: пара sha и «merge-коммитом» при отказе `fetch first`) | остаётся (требование 7) | `tests/test_artifact_branch_push.py:162–178` без изменений; AC-6 (`tests/test_artifact_branch.py`) его дублирует | ок |
| `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry` докстринг `:111–112`: «(non-fast-forward)» → новая причина | описание метода, утверждений нет | остаётся (текст следует за `:120`) | тот же метод `:120` | ок (мандат на гейте SPEC, решение 6) |
| `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success` докстринг `:334–335`: «одна запись отказа прежнего текста» — только слова о прежнем тексте отказа | описание функции, утверждений нет | остаётся (текст следует за `:346–347`) | та же функция `:346–347` | ок (мандат ANSWER-2; решение 2 третьего возврата гейта SPEC) |
| `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success`, прочие утверждения функции | одна запись отказа на команду, одна запись успеха после снятия хука — `:345`, далее по функции | остаётся | та же функция без изменений | ок |

## Оценка объёма и деление

Сигналов «подозрения на большой объём» по порогам guard нет: два модуля
кода (`orchestrator/artifact_branch.py`, `orchestrator/auto.py`), шесть
критериев, бюджет ниже порога. Шесть файлов зоны (четыре — тесты) дают класс
калибровки ~$45 (`config.BUDGET_CALIBRATION_TABLE`: до 15 критериев и до 7
файлов); «Рамка: $15» ТЗ ниже пола калибровки $25, `budget_usd` — по
калибровке (решение ANSWER-1).

Прогноз диффа: 30 КиБ

Обоснование монолита (утверждает Оператор): смена классификации отказа хука
(требование 2) без одновременной правки двух существующих тестов
(требование 9) оставляет полный набор `tests/` красным, поэтому классификатор,
запись журнала и правка тестов неразделимы. Остановка `auto` (требование 6) —
около двух десятков строк поверх `repeated_hook_refusal`; отдельная подзадача
под неё повторила бы постоянную часть цены (аналитик, аудит, тесты, ревью)
ради малой правки, а без неё первая часть оставляет повтор отказов в `auto`
неостановленным — исходный ущерб ТЗ.

## Не входит

- Прочие отказы сервера, которые сейчас тоже записываются как
  «non-fast-forward» (`(missing necessary objects)`, `(cannot lock ref …)`), —
  отдельное решение.
- Исправление причины, названной сервером (например, автора коммитов ссылки
  документов у внешнего проекта), и переписывание уже отклонённых коммитов.
- Остановка команды `run` вне `auto` и надзора эпика `auto --epic`.
- Сокращение числа записей журнала на повторных отказах.
- Отправка ветки кода и `main` (гейт выхода из `tests_writing`, гейт мержа).
- Сравнение текста сервера двух отказов в `repeated_hook_refusal` («тот же
  отказ» — по причине; правило очистки sha не вводится).
- Правка модулей только для чтения из ТЗ (`gitcmd`, `store`, `alerts`,
  `cycle_hint`, `runner`, `fsm_merge_gate`, `advance_gates/tests_writing`,
  `doctor/*` и прочих) и иных тестов, кроме названных в зонах.

## Материалы

- ТЗ: `tasks/01M8WA2G09V3WKKBXRDYHH2FZS/TZ.md`; ответы Оператора: `ANSWER-1.md`, `ANSWER-2.md` (мандат тестов).
- Решения Оператора на гейте SPEC (первый возврат) — где исполнены, сверены с
  кодом базы: 1 — требование 2 (закрытое имя сохраняется; держат неизменные
  `tests/test_artifact_branch_push.py:23`, `tests/test_artifact_branch_server_retry.py:25`);
  2 — AC-2 (случай `a; b`, снято не различающее утверждение); 3 — AC-5 (б),
  ветка `verifying` `orchestrator/auto.py:1131`; 4 — AC-5, подсказка печатается
  `auto_stop` (`orchestrator/auto.py:625`) строкой «дальше:» вывода, в журнал
  не пишется — проверяется по выводу; 5 — AC-1 (прописные буквы); 6 —
  «Матрица неослабления» и требование 9 (докстринг `:111–112`). Все тесты —
  на временных дублёрах (заглушки `store`/`gitcmd`, песочница цикла), не на
  настоящем репозитории.
- Решения Оператора на гейте SPEC (второй возврат), сверены с кодом базы:
  1 — AC-3: заглушки-провалы на `artifact_branch._git` (`:166`, обёртка
  `gitcmd.in_repo`) и `gitcmd.git` (`orchestrator/gitcmd.py:1453`) сверх
  функций sha; нынешние вызовы git при записи отказа non-fast-forward —
  `orchestrator/artifact_branch.py:539–540`; тест на временных заглушках, не на
  настоящем репозитории. 2 — верх итерации цикла `auto` с проверкой команды
  stop — `orchestrator/auto.py:1119` (требование 6); `orchestrator/auto.py:153`
  — сон ожидания зоны, SPEC на него не опирается; AC-5 без изменений.
- Решения Оператора на гейте SPEC (третий возврат), сверены с кодом базы:
  1 — AC-3: заглушка-провал на `gitcmd.subprocess.run` вместо заглушек
  отдельных функций; `gitcmd.read` (`orchestrator/gitcmd.py:1750`, запуск
  `:1774`) зовёт процесс в обход `gitcmd.git`, прямые `subprocess.run` модуля
  `gitcmd` — также `:457`, `:679`, `:697`, `:961`, `:1490`, `:1680`, `:1904`;
  `orchestrator/artifact_branch.py` на базе `subprocess` не импортирует
  (заглушка `artifact_branch.subprocess.run` — только если реализация введёт
  свой вызов). Тест на временной заглушке, не на настоящем репозитории.
  2 — требование 9 и «Матрица неослабления» называют правку обоих
  докстрингов (`:334–335`, `:111–112`) под мандатом ANSWER-2; адрес теста
  совета merge-коммитом — `tests/test_artifact_branch_push.py:162–178`
  (`test_journals_both_sha_direction_and_the_merge_hint`, строка `:162`);
  AC-6 по существу без изменений.
- Признаки хука в других местах пульта: `fsm_merge_gate._MAIN_MOVED_PUSH_MARKERS`
  (`:1358`), `advance_gates/tests_writing._SERVER_REJECT_MARKERS` (`:119`).
- Образец счёта «одно основание подряд»: `orchestrator/auto.py:813`
  (`_pull_conflict_marker_streak`); остановка с алертом — `orchestrator/auto.py:625`
  (`auto_stop`), исход `Stop` — `:755`.
- Спорное из ТЗ: хвост строки `[remote rejected]` в записях 06.11 не
  сохранился; `(pre-receive hook declined)` следует из формы вывода git.
