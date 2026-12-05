---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/artel.py, orchestrator/fsm.py, orchestrator/zone_lock.py, orchestrator/config.py, orchestrator/auto.py, orchestrator/doctor/hung_test_watchdog.py, docs/operator-session.md, tests/test_artel.py, tests/test_zone_lock.py, tests/test_config.py, tests/test_approve_no_answer_units.py, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py, tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py, tests/test_spec_audit_gate.py
budget_usd: 45
---

# SPEC: основание обязательно для `approve --accept-audit-fail`, `approve --no-answer` и `zone-release`

## Контекст
Три способа Оператора снять гейт или блокировку — `approve <id> --accept-audit-fail`
(принять вердикт аудита SPEC `fail`), `approve <id> --no-answer` (снять эскалацию с
меткой «нужен шаг роли» без ANSWER) и `zone-release <id>` (снять ожидание зоны) —
сейчас не требуют текста причины и не пишут её в журнал. Сейчас оба ключа `approve`
разбираются как логические (`_approve_bool_flag`, `orchestrator/artel.py`), а
`approve <id> --no-answer "текст"` принимает «текст» за sha. `zone-release` читает
только `<id>` (`zone_lock.cmd_zone_release(task_id)`). Задача делает основание
обязательным и пишет его в журнал в тех же записях, что уже есть. Приём не новый:
для ключей `approve` берётся форма `--accept-red "<основание>"`, для `zone-release` —
форма `ci-rerun <id> --reason "<основание>"` (`_reason_arg`).

## Требования

1. `approve <id> [sha] --accept-audit-fail "<основание>"`: ключ принимает основание
   следующим аргументом, той же формой, что `--accept-red`. Отказ получают такие случаи:
   ключ стоит последним; значение пустое или из одних пробелов; значение начинается с
   `--`. Отказ происходит до любого действия: lease не берётся, журнал не пишется,
   состояние задачи прежнее. Текст отказа называет ключ и синтаксис
   `artel.py approve <id> --accept-audit-fail "<основание>"`.
2. `approve <id> [sha] --no-answer "<основание>"` — то же правило, что в требовании 1.
   Синтаксис в отказе: `artel.py approve <id> --no-answer "<основание>"`.
3. Разбор остальных аргументов `approve` не меняется:
   - основание этих двух ключей не принимается ни за sha, ни за другой ключ;
   - sha разбирается одинаково, стоит ли он до ключа или после пары «ключ и основание»;
   - текст ключа, который оказался значением другого ключа (например,
     `--accept-red --no-answer`, `--note --no-answer`), ключом не считается — как сейчас,
     в том числе когда за ним стоит ещё аргумент (sha): такой текст не забирает
     следующий аргумент как своё основание.

   Закрытые имена `_approve_no_answer_arg`, `_approve_accept_audit_fail_arg` и
   `_approve_sha_arg` сохраняются; первые две возвращают основание либо `None`.
   `_approve_bool_flag` сохраняется для `--as-epic`. Позиции новых пар «ключ и
   основание» попадают в `_approve_reason_indices` и действуют на разбор всех ключей.
4. `fsm.cmd_approve` принимает основание через прежние параметры, меняется только их
   тип: `no_answer: str | None = None`, `accept_audit_fail: str | None = None`.
   Проверки «допустим только в состоянии …» прежние. Форму основания (пустое,
   пробельное, начинается с `--`) проверяет только диспетчер; `fsm` проверяет лишь
   истинность значения и не зовёт у него строковых методов — прямой вызов
   `fsm.cmd_approve(…, accept_audit_fail=True)` в
   `tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py` остаётся рабочим.
5. Основание пишется в журнал в тех же местах, что и сейчас, и только там:
   - запись `ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION` («эскалация снята без ответа»)
     содержит, как и раньше, текст эскалации и дополнительно строку `основание: <текст>`;
   - запись `spec_audit.ACCEPTED_FAIL_ACTION` («аудит SPEC: вердикт fail принят
     Оператором») содержит строку `основание: <текст>`.

   Названия записей, актор `operator`, условия появления записей и переходы состояний
   не меняются. `--no-answer` на эскалации без метки «нужен шаг роли» по-прежнему
   ничего не пишет; `--accept-audit-fail` при вердикте аудита не `fail` тоже ничего не
   пишет. В этих двух случаях основание обязательно (требования 1–2), но в журнал не
   попадает.
