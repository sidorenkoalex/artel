---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: основание обязательно для --accept-audit-fail, --no-answer и zone-release

# Основание обязательно для `approve --accept-audit-fail`, `approve --no-answer` и `zone-release`: без текста причины отказ, текст причины пишется в журнал задачи

## Факты

Код прочитан в `origin/main` (d9933fe6). По `orchestrator/` и `tests/` он совпадает с пином, поэтому номера строк одни и те же.

1. **Как ключи `approve` разбираются сейчас.**
   - Диспетчер передаёт в `fsm.cmd_approve` оба ключа как логические значения: `orchestrator/artel.py:2808` `no_answer=_approve_no_answer_arg(rest)` и `orchestrator/artel.py:2809` `accept_audit_fail=_approve_accept_audit_fail_arg(rest)`.
   - Обе функции (`orchestrator/artel.py:2296`, `orchestrator/artel.py:2304`) зовут `_approve_bool_flag` (`orchestrator/artel.py:2311`). Она отвечает «да», если текст ключа стоит после `<id>` и при этом не является значением другого ключа. Значение у самих ключей не читается.
   - Константы ключей: `orchestrator/fsm.py:108` `NO_ANSWER_FLAG = "--no-answer"` и `orchestrator/advance_gates/spec_audit.py:28` `ACCEPT_FAIL_FLAG = "--accept-audit-fail"`. В `artel.py` они продублированы как `NO_ANSWER_FLAG` и `ACCEPT_AUDIT_FAIL_FLAG` (`orchestrator/artel.py:2280-2281`).
   - Позиционный sha находит `_approve_sha_arg` (`orchestrator/artel.py:2319`): берёт первый аргумент после `<id>`, кроме значений ключей с основанием (`_approve_reason_indices`, `orchestrator/artel.py:2284`, сейчас это `--accept-red`, `--fixes-main`, `--during-canary`, `--note`) и кроме самих ключей без значения (`orchestrator/artel.py:2329`). Отсюда следствие: если сегодня написать `approve <id> --no-answer "текст"`, «текст» будет разобран как sha.
2. **Что сейчас пишется в журнал.**
   - `--no-answer`: отказ без ключа — `orchestrator/fsm.py:1869-1876`. При ключе пишется запись Оператора `ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION` («эскалация снята без ответа», `orchestrator/fsm.py:123`); её текст — только текст эскалации, `orchestrator/fsm.py:1878-1879`. Запись появляется лишь при эскалации с меткой «нужен шаг роли» (`unanswered_role_step_escalation`, `orchestrator/fsm.py:1867`). На эскалации без метки ключ ничего не пишет: это закреплено тестом `tests/test_approve_no_answer_units.py:81-96`. Вне `escalated` ключ получает отказ (`orchestrator/fsm.py:1944-1946`).
   - `--accept-audit-fail`: отказ без ключа при последнем вердикте аудита `fail` — `orchestrator/fsm.py:1455-1460`. Принятие пишет запись `spec_audit.ACCEPTED_FAIL_ACTION` («аудит SPEC: вердикт fail принят Оператором», `orchestrator/advance_gates/spec_audit.py:37`) с текстом `approve --accept-audit-fail` (`orchestrator/fsm.py:1563-1567`). Пишет её только тот approve, который действительно уводит задачу с гейта. Вне `spec_gate` ключ получает отказ (`orchestrator/fsm.py:1950-1954`).
   - Основание текстом причины сейчас не пишет ни один из этих ключей.
3. **`zone-release` сейчас.**
   - Диспетчер: `orchestrator/artel.py:2914` `zone_lock.cmd_zone_release(rest[0])`. Прочие аргументы не читаются.
   - Сама команда — `orchestrator/zone_lock.py:729`. Она находит полный id по префиксу и пишет запись `RELEASE_ACTION` («ждёт зоны — снято Оператором (осознанный риск)», `orchestrator/zone_lock.py:142`) от актора `operator` с постоянным текстом (`orchestrator/zone_lock.py:743-746`). Lease, то есть захват задачи одной сессией, она не берёт, поэтому работает при живом цикле (`docs/operator-session.md:321-324`).
   - Запись читают по действию, а не по тексту: `orchestrator/zone_lock.py:211`, `orchestrator/zone_lock.py:447`, `orchestrator/answer.py:363`.
