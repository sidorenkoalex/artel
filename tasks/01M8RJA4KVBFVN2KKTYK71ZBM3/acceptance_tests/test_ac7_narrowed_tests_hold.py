"""AC-7: правленые требованием 5 тесты держат свои свойства, тесты, которые
исполняли удалённые проверки, зелёные без правок.

Группа: разовый
Зелёный с рождения: до правок требования 5 те же тесты уже зелёные и уже краснеют от трёх мутаций (сверка с инвариантом лишь добавочная), а файлы тестов-исполняемых ветка не трогает; планка держит, что сужение и удаление этого не сломали.

Прогон — дочерний `python3 -m pytest` в рабочей копии кода (помощник
`_run.py`, предел времени, своя группа процессов). Мутации — подмена
функции кода в дочернем процессе до сбора тестов: ни рабочая копия, ни
репозиторий не меняются. Пути «без правок» — `changed_paths()` помощника
пульта (дифф задачи от базы сравнения).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import changed_paths  # noqa: E402
from _run import run_pytest, run_python  # noqa: E402

pytestmark = pytest.mark.size("large")

# Эскалация (один вопрос на AC-1…AC-5, AC-8): SPEC, требование 9, велит
# проверять их в долгоживущих файлах на закрытых `_test_form_diff_gate` и
# `_cmd_approve_merge_gate` (AC-8 — ещё и с подменой закрытых шагов тела
# гейта), а правило долгоживущих файлов (scripts/guard.py::
# long_lived_sign_hits, признаки «закрытый атрибут» и «patch закрытого») это
# запрещает. Черновик tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py
# берёт эти имена строкой (`getattr(fsm_merge_gate, CHECK)`,
# `mock.patch.object(fsm_merge_gate, name, …)` с именем из константы) — guard
# статически это не видит; провалидирован стабом (12 зелёных, перевёрнутый
# порядок гейтов — 4 красных). AC-6 и AC-7, AC-9 от вопроса не зависят.
# Варианты: (А, дефолт) принять обращение по имени-строке как есть;
# (Б) перенести эти тесты в планку `acceptance_tests/` группой «разовый»;
# (В) сделать поверхность публичной (имя без подчёркивания) правкой SPEC.
# AC-1: escalate — SPEC треб. 9 (долгоживущий файл на закрытой _test_form_diff_gate) против запрета закрытых имён guard long_lived_sign_hits: принять обращение getattr по имени-строке (А, дефолт), перенести в разовую планку (Б) или открыть имя правкой SPEC (В)?
# AC-2: escalate — тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле)
# AC-3: escalate — тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле)
# AC-4: escalate — тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле)
# AC-5: escalate — тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле)
# AC-8: escalate — тот же вопрос, что AC-1, плюс вызов закрытого _cmd_approve_merge_gate с t={"branch": …} и подмена закрытых шагов тела гейта до новой проверки и _ensure_branch_head_published

NETWORK = "tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py"
KILL = "tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py"
AC6 = f"{NETWORK}::NetworkAddressRuleTest::test_ac6_guard_and_invariant_agree"
AC7 = f"{NETWORK}::NetworkAddressRuleTest::test_ac7_guard_sees_dns_address"
AC16 = f"{KILL}::KillDispatchReasonTest::test_ac16_reason_kwarg_only_with_the_flag"

# Тесты, которые исполняли удалённые проверки (перечень AC-7).
PRESERVED = [
    "tests/test_suite_run_deferred_journal.py::DeferredJournalTest",
    "tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_journal.py::DeliveryLimitTest",
    "tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_command.py::DeferredJournalTest"
    "::test_ac10_unwritable_db_defers_and_delivery_writes_once",
    "tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py::SentryTest"
    "::test_ac9_transition_guard_calls_equal_preflight_and_not_checked",
    "tests/test_kill_live_cycle_refusal.py::KillDispatchYesFlagTest",
    "tests/test_suite_lock.py::WaitAcquireTest"
    "::test_wait_reports_holder_once_per_holder_and_gives_up_at_limit",
]

# Мутация «guard сравнивает хост префиксом»: исключённый хост пропускается,
# если адрес лишь начинается с него.
PREFIX_MUTATION = """
from scripts import guard