6. `zone-release <id> --reason "<основание>"`: значение берёт `_reason_arg`, той же
   формой, что у `ci-rerun`. Подпись команды:
   `zone_lock.cmd_zone_release(task_id: str, reason: str | None) -> None`.
   - Отказ даёт сама команда в трёх случаях: основания нет (`None`), оно пустое или
     пробельное, оно начинается с `--`. Исключение: `zone-release <id> --reason` с
     ключом последним отказывает ещё в диспетчере прежним текстом `_reason_arg`
     («--reason требует основание следующим аргументом.»); синтаксиса команды в нём не
     требуется.
   - При отказе: `sys.exit` с текстом, где названы `--reason` и синтаксис
     `artel.py zone-release <id> --reason "<основание>"`; записи в журнале нет;
     ожидание зоны не снимается.
   - При основании пишется прежняя запись `RELEASE_ACTION` от актора `operator`; её
     текст сохраняет слова «осознанный риск» и дополнен строкой `основание: <текст>`.
   - Lease команда по-прежнему не берёт.
7. Все подсказки и справка, где эти ключи предлагаются к вводу, предлагают их только
   вместе с основанием, в точном виде `--accept-audit-fail "<основание>"`,
   `--no-answer "<основание>"`, `zone-release <id> --reason "<основание>"`. Места
   (перечень факта 6 ТЗ, номера строк — на `d9933fe6`):
   - `orchestrator/fsm.py` — отказ гейта SPEC при вердикте `fail` (около 1456–1458) и
     отказ approve без ANSWER (около 1870–1873);
   - `orchestrator/auto.py` — подсказка остановки на `spec_gate` при вердикте `fail`
     (около 605–608) и подсказка, когда исчерпан потолок ожидания зоны (около 214–217);
   - `orchestrator/config.py` — `ESCALATED_ROLE_STEP_HINT` (используется в
     `AUTO_STOP_ESCALATED_ROLE_STEP` и в `orchestrator/auto.py`) и
     `AUTO_STOP_ZONE_WAIT`;
   - `orchestrator/doctor/hung_test_watchdog.py` — выход в `check_zone_waits`; вид
     прежний, без префикса `artel.py`: `zone-release <id> --reason "<основание>"`;
   - справка `orchestrator/artel.py` (все места, где названы три ключа);
   - `docs/operator-session.md` — абзацы о `--no-answer`/`--accept-audit-fail` (около
     258) и о `zone-release` (около 321): называют основание и говорят, что оно видно
     в журнале. Абзац о `--no-answer` по-прежнему упоминает журнал.
8. Не меняются: `--accept-red`, `--fixes-main`, `--during-canary`, `--note`,
   `--as-epic`, `--fresh-suite` и их тексты; `ci-rerun`, `kill`, `amend-tests`;
   `RELEASE_ACTION` и все, кто его читает (`orchestrator/zone_lock.py`,
   `orchestrator/answer.py` читают запись по действию); остальные пути `approve`.