4. **Сам пульт `zone-release` не вызывает.** Единственный вызов `cmd_zone_release` в `orchestrator/` и `scripts/` — диспетчер (`orchestrator/artel.py:2914`). `auto` и `doctor` команду только упоминают в подсказках (факт 6); в `orchestrator/canary.py` её нет. Ключи `--no-answer` и `--accept-audit-fail` тоже передаёт в `fsm.cmd_approve` только диспетчер (`orchestrator/artel.py:2803-2813`).
5. **Как основание устроено у других ключей.** Новый приём не вводится: берутся два готовых.
   - **Ключ `approve` со значением.** Так устроены `--accept-red "<основание>"` (`orchestrator/artel.py:2199-2215`), `--fixes-main` (`orchestrator/artel.py:2221-2234`) и `--during-canary` (`orchestrator/artel.py:2240-2252`). Ключ без значения или с пустым либо пробельным значением получает отказ через `sys.exit` ещё в диспетчере, до lease и журнала. Текст отказа: «`<ключ>` требует основание следующим аргументом: artel.py approve <id> `<ключ>` "<основание>"». В журнал основание попадает строкой `основание: <текст>`, образец — `orchestrator/fsm.py:1703-1706`. В `fsm` основание передаётся параметром `str | None`.
   - **Отдельная команда задачи.** Так устроены `ci-rerun <id> --reason "<основание>"` (`orchestrator/artel.py:2904`) и `amend-tests`. Значение берёт `_reason_arg` (`orchestrator/artel.py:2179`), а пустое основание отклоняет сама команда: `orchestrator/ci_rerun.py:136-140` и `orchestrator/amend.py:1223-1226`. Подпись команды — `cmd_ci_rerun(task_id: str, reason: str | None, …)` (`orchestrator/ci_rerun.py:44`).
   - **Значение, начинающееся с `--`, получает отказ** у `--note` (`orchestrator/artel.py:2358`) и у `kill --reason` (`orchestrator/artel.py:2262`).
   - У `pin --to` основания нет (`orchestrator/artel.py:2428`).
6. **Подсказки и справка, где эти ключи предлагаются без основания:**
   - `orchestrator/fsm.py:1456-1458` — отказ гейта SPEC: «`artel.py approve <id> --accept-audit-fail`»;
   - `orchestrator/auto.py:605-608` — подсказка остановки `auto` на `spec_gate` при вердикте `fail`;
   - `orchestrator/fsm.py:1870-1873` — отказ approve без ANSWER: «`artel.py approve <id> --no-answer`»;
   - `orchestrator/config.py:1093-1096` `ESCALATED_ROLE_STEP_HINT` — используется в `AUTO_STOP_ESCALATED_ROLE_STEP` (`orchestrator/config.py:1097-1100`, `orchestrator/auto.py:596`) и в `orchestrator/auto.py:929`;
   - `orchestrator/config.py:1123-1126` `AUTO_STOP_ZONE_WAIT` («`artel.py zone-release {id}`»), используется в `orchestrator/auto.py:1042`;
   - `orchestrator/auto.py:214-217` — подсказка `auto`, когда исчерпан потолок ожидания зоны;
   - `orchestrator/doctor/hung_test_watchdog.py:333` — `check_zone_waits` (строка 283) печатает выход «`zone-release <id>`» при взаимной блокировке;
   - справка `orchestrator/artel.py:36-39`, `:188-189`, `:236`, `:469-471`, `:530`, `:561-569`;
   - `docs/operator-session.md:258` и `docs/operator-session.md:321`.

   Не подсказки, а пояснения в коде: `orchestrator/fsm.py:978-985`, `orchestrator/zone_lock.py:729-741`. Комментарии `orchestrator/config.py:1157` и `orchestrator/auto.py:1484` ключ не предлагают.

   В `skills/`, `templates/`, `docs/operator-gates.md` и `docs/adr/` ни один из трёх ключей не встречается: проверено поиском по `origin/main`.