def hits(name, text):
    out = []
    for match in guard.NETWORK_ADDRESS_RE.finditer(text):
        url = match.group(0)
        host = guard.network_address_host(url)
        if any(host.startswith(h) for h in guard.NETWORK_EXEMPT_HOSTS):
            continue
        if (name, host) in guard.NETWORK_ADDRESS_EXCEPTIONS:
            continue
        out.append((text.count("\\n", 0, match.start()) + 1, url))
    return out

guard.network_address_hits = hits
"""

# Мутация «правило guard на тексте с DNS-адресом отдаёт пусто».
EMPTY_MUTATION = """
from scripts import guard
guard.network_address_hits = lambda name, text: []
"""

# Мутация «диспетчер kill передаёт reason=None всегда».
KILL_MUTATION = """
from orchestrator import artel, cleanup

def kill(rest):
    reason = rest[rest.index("--reason") + 1] if "--reason" in rest else None
    cleanup.cmd_kill(rest[0], confirmed="--yes" in rest[1:], reason=reason)

artel._cmd_kill = kill
"""

# `sys.argv` — как у прогона одного узла: сторож роли корневого conftest.py
# судит о полном прогоне по позиционным аргументам командной строки.
RUN_UNDER_MUTATION = """
import sys
import pytest
{mutation}
args = [{node!r}, "-q", "-p", "no:cacheprovider"]
sys.argv = ["pytest", *args]
sys.exit(pytest.main(args))
"""


@pytest.mark.parametrize("node", [NETWORK, AC16])
def test_ac7_edited_tests_green(node):
    """Сужённые тесты зелёные.

    Сценарий: дочерний pytest на файле правил сетевых адресов целиком и на
    сужённом методе диспетчера `kill`; код выхода 0.

    Ловит мутацию: сужение оставило обращение к снятому помощнику
    `invariant_catches` или к модулю `tests/test_invariants.py` — файл
    падает на сборе или на `NameError`; из `test_ac16` удалена и проверка
    диспетчера, а не только прогон чужих тестов, — сломанный остаток
    красен.
    """
    code, out = run_pytest(node)
    assert code == 0, f"{node}: код {code}\n{out[-4000:]}"


@pytest.mark.parametrize("node, mutation", [
    (AC6, PREFIX_MUTATION),
    (AC7, EMPTY_MUTATION),
    (AC16, KILL_MUTATION),
], ids=["host-prefix", "dns-empty", "kill-reason-none"])
def test_ac7_mutation_turns_narrowed_test_red(node, mutation):
    """Каждая из трёх мутаций AC-7 делает свой сужённый тест красным.

    Сценарий: дочерний процесс подменяет функцию кода (`guard.
    network_address_hits` — префиксное сравнение хоста или пустой ответ;
    `artel._cmd_kill` — всегда `reason=None`) и гоняет один метод; pytest
    обязан вернуть код 1 — тест собран и упал (не 0 и не ошибка сбора).

    Ловит мутацию: при сужении `test_ac6_guard_and_invariant_agree` или
    `test_ac7_guard_sees_dns_address` из таблицы выпала половина guard (а
    не инварианта) — подменённое правило guard больше ничем не ловится; из
    `test_ac16_reason_kwarg_only_with_the_flag` вместе с прогоном
    `KillDispatchYesFlagTest` удалена сверка вызовов `cmd_kill` без флага —
    мутация `reason=None` проходит зелёной.
    """
    code, out = run_python(["-c", RUN_UNDER_MUTATION.format(
        mutation=mutation, node=node)])
    assert code == 1, f"{node} под мутацией: код {code}\n{out[-4000:]}"


@pytest.mark.parametrize("node", PRESERVED)
def test_ac7_preserved_tests_green_without_edits(node):
    """Тест, который исполняли удалённые проверки, зелёный, а его файл ветка не правила.

    Сценарий: файл узла не входит в `changed_paths()` (дифф задачи от базы
    сравнения), дочерний pytest на узле возвращает 0.

    Ловит мутацию: разработчик, снимая дублирующий прогон, «поправил» сам
    исполнявшийся тест (сузил или переименовал метод) — файл в диффе
    задачи, либо узел не собирается и pytest возвращает 4/5.
    """
    rel = node.split("::", 1)[0]
    assert rel not in changed_paths(), f"{rel} правлен веткой задачи"
    code, out = run_pytest(node)
    assert code == 0, f"{node}: код {code}\n{out[-4000:]}"