9. Существующие тесты правятся только так, как описано ниже, и только по мандату
   Оператора на гейте SPEC (ADR-0033, А7а: смена вида утверждения или правка
   помощника класса). Правит разработчик; автор тестов эти функции не трогает.
   Сценарии, песочницы, помощники (кроме названных), имена функций, строки
   «Ловит мутацию» и прочие утверждения правленых функций не меняются. Литерал
   основания — постоянная строка.
   - `tests/test_approve_no_answer_units.py`:
     - `ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag` — в обоих списках
       после ключа ставится основание; утверждение «ключ поднят» становится
       утверждением «значение равно основанию»;
     - `NoAnswerFlagOnPlainEscalationTest::test_flag_on_escalation_without_marker_writes_no_cleared_record`
       — в вызов добавляется основание.
   - `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py`:
     - `NoAnswerFlagReturnsTest::test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step`
       — основание добавляется в вызов; к утверждению о записи добавляется требование,
       чтобы та же запись несла `основание: <литерал>`;
     - `NoAnswerFlagKeepsBaselineTest::test_ac5_flag_does_not_bypass_answer_baseline`
       — в вариант ключа добавляется основание;
     - `NoAnswerFlagOutsideEscalatedTest::test_ac7_no_answer_flag_outside_escalated_is_refused_by_name`
       — добавляется основание (иначе тест проверял бы отказ формы вместо отказа по
       состоянию);
     - `AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked`
       и `AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve`
       — к проверке подсказки `escalated` добавляется наличие
       `--no-answer "<основание>"`.
   - `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py`, класс
     `AcceptAuditFailTest`:
     - `test_ac20_fail_verdict_needs_flag_in_both_forms` — основание после `FLAG` во
       всех вызовах с ключом; к утверждению о записи «аудит SPEC: вердикт fail принят
       Оператором» добавляется: основание стоит в той же записи журнала;
     - `test_ac20_fail_verdict_short_form_needs_flag` — так же;
     - `test_ac20_flag_outside_spec_gate_refused_and_no_verdict_passes` — основание
       после `FLAG`, чтобы по-прежнему проверялся отказ по состоянию.
   - `tests/test_zone_lock.py`, класс `ZoneLockTest`:
     - `test_operator_release_after_boundary_lifts_conflict`,
       `test_release_before_boundary_does_not_lift_a_later_visit`,
       `test_cmd_zone_release_resolves_prefix` — в вызов добавляется основание;
     - `test_cmd_zone_release_journals_conscious_risk` — основание в вызове и
       утверждение `основание: <литерал>` в тексте записи.
   - `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py`:
     - помощник `ZoneWaitSandbox.interrupted_wait`: ожидаемая подсказка потолка —
       `zone-release {task_id} --reason "<основание>", затем …` (подсказку проверяет
       `InterruptedWaitStopUnchangedTest::test_ac2_stop_outcome_output_and_journal_unchanged`;
       помощник зовут также `InterruptedWaitJournalTest::test_ac1_every_non_release_exit_journals_one_interrupted_record`
       и `StartRefusalAfterExitTest::test_ac7_refusal_holds_after_every_exit_and_release_lets_through`);
     - `StartRefusalAfterExitTest::test_ac7_refusal_holds_after_every_exit_and_release_lets_through`
       — в вызов `cmd_zone_release` добавляется основание.
   - `tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py`: помощник
     `Pult.release_zone` — `self.ok("zone-release", task, "--reason", <литерал>)`
     (его зовёт `test_ac7_released_zone_wait_relaunches_next_poll`, вариант
     `"zone-release"`).
   - `tests/test_spec_audit_gate.py`:
     `AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag` — ожидаемое
     значение первого `assertIn` (подсказка при `fail`) меняется с
     `spec_audit.ACCEPT_FAIL_FLAG` на `f'{spec_audit.ACCEPT_FAIL_FLAG} "<основание>"'`,
     вид утверждения тот же (`assertIn`). Утверждение `assertNotIn` при `pass` остаётся
     без изменений. Эта правка идёт тем же мандатом, что и остальные пункты требования 9,
     а не разделом «Меняемое поведение» — см. «Решения Оператору», п. 1.
10. Прочие существующие тесты не меняются (перечень только-чтения — в «Не входит»).

## Критерии приёмки

Новые тесты кладутся в файлы тестов модулей (ADR-0033 п.7), входы — литералы (А5). В
файлах pytest `parametrize` не используется: случаи идут литеральным списком в одной
функции, и первым стоит случай, на котором база неверна провалом проверки (не ошибкой
вызова). В `tests/test_zone_lock.py` пишется в его стиле unittest. Настоящая база
пульта, настоящие записи проектов и сеть не используются.

Значения аргументов вызова, записанного вместо `fsm.cmd_approve` в AC-1 и AC-2,
сравниваются по параметрам подписи настоящей `fsm.cmd_approve`: подпись берётся до
подмены, запись вызова `(args, kwargs)` связывается с ней
(`inspect.signature(...).bind(*args, **kwargs)` и `apply_defaults()`). Так тест не
зависит от того, передаёт ли диспетчер значение позиционно или по имени.