7. **Существующие тесты, которые утверждают нынешнее поведение.** Перечень с функциями и строками — в требовании 9. Проверено поиском по `tests/` имён ключей, констант, имён функций, текстов записей и подсказок и прогоном полного набора с пробной правкой (`skills/spec-authoring.md`, правило о новом отказе в общем пути; сессия, 04.12.2026, временная копия `origin/main` d9933fe6, 12 042 теста, исключён только тест с живым вызовом CLI роли): краснеют ровно 15 тестовых функций в 7 файлах, все — из перечня требования 9; на чистой копии те же файлы зелёные. Функции перечня, которые прогон не покраснил (`test_ac20_flag_outside_spec_gate_refused_and_no_verdict_passes`, оба `test_ac8_…` файла `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py`, `test_gate_stop_names_fail_verdict_and_the_flag`), правятся по иной причине: без правки они молча перестают проверять своё свойство либо проверка становится строже.

## Требуется

1. `approve <id> [sha] --accept-audit-fail "<основание>"`: ключ принимает основание следующим аргументом, той же формой, что `--accept-red`. Отказ получают такие случаи:
   - ключ стоит последним;
   - значение пустое или из одних пробелов;
   - значение начинается с `--`.

   Отказ происходит до любого действия: lease не берётся, журнал не пишется, состояние прежнее. Текст отказа называет ключ и синтаксис `artel.py approve <id> --accept-audit-fail "<основание>"`.
2. `approve <id> [sha] --no-answer "<основание>"` — то же правило, что в требовании 1. Синтаксис в отказе: `artel.py approve <id> --no-answer "<основание>"`.
3. Разбор остальных аргументов `approve` не меняется:
   - основание этих двух ключей не принимается ни за sha, ни за другой ключ;
   - sha разбирается одинаково, стоит ли он до ключа или после пары «ключ и основание»;
   - текст ключа, который оказался значением другого ключа (например, `--accept-red --no-answer`, `--note --no-answer`), ключом не считается — как сейчас.

   Закрытые имена `_approve_no_answer_arg`, `_approve_accept_audit_fail_arg` и `_approve_sha_arg` сохраняются. Первые две возвращают основание либо `None`. `_approve_bool_flag` сохраняется для `--as-epic` (`orchestrator/artel.py:2343`); позиции новых пар «ключ и основание» попадают в `_approve_reason_indices` и действуют на разбор всех ключей.
4. `fsm.cmd_approve` принимает основание через прежние параметры, меняется только их тип: `no_answer: str | None = None`, `accept_audit_fail: str | None = None`. Проверки «допустим только в состоянии …» остаются прежними. Форму основания (пустое, пробельное, начинается с `--`) проверяет только диспетчер; `fsm` проверяет лишь истинность значения и не зовёт у него строковых методов — прямой вызов `fsm.cmd_approve(…, accept_audit_fail=True)` в `tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py:564` остаётся рабочим.
5. Основание пишется в журнал в тех же местах, что и сейчас, и только там:
   - запись `ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION` содержит, как и раньше, текст эскалации и дополнительно строку `основание: <текст>`;
   - запись `spec_audit.ACCEPTED_FAIL_ACTION` содержит строку `основание: <текст>`.

   Названия записей, актор `operator`, условия появления записей и переходы состояний не меняются. Ключ `--no-answer` на эскалации без метки «нужен шаг роли» по-прежнему ничего не пишет (факт 2); ключ `--accept-audit-fail` при вердикте аудита не `fail` тоже ничего не пишет (`orchestrator/fsm.py:1563`). В этих двух случаях основание обязательно, но в журнал не попадает (см. «Не входит»).
