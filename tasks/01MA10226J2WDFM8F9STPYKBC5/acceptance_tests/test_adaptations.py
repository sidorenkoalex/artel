"""Факты адаптации прежних методов: дифф, реальное исполнение и чувствительность.

Группа: разовый
Красен до реализации: методы прежние, адаптации в диффе нет; assert изменения тела метода падает.
"""
import ast
import sys
from pathlib import Path
from unittest import mock

from orchestrator import config, plan_route, yamlmini
from scripts import guard
from tests.test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow import FULL_RE, SHORT_RE

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _adaptations import (CATEGORY, FLOW, GATE, PROTECTED, RETURN, bypass_zone_refusal,
                          execute, hide_signal, unchanged_neighbors)



def test_ac15_protected_adaptation_keeps_both_guarantees():
    """Два разных защищённых пути проверяют ранний отказ и настоящий полный бриф.

    Ловит мутацию: метод проверяет только ранний отказ или любой сигнал;
    удаление конкретного пути из журнала обязано покрасить сам прежний метод.
    """
    node = unchanged_neighbors(FLOW, "SignalDepthTest", PROTECTED)
    calls = [n.func.attr for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
    assert "assert_depth" in calls
    assert any(name in calls for name in ("choice", "sample", "choices", "randrange", "randint")), "случайный выбор защищённого пути утрачен"
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    for path in ("skills/spec-authoring.md", "templates/SPEC.md"):
        # Перечень содержит один различающий путь: любой способ случайного
        # выбора обязан взять именно его. Остальные сигналы не добавляются.
        with mock.patch.object(config, "PROTECTED_PATHS", (path,)):
            result, evidence = execute(FLOW, "SignalDepthTest", PROTECTED)
            assert result.wasSuccessful(), result.failures
            refused = [e for e in evidence["advance"] if path in guard.zone_items(
                (yamlmini.frontmatter(e["text"] or "") or {}).get("zones"))]
            assert refused
            assert all(e["before"]["state"] == e["after"]["state"] == "spec_writing" and e["entries"] == 0 and e["prompts"] == 0 for e in refused)
            full = [e for e in evidence["depth"] if path in e[4]]
            assert full and all(e[1] and FULL_RE.search(e[5]) and not SHORT_RE.search(e[5]) for e in full)
            # Метод обязан сам держать обе гарантии, не только исполнять код.
            broken, _ = execute(FLOW, "SignalDepthTest", PROTECTED, mutation=bypass_zone_refusal)
            assert broken.failures, "ранний отказ не утверждается методом"
            hidden, _ = execute(FLOW, "SignalDepthTest", PROTECTED, mutation=hide_signal(path))
            assert hidden.failures, "конкретный путь не утверждается методом"


def test_ac16_gates_are_guaranteed_and_allowed_category_still_enters():
    """Один метод обязательно исполняет защищённый и разрешённый пути гейтов.

    Ловит мутацию: gates.yaml проверяется только при удачном зерне либо
    категория запрещена целиком; события двух путей отсутствуют или неверны.
    """
    node = unchanged_neighbors(FLOW, "SignalDepthTest", CATEGORY)
    assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == "assert_depth" for n in ast.walk(node))
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    import random
    choice = random.Random.choice
    def avoid_gates(rng, sequence):
        alternatives = [item for item in sequence if item != "gates.yaml"]
        return choice(rng, alternatives or sequence)
    with mock.patch.object(random.Random, "choice", avoid_gates):
        result, evidence = execute(FLOW, "SignalDepthTest", CATEGORY)
        assert result.wasSuccessful(), result.failures
        protected, allowed = [], []
        for item in evidence["advance"]:
            zones = guard.zone_items((yamlmini.frontmatter(item["text"] or "") or {}).get("zones"))
            if "gates.yaml" in zones:
                protected.append(item)
            elif any(config.is_protected_path(z, config.SPEC_AUDIT_SIGNAL_PATHS["гейты"])
                     and not config.is_protected_path(z) for z in zones):
                allowed.append(item)
        assert protected and allowed
        assert all(e["after"]["state"] == "spec_writing" and e["entries"] == 0 and e["prompts"] == 0 for e in protected)
        assert any(e["after"]["state"] == "spec_audit" and e["entries"] == 1 for e in allowed)
        full = [e for e in evidence["depth"] if "gates.yaml" in e[4]]
        assert full and all("гейты" in e[4] and FULL_RE.search(e[5]) and not SHORT_RE.search(e[5]) for e in full)
        broken, _ = execute(FLOW, "SignalDepthTest", CATEGORY, mutation=bypass_zone_refusal)
        assert broken.failures, "метод не ловит пропуск раннего отказа"
        hidden, _ = execute(FLOW, "SignalDepthTest", CATEGORY, mutation=hide_signal("гейты"))
        assert hidden.failures, "метод не утверждает категорию гейтов"


def test_ac17_local_spec_fixture_preserves_positive_and_negative_return():
    """Тот же метод возвращает доступный SPEC и оставляет отсутствующий в эскалации.

    Ловит мутацию: исправлен лишь положительный пример, а отрицательный
    пропущен; среди наблюдаемых approve нет пары доступный/недоступный SPEC.
    """
    unchanged_neighbors(GATE, "EscalationReturnEntryTest", RETURN)
    result, evidence = execute(GATE, "EscalationReturnEntryTest", RETURN)
    assert result.wasSuccessful(), result.failures
    present = [e for e in evidence["approve"] if e["text"] is not None]
    missing = [e for e in evidence["approve"] if e["text"] is None]
    assert present and missing
    assert any(e["before"]["state"] == "escalated" and e["after"]["state"] == "spec_audit" and e["entries"] == 1 for e in present)
    assert all(e["before"]["state"] == e["after"]["state"] == "escalated" and e["entries"] == 0 for e in missing)