AC-1. Основание `--accept-audit-fail` доходит до `fsm.cmd_approve`, sha разбирается
по обе стороны пары «ключ и основание», а текст нового ключа, оказавшийся значением
другого ключа, не забирает следующий аргумент. Новая функция в `tests/test_artel.py`,
фикстура `tmp_root`, `fsm.cmd_approve` заменён записью вызова (как образец
`record_calls` того же файла). Случаи по порядку:
1) `approve T001 <H> --accept-audit-fail "основание два"` → `sha == H`,
   `accept_audit_fail == "основание два"` (на базе `accept_audit_fail is True` —
   провал проверки);
2) `approve T001 --accept-audit-fail "основание два" <H>` → `sha == H`,
   `accept_audit_fail == "основание два"`;
3) `approve T001 --accept-red --accept-audit-fail <H>` → `sha == H`,
   `accept_red == "--accept-audit-fail"`, `accept_audit_fail is None`;
4) `approve T001 --accept-red --no-answer <H>` → `sha == H`,
   `accept_red == "--no-answer"`, `no_answer is None`.
Случай «`--no-answer` с основанием по обе стороны от sha» держит правленый
`ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag` (требование 9); случай
«текст ключа как значение `--accept-red` без аргумента за ним» уже держит
`ApproveArgsTest::test_reason_text_equal_to_flag_is_not_the_flag` — без изменений.
Поверхность решения: orchestrator.artel.main(sys.argv: list[str]) -> вызов fsm.cmd_approve(task_id, sha, accept_red=str|None, no_answer=str|None, accept_audit_fail=str|None) либо SystemExit(str)
Ловит мутацию: основание не прочитано (передаётся `True`) — случаи 1 и 2 по значению
`accept_audit_fail`; основание принято за sha — случай 2 (sha становится
«основание два»; в случае 1 sha стоит первым, и эту мутацию он не видит); sha после
пары «ключ и основание» потерян — случай 2; позиция нового ключа берётся первым
вхождением его текста (`rest.index`), и ключ, стоящий значением `--accept-red`,
забирает следующий аргумент как своё основание — случаи 3 и 4 (sha пропадает,
значение ключа не `None`).

AC-2. Отказ формы основания у обоих ключей `approve` — в диспетчере, до вызова
`fsm.cmd_approve`. Та же поверхность и файл, новая функция. Для каждого из ключей
`--no-answer` и `--accept-audit-fail` случаи: ключ стоит последним; ключ и `""`; ключ
и `"   "`; ключ и `"--fresh-suite"` (случай на границе). Первый случай —
`approve T001 --no-answer` (на базе вызов проходит с `True`, `SystemExit` нет —
провал проверки). В каждом случае `SystemExit`, текст содержит синтаксис
`artel.py approve <id> <ключ> "<основание>"` (буквально, с `<id>`, как отказ
`--accept-red`; `<ключ>` — тот из двух, что в случае), запись вызова пуста.
Поверхность решения: orchestrator.artel.main(sys.argv: list[str]) -> SystemExit(str) без вызова fsm.cmd_approve
Ловит мутацию: проверка `is None` вместо `strip()` — `""`/`"   "`; пробельное
основание принято — `"   "`; значение, начинающееся с `--`, взято за основание —
`"--fresh-suite"`; отказ стоит после вызова `fsm.cmd_approve` — запись вызова не
пуста; проверка только у одного ключа — случаи второго ключа; отказ без синтаксиса
команды либо с синтаксисом другого ключа — сверка текста.

AC-3. Диспетчер передаёт основание `zone-release` по ключу `--reason`. Новая функция
в `tests/test_artel.py`, фикстура `tmp_root`. `zone_lock.cmd_zone_release` заменён
функцией с подписью `(task_id, reason=None)`, которая записывает пару
`(task_id, reason)` — значения параметров, а не форму вызова: верна и позиционная
передача, и `reason=` по имени. Случаи по порядку:
1) `zone-release T001 --reason "основание три"` → запись `("T001", "основание три")`
   (на базе диспетчер зовёт с одним аргументом, запись `("T001", None)` — провал
   проверки);
2) `zone-release T001` → запись `("T001", None)`.
Поверхность решения: orchestrator.artel.main(sys.argv: list[str]) -> вызов zone_lock.cmd_zone_release(task_id: str, reason: str | None)
Ловит мутацию: диспетчер не передаёт основание — случай 1; берёт его позиционно, а
не по ключу `--reason` — случай 1 (позиционно второй аргумент — `--reason`);
при отсутствии ключа подставляет пустую строку вместо `None` — случай 2.