6. `zone-release <id> --reason "<основание>"`: значение берёт `_reason_arg`, той же формой, что у `ci-rerun`. Подпись команды: `zone_lock.cmd_zone_release(task_id: str, reason: str | None) -> None`.
   - Отказ сама команда даёт в трёх случаях: основания нет (`None`), оно пустое или пробельное, оно начинается с `--`. Исключение: `zone-release <id> --reason` с ключом последним отказывает ещё в диспетчере текстом `_reason_arg` («--reason требует основание следующим аргументом.», `orchestrator/artel.py:2190`–`orchestrator/artel.py:2191`) — этот текст допустим, синтаксиса команды в нём не требуется.
   - При отказе: `sys.exit` с текстом, где названы `--reason` и синтаксис `artel.py zone-release <id> --reason "<основание>"`; записи в журнале нет; ожидание зоны не снимается.
   - При основании пишется прежняя запись `RELEASE_ACTION` от актора `operator`. Её текст сохраняет слова «осознанный риск» и дополнен строкой `основание: <текст>`.
   - Lease команда по-прежнему не берёт.
7. Все подсказки и справка из факта 6 предлагают эти ключи только вместе с основанием, в точном виде `--accept-audit-fail "<основание>"`, `--no-answer "<основание>"`, `zone-release <id> --reason "<основание>"`. В `check_zone_waits` вид прежний, без префикса `artel.py`: `zone-release <id> --reason "<основание>"`.

   `docs/operator-session.md:258` и `:321` называют основание и говорят, что оно видно в журнале. Абзац о `--no-answer` по-прежнему упоминает журнал: на это опирается `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py:709-721`.
8. Не меняются: `--accept-red`, `--fixes-main`, `--during-canary`, `--note`, `--as-epic`, `--fresh-suite` и их тексты; `ci-rerun`, `kill`, `amend-tests`; `RELEASE_ACTION` и все, кто его читает (факт 3); остальные пути `approve`.
9. Существующие тесты правятся только так, как описано ниже, и только по мандату Оператора на гейте SPEC (ADR-0033, А7а: смена вида утверждения или правка помощника класса). Правит разработчик, автор тестов эти функции не трогает. Сценарии, песочницы, помощники, кроме названных, имена функций и строки «Ловит мутацию» не меняются. Литерал основания — постоянная строка.
   - **`tests/test_approve_no_answer_units.py`:**
     - `ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag` — строка 30: в обоих списках после ключа ставится основание; утверждение «ключ поднят» становится утверждением «значение равно основанию»;
     - `NoAnswerFlagOnPlainEscalationTest::test_flag_on_escalation_without_marker_writes_no_cleared_record` — строка 92: в вызов добавляется основание.
   - **`tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py`:**
     - `NoAnswerFlagReturnsTest::test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step` — строка 455: основание добавляется в вызов; к утверждению строк 459-464 добавляется требование, чтобы та же запись несла `основание: <литерал>`;
     - `NoAnswerFlagKeepsBaselineTest::test_ac5_flag_does_not_bypass_answer_baseline` — строка 501: в вариант ключа добавляется основание;
     - `NoAnswerFlagOutsideEscalatedTest::test_ac7_no_answer_flag_outside_escalated_is_refused_by_name` — строка 580: добавляется основание. Иначе тест проверял бы отказ формы вместо отказа по состоянию.
     - `test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked` и `test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve` — к проверке подсказки `escalated` добавляется наличие `--no-answer "<основание>"` (сейчас проверка `NO_ANSWER_FLAG in hint or ANSWER_COMMAND.search(hint)` проходит и без ключа);
   - **`tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py`:**
     - `AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms` — строки 1598, 1602, 1604: основание после `FLAG`; к утверждению строк 1607-1608 добавляется: основание стоит в той же записи журнала, что «аудит SPEC: вердикт fail принят Оператором»;
     - `AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag` — строки 1636, 1640, 1642 и 1645-1646, так же;
     - `AcceptAuditFailTest::test_ac20_flag_outside_spec_gate_refused_and_no_verdict_passes` — строка 1666: основание после `FLAG`, чтобы по-прежнему проверялся отказ по состоянию.
   - **`tests/test_zone_lock.py`, класс `ZoneLockTest`:**
     - `test_operator_release_after_boundary_lifts_conflict` (строка 312), `test_release_before_boundary_does_not_lift_a_later_visit` (строка 325), `test_cmd_zone_release_resolves_prefix` (строка 353) — в вызов добавляется основание;
     - `test_cmd_zone_release_journals_conscious_risk` — строка 341: основание в вызове и утверждение `основание: <литерал>` в тексте записи.
   - **`tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py`:**
     - помощник `ZoneWaitSandbox.interrupted_wait`, строки 267-270: ожидаемая подсказка потолка — `zone-release {task_id} --reason "<основание>", затем …`; помощник использует `InterruptedWaitStopUnchangedTest::test_ac2_stop_outcome_output_and_journal_unchanged`;
     - `StartRefusalAfterExitTest::test_ac7_refusal_holds_after_every_exit_and_release_lets_through` — строка 594: в вызов `cmd_zone_release` добавляется основание.
   - **`tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py`:** помощник `Pult.release_zone`, строка 694 — `self.ok("zone-release", task, "--reason", <литерал>)`; используется `test_ac7_released_zone_wait_relaunches_next_poll`, вариант `"zone-release"`.
   - **`tests/test_spec_audit_gate.py`:** `AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag`, строка 51 — ожидаемое значение меняется на `f'{spec_audit.ACCEPT_FAIL_FLAG} "<основание>"'`, вид утверждения тот же (раздел SPEC «Меняемое поведение»). Строка 56 остаётся без изменений.
10. Прочие существующие тесты не меняются (см. «Только чтение»).

## Критерии приёмки

Новые тесты кладутся в файлы тестов модулей (ADR-0033 п.7), входы — литералы (А5). В файлах pytest `parametrize` не используется: случаи идут литеральным списком в одной функции, и первым стоит случай, на котором база неверна. В `tests/test_zone_lock.py` пишется в его стиле unittest. Настоящая база пульта, настоящие записи проектов и сеть не используются.

- **AC-1.** Поверхность — диспетчер `artel.main`, новая функция в `tests/test_artel.py`. Фикстура `tmp_root`, `fsm.cmd_approve` заменён записью вызова, как в образце `record_calls` того же файла.

  Случаи по порядку (случай «`--no-answer` с основанием» держит правленый `test_sha_is_kept_next_to_no_answer_flag`, требование 9):
  1. `approve T001 <H> --accept-audit-fail "основание два"` → sha `H`, `accept_audit_fail == "основание два"`.
  2. `approve T001 --accept-audit-fail "основание два" <H>` → sha `H`.

  Ловит мутацию: основание не прочитано (передаётся `True`); основание принято за sha; sha после пары «ключ и основание» потерян. Случай «текст ключа как значение `--accept-red`» уже держит `ApproveArgsTest::test_reason_text_equal_to_flag_is_not_the_flag` (строки 42-44) — без изменений.
- **AC-2.** Та же поверхность и файл, новая функция. Случаи для каждого из двух ключей:
  - ключ стоит последним;
  - ключ и `""`;
  - ключ и `"   "`;
  - ключ и `"--fresh-suite"` (случай на границе).

  В каждом случае `SystemExit`, текст называет ключ и `"<основание>"`, запись вызова пуста. Первый случай — `approve T001 --no-answer`: на базе вызов проходит с `True`.

  Ловит мутацию: проверка `is None` вместо `strip()`; пробельное основание принято; значение, начинающееся с `--`, взято за основание; отказ стоит после вызова `fsm.cmd_approve`.