AC-4. Отказ `zone_lock.cmd_zone_release` без годного основания. Новый метод класса
`ZoneLockTest` в `tests/test_zone_lock.py`. Подготовка — как в
`test_operator_release_after_boundary_lifts_conflict`: своя зона `a/b`, другая задача
в `in_dev` на `a/b`, запись `state -> in_dev`. Первой проверкой метод утверждает, что
у `zone_lock.cmd_zone_release` есть параметр `reason`
(`inspect.signature(zone_lock.cmd_zone_release).parameters`; имя параметра задано
подписью требования 6). На базе подпись — `cmd_zone_release(task_id)`: прямой вызов
с двумя аргументами дал бы `TypeError`, то есть ошибку вызова, а не провал проверки,
поэтому база падает на этой первой проверке провалом проверки. Затем случаи по
порядку, прямым вызовом команды: основание `None`; `""`; `"  "`; `"--x"` (случай на
границе). В каждом случае `SystemExit`, текст содержит синтаксис
`artel.py zone-release <id> --reason "<основание>"` (буквально, с `<id>`), число
записей журнала задачи прежнее, `zone_lock.blocking_conflict` по-прежнему не `None`.
Поверхность решения: orchestrator.zone_lock.cmd_zone_release(task_id: str, reason: str | None) -> None либо SystemExit(str)
Ловит мутацию: отказ только при `None` — случаи `""`, `"  "`; `"--x"` принят за
основание — случай `"--x"`; запись `RELEASE_ACTION` пишется до проверки основания —
число записей журнала; проверка в диспетчере, а не в команде — прямой вызов команды с
`None` проходит; отказ без синтаксиса команды — сверка текста.

AC-5. Основание `zone-release` в журнале. Держит существующий тест
`tests/test_zone_lock.py::ZoneLockTest::test_cmd_zone_release_journals_conscious_risk`,
правленый разработчиком по требованию 9 (автор тестов эти функции не трогает):
запись `RELEASE_ACTION` от `operator` содержит «риск» и `основание: <литерал>`.
Исход трассируемости у автора тестов — пометка `ci` (`# AC-5: ci — <причина>`):
критерий исполнен зелёным CI ветки, где прогоняется этот существующий тест; ручной
приёмки и пометок `manual`/`skip` критерий не требует. Строки поверхности нет:
критерий держит запись журнала как следствие вызова команды (последовательность
действий с БД), правило отказа — у AC-4.
Ловит мутацию: основание не пишется в журнал — нет `основание: <литерал>`; основание
заменяет прежний текст, и слово «риск» пропадает.

AC-6. Основание `--no-answer` в журнале. Держит существующий тест
`tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::NoAnswerFlagReturnsTest::test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step`,
правленый разработчиком по требованию 9: запись Оператора
`ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION` несёт и текст эскалации, и
`основание: <литерал>`. Исход трассируемости у автора тестов — пометка `ci`
(`# AC-6: ci — <причина>`): критерий исполнен зелёным CI ветки, где прогоняется этот
существующий тест. Строки поверхности нет: критерий держит запись журнала на
переходе `approve` (последовательность действий с БД), отдельного решения в нём нет.
Ловит мутацию: основание не пишется — нет `основание: <литерал>`; основание вытесняет
текст эскалации — нет текста эскалации.

AC-7. Основание `--accept-audit-fail` в журнале. Держат существующие тесты
`tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms`
и `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag`,
правленые разработчиком по требованию 9: после approve с основанием задача ушла с
гейта, а запись о принятии `fail` несёт основание; в форме с sha чужой sha даёт отказ
«не совпадает». Исход трассируемости у автора тестов — пометка `ci`
(`# AC-7: ci — <причина>`): критерий исполнен зелёным CI ветки, где прогоняются эти
существующие тесты. Строки поверхности нет: критерий держит запись журнала и переход
`approve` (последовательность действий с БД и FSM).
Ловит мутацию: основание не пишется — нет основания в записи (обе функции);
основание принято за sha — короткая форма `approve <id> --accept-audit-fail
"<основание>"` (`test_ac20_fail_verdict_short_form_needs_flag`): основание уходит в
сверку sha, approve отказывает, задача остаётся на гейте. Форма с sha
(`approve <id> <sha> --accept-audit-fail "<основание>"`) эту мутацию не видит: sha
стоит первым; ту же мутацию держит AC-1, случай 2.

AC-8. Подсказка остановки `auto` на ожидании зоны предлагает `zone-release` с
основанием. Новая функция в новом файле тестов модуля `tests/test_config.py` (pytest,
без фикстуры): `config.AUTO_STOP_ZONE_WAIT[1].format(id="T001")` содержит
`artel.py zone-release T001 --reason "<основание>"`. На базе падает провалом
проверки. Подсказку `escalated` держат правленые по требованию 9 функции
`AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked`
и `AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve`,
подсказку `spec_gate` — правленый
`AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag`. Строки
поверхности нет: критерий проверяет постоянное значение модуля, а не правило с
входом.
Ловит мутацию: подсказка ожидания зоны предлагает команду без основания.

AC-9. Разовая проверка в документах задачи (не `tests/`). Поиск `--no-answer`,
`--accept-audit-fail`, `zone-release `, `NO_ANSWER_FLAG` и `ACCEPT_FAIL_FLAG` по
`orchestrator/` и `docs/operator-session.md` в ветке задачи плюс сверка по списку
каждого места требования 7 (в отказе гейта SPEC и отказе approve без ANSWER в
`orchestrator/fsm.py` и в подсказке `spec_gate` в `orchestrator/auto.py` ключ собран из
константы, литерала нет). Каждое вхождение, где ключ предлагается к вводу, содержит
основание в виде требования 7. Перечень вхождений с вердиктом прикладывается. Строки
поверхности нет: критерий — факт задачи (разовая группа).
Ловит мутацию: пропущена подсказка в `fsm.py`, `auto.py` (потолок ожидания),
`doctor/hung_test_watchdog.py`, справке `artel.py` или `docs/operator-session.md`.

## Предел сценариев (А2)
По определению А2 сценарий — функция, которая берёт фикстуру либо наследует
песочницу. Новых сценариев четыре: AC-1, AC-2, AC-3 (фикстура `tmp_root`) и AC-4
(метод класса-наследника `TaskSeededTmpRootTest`); AC-8 — малый тест без фикстуры.
Правленых по требованию 9 функций в песочницах больше двух.

Обоснование превышения предела в два сценария: новые сценарии — разбор аргументов и
отказ команды без внешних процессов, дешёвые; правленые — существующие функции, правка
которых сводится к основанию во входе и одной строке утверждения, без новых песочниц и
запусков. Вынести правку нельзя: без основания эти функции либо падают, либо перестают
проверять своё свойство — отказ по состоянию подменяется отказом формы.

## Оценка объёма и деление
Сработавшие сигналы: число файлов зоны — 16 (порог 5): 7 файлов кода и документа, 9
файлов тестов. Критериев 9 (порог 10 не достигнут), `budget_usd` 45 (порог сигнала не
достигнут).

**Обоснование монолита** (материал для решения Оператора). Естественная граница —
«ключи `approve`» против «`zone-release`», но обе части делят четыре из семи файлов
кода и документа: `orchestrator/artel.py` (диспетчер и справка обеих команд),
`orchestrator/config.py` (`ESCALATED_ROLE_STEP_HINT` и `AUTO_STOP_ZONE_WAIT`),
`orchestrator/auto.py` (подсказки `spec_gate` и потолка зоны),
`docs/operator-session.md` (абзацы обоих). Нарезка по частям резала бы эти зоны
поперёк. Внутри каждой части смена разбора и подсказок атомарна: подсказка с
`--no-answer "<основание>"` при старом разборе ведёт к тому, что основание принимается
за sha; новый разбор при старой подсказке ведёт Оператора в отказ. Объём каждого
изменения мал (по образцам `--accept-red` и `ci-rerun`), основная масса — правки
входов существующих тестов по требованию 9.

Бюджет: рамка ТЗ — $45 (семь файлов кода, около 17 правленых функций под мандат, пять
новых тестов; сходная задача 01M8RVD3AT — рамка $55, расход $37,8). Калибровочная
таблица по формальному счёту (9 критериев, 16 файлов зоны) даёт верхний уровень (~$85);
гейт SPEC покажет предупреждение «рамка ниже калибровки». Значение взято из рамки
Оператора: из 16 файлов зоны 9 — тесты с правкой входа в одну-две строки.