- **AC-3.** Поверхность — диспетчер `artel.main`, новая функция в `tests/test_artel.py`. `zone_lock.cmd_zone_release` заменён записью вызова.
  - `zone-release T001 --reason "основание три"` → вызов `("T001", "основание три")`; на базе вызов с одним аргументом.
  - `zone-release T001` → вызов `("T001", None)`.

  Ловит мутацию: диспетчер не передаёт основание; берёт его позиционно, а не по ключу `--reason`.
- **AC-4.** Поверхность — `zone_lock.cmd_zone_release`, новый метод `ZoneLockTest` в `tests/test_zone_lock.py`. Подготовка — как в `test_operator_release_after_boundary_lifts_conflict`: своя зона `a/b`, другая задача в `in_dev` на `a/b`, запись `state -> in_dev`.

  Случаи по порядку:
  - основание `None` — первым, на базе вызов с `None` снимает ожидание;
  - `""`;
  - `"  "`;
  - `"--x"` (случай на границе).

  В каждом случае `SystemExit`, текст называет `--reason`, число записей журнала задачи прежнее, `blocking_conflict` по-прежнему не `None`.

  Ловит мутацию: отказ только при `None`; запись `RELEASE_ACTION` пишется до проверки основания; проверка в диспетчере, а не в команде.
- **AC-5.** Правленая функция `test_cmd_zone_release_journals_conscious_risk` (требование 9): запись `RELEASE_ACTION` от `operator` содержит «риск» и `основание: <литерал>`.

  Ловит мутацию: основание не пишется в журнал; основание заменяет прежний текст, и слово «риск» пропадает.
- **AC-6.** Правленая функция `test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step` (требование 9): запись Оператора несёт и текст эскалации, и `основание: <литерал>`.

  Ловит мутацию: основание не пишется; основание вытесняет текст эскалации.
- **AC-7.** Правленые функции `test_ac20_fail_verdict_needs_flag_in_both_forms` и `test_ac20_fail_verdict_short_form_needs_flag` (требование 9): после approve с основанием задача ушла с гейта, а запись о принятии `fail` несёт основание. Во второй форме чужой sha даёт отказ «не совпадает».

  Ловит мутацию: основание не пишется; при форме с sha основание принято за sha.
- **AC-8.** Поверхность — постоянные значения `orchestrator/config.py`, новая функция в новом файле тестов модуля `tests/test_config.py` (pytest, без фикстуры). Проверяется:
  - `config.AUTO_STOP_ZONE_WAIT[1].format(id="T001")` содержит `artel.py zone-release T001 --reason "<основание>"` (эту подсказку сейчас не держит ни один тест).

  На базе падает. Подсказку `escalated` держат правленые по требованию 9 функции `test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked` и `test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve`, подсказку `spec_gate` — правленый `test_gate_stop_names_fail_verdict_and_the_flag`.

  Ловит мутацию: подсказка ожидания зоны предлагает команду без основания.
- **AC-9.** Разовая проверка в документах задачи. Поиск `--no-answer`, `--accept-audit-fail`, `zone-release `, `NO_ANSWER_FLAG` и `ACCEPT_FAIL_FLAG` по `orchestrator/` и `docs/operator-session.md` в ветке задачи, плюс сверка по списку каждого места факта 6 (в `orchestrator/fsm.py:1458`, `orchestrator/auto.py:608`, `orchestrator/fsm.py:1873` ключ собран из константы, литерала нет). Каждое вхождение, где ключ предлагается к вводу (факт 6), содержит основание в виде требования 7. Перечень вхождений с вердиктом прикладывается.

  Ловит мутацию: пропущена подсказка в `fsm.py`, `auto.py` (потолок ожидания), `doctor/hung_test_watchdog.py`, справке или `docs/operator-session.md`.