## Не входит
- Проверка «значение начинается с `--`» для `--accept-red`, `--fixes-main` и
  `--during-canary` — другой предмет.
- Основание у `pin --to` и у прочих команд Оператора.
- Строки `docs/backlog.md`, `docs/backlog-archive.md`,
  `docs/audits/code-revision-2026-12-02.md` и `docs/codebase-map.md` с упоминанием
  ключей — исторические записи, не подсказки.
- Запись в таблицу каналов ослабления свода ADR — делается коммитом Оператора по
  ответу 3.2.
- Запись основания в двух случаях, где ключ ничего не пишет (требование 5):
  `--no-answer` на эскалации без метки и `--accept-audit-fail` при вердикте не `fail`.
- Долгоживущий тест на основание в отказах `orchestrator/fsm.py` (гейт SPEC при
  `fail`, approve без ANSWER) и в строке выхода `check_zone_waits`
  (`orchestrator/doctor/hung_test_watchdog.py`): их держит только разовая проверка
  AC-9, долгоживущие тесты ищут лишь подстроку ключа. Принято осознанно.
- Только чтение (не менять): `scripts/`, `skills/`, `templates/`, `docs/adr/`,
  `docs/operator-gates.md`, `orchestrator/advance_gates/spec_audit.py`,
  `orchestrator/ci_rerun.py`, `orchestrator/amend.py`, `orchestrator/answer.py`,
  `orchestrator/canary.py`, прочие файлы `orchestrator/` вне зон, `tests/fixtures.py`,
  `tests/sandbox.py`, `tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py`,
  `tests/test_01m5tbbdfs6dwqy6ms263t1kpy_division_epic.py`,
  `tests/test_01m6kwkz8gkzzfabdg8qc9rdjf_spec_gate_note.py`,
  `tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py`,
  `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py`,
  `tests/test_01m5jpehy8hy70r5t5aq0edsh1_zone_dependency_start.py`.
- Полный зелёный набор `tests/` и зелёный CI ветки — её держит пульт (пометка `ci`
  у AC-5–7 опирается на этот же зелёный CI, отдельного критерия на него нет).

## Решения Оператору на гейте SPEC
1. **Отход от буквы ТЗ (требование 9, последний пункт): мандат вместо «Меняемого
   поведения» для `test_gate_stop_names_fail_verdict_and_the_flag`.** ТЗ просит
   оформить смену ожидания разделом «Меняемое поведение». Проверено кодом main, что
   `approve` гейта SPEC такую строку отклонит: нынешнее ожидание — имя
   `spec_audit.ACCEPT_FAIL_FLAG`, а не литерал;
   `guard.method_literal_keys(…, 'AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag')`
   на main даёт только `{'вердикт fail', 'вердикт pass'}`, и
   `guard.behavior_change_refusals` откажет «"было" … нет среди литералов». Пробный
   прогон `guard.assertion_changes` на этой правке (и f-строкой, и литералом) даёт вид
   «ослабление или иная смена» с признаком «иная смена формы утверждения», без пар
   смены ожидания (подтверждено аудитом SPEC опытом). Правку пропускает только мандат
   «Ослабление тестов разрешено» (ADR-0033 А7а). Без согласия Оператора правка этой
   функции остановится на рубеже неослабления; согласие — элемент мандата
   `tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag`
   в строке мандата (п. 2).
2. **Элементы мандата «Ослабление тестов разрешено:»** — поимённо, по функции, без
   элементов-файлов (элемент-файл разрешил бы правку любой функции файла):
   `tests/test_approve_no_answer_units.py::ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag`,
   `tests/test_approve_no_answer_units.py::NoAnswerFlagOnPlainEscalationTest::test_flag_on_escalation_without_marker_writes_no_cleared_record`,
   `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::NoAnswerFlagReturnsTest::test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step`,
   `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::NoAnswerFlagKeepsBaselineTest::test_ac5_flag_does_not_bypass_answer_baseline`,
   `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::NoAnswerFlagOutsideEscalatedTest::test_ac7_no_answer_flag_outside_escalated_is_refused_by_name`,
   `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked`,
   `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve`,
   `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms`,
   `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag`,
   `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_flag_outside_spec_gate_refused_and_no_verdict_passes`,
   `tests/test_zone_lock.py::ZoneLockTest::test_operator_release_after_boundary_lifts_conflict`,
   `tests/test_zone_lock.py::ZoneLockTest::test_release_before_boundary_does_not_lift_a_later_visit`,
   `tests/test_zone_lock.py::ZoneLockTest::test_cmd_zone_release_resolves_prefix`,
   `tests/test_zone_lock.py::ZoneLockTest::test_cmd_zone_release_journals_conscious_risk`,
   `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py::InterruptedWaitStopUnchangedTest::test_ac2_stop_outcome_output_and_journal_unchanged`,
   `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py::InterruptedWaitJournalTest::test_ac1_every_non_release_exit_journals_one_interrupted_record`,
   `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py::StartRefusalAfterExitTest::test_ac7_refusal_holds_after_every_exit_and_release_lets_through`,
   `tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py::test_ac7_released_zone_wait_relaunches_next_poll`,
   `tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag`.
   Правка помощника рубеж неослабления относит к функциям, которые его зовут
   (`orchestrator/advance_gates/test_integrity.py`, поиск вызывающих помощников),
   поэтому помощники названы через вызывающие функции:
   `ZoneWaitSandbox.interrupted_wait` зовут три функции `InterruptedWait…`/
   `StartRefusalAfterExitTest` выше (`test_ac1_…` входит в перечень только как
   вызывающая помощник, сама не правится); `Pult.release_zone` зовёт
   `test_ac7_released_zone_wait_relaunches_next_poll`.
3. **Ширина мандата по функции (О1 аудита).** Мандат на функцию снимает рубеж
   неослабления со всех её утверждений, а не только с названных в требовании 9.
   Механизма уже функции нет; требование 9 запрещает менять прочие утверждения
   словами, и держит это только ревью (ревьюер сверяет диф каждой функции перечня с
   описанием её правки в требовании 9). Это следствие выбора ТЗ — правка
   существующих функций разработчиком.

## Материалы
1. Прогон полного набора с пробной правкой (ТЗ, факт 7; сессия Оператора 04.12.2026,
   временная копия `origin/main` d9933fe6, 12 042 теста): краснеют ровно 15 тестовых
   функций в 7 файлах, все — из перечня требования 9; остальные функции перечня
   правятся, чтобы не перестать проверять своё свойство.
2. Красная фаза AC-4: прямой вызов `zone_lock.cmd_zone_release('T001', None)` на базе
   даёт `TypeError` (аудит SPEC, опыт), а гейт выхода из `tests_writing` засчитывает
   только провал проверки (`orchestrator/advance_gates/tests_writing.py`,
   `_check_failure_kind`; `failure_errors` артели в `targets.yaml` —
   `AssertionError`, `Failed: DID NOT RAISE`). Отсюда первая проверка AC-4 по
   подписи.
3. Пометка `ci` у AC-5–7: `guard.traceability_errors_from_content` принимает её, если
   в тексте критерия есть одно из `guard.CI_MARKER_WORDING_KEYWORDS` («существующ»,
   `tests/`, «зелён», «не ослаб»); исполнена при зелёном CI головы кодовой ветки
   (`orchestrator/fsm_autogate.py`). `manual`/`skip` выключили бы автогейт приёмки.
4. Разработчику (из ТЗ): в справке `orchestrator/artel.py` строку продолжения с
   отступом ровно в два пробела в блоке «Команды:» парсер принимает за новую команду;
   это ловят `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` и
   `tests/test_01m6kwkz8gkzzfabdg8qc9rdjf_spec_gate_note.py`.
5. Разработчику: `_approve_reason_indices` сейчас берёт позицию ключа первым
   вхождением текста (`rest.index`); новые ключи, добавленные туда тем же приёмом,
   ломают AC-1, случаи 3–4.
6. Образцы: `--accept-red` (диспетчер `orchestrator/artel.py`, запись
   `основание: <текст>` в `orchestrator/fsm.py`), `ci-rerun --reason`
   (`_reason_arg`, `orchestrator/ci_rerun.py`), отказ значения на `--` у `--note` и
   `kill --reason`.