**Предел сценариев (А2).** По определению А2 сценарий — функция, которая берёт фикстуру либо наследует песочницу. Новые сценарии: AC-1, AC-2, AC-3 (фикстура `tmp_root`) и AC-4 (метод `TaskSeededTmpRootTest`) — четыре; AC-8 — малый тест без фикстуры. Правленых по требованию 9 функций в песочницах больше двух. SPEC несёт строку с обоснованием превышения: новые сценарии — разбор аргументов и отказ команды без внешних процессов, дешёвые; правленые — существующие функции с изменённым входом.

Обоснование для строки SPEC: правка сводится к основанию во входе и одной строке утверждения в существующих функциях, без новых песочниц и запусков. Вынести её нельзя: без основания эти функции либо падают, либо перестают проверять своё свойство — отказ по состоянию подменяется отказом формы.

Зоны: `orchestrator/artel.py`, `orchestrator/fsm.py`, `orchestrator/zone_lock.py`, `orchestrator/config.py`, `orchestrator/auto.py`, `orchestrator/doctor/hung_test_watchdog.py`, `docs/operator-session.md`, `tests/test_artel.py`, `tests/test_zone_lock.py`, `tests/test_config.py` (новый файл тестов модуля), `tests/test_approve_no_answer_units.py`, `tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py`, `tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py`, `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py`, `tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py`, `tests/test_spec_audit_gate.py`.

Только чтение (не менять): `orchestrator/`, `scripts/`, `skills/`, `templates/`, `docs/adr/`, `docs/operator-gates.md` (места поиска; правятся только файлы из «Зоны»), `orchestrator/advance_gates/spec_audit.py`, `orchestrator/ci_rerun.py`, `orchestrator/amend.py`, `orchestrator/answer.py`, `orchestrator/canary.py`, `tests/fixtures.py`, `tests/sandbox.py`, `tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py`, `tests/test_01m5tbbdfs6dwqy6ms263t1kpy_division_epic.py`, `tests/test_01m6kwkz8gkzzfabdg8qc9rdjf_spec_gate_note.py`, `tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py`, `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py`, `tests/test_01m5jpehy8hy70r5t5aq0edsh1_zone_dependency_start.py`, `docs/adr/0033-test-suite-rules.md`.

Не входит:
- Проверка «значение начинается с `--`» для `--accept-red`, `--fixes-main` и `--during-canary` — другой предмет.
- Основание у `pin --to` и у прочих команд Оператора.
- Строки `docs/backlog.md`, `docs/backlog-archive.md`, `docs/audits/code-revision-2026-12-02.md` и `docs/codebase-map.md` с упоминанием ключей — исторические записи, не подсказки.
- Запись в таблицу каналов ослабления свода ADR — делается коммитом Оператора по ответу 3.2.
- Запись основания в двух случаях, где ключ ничего не пишет (требование 5): `--no-answer` на эскалации без метки и `--accept-audit-fail` при вердикте не `fail`.
- Долгоживущий тест на основание в отказах `orchestrator/fsm.py:1456`–`1458`, `orchestrator/fsm.py:1870`–`1873` и в строке `orchestrator/doctor/hung_test_watchdog.py:333`: их держит только разовая проверка AC-9, долгоживущие тесты ищут лишь подстроку ключа. Принято осознанно; SPEC записывает это.

Разработчику: в справке `orchestrator/artel.py` строка продолжения с отступом ровно в два пробела в блоке «Команды:» принимается за новую команду — это ловят `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` и `tests/test_01m6kwkz8gkzzfabdg8qc9rdjf_spec_gate_note.py`.

Приоритет: 3 — три способа снять гейт, сверку или блокировку сейчас не оставляют в журнале причины; случая вреда нет, правка короткая и делается по готовым образцам `--accept-red` и `ci-rerun`.

Рамка: $45 (семь файлов кода, около 17 правленых функций под мандат, пять новых тестов; сходная 01M8RVD3AT — рамка $55, расход $37,8).
