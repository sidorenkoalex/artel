"""Версия правила перекрытия `COMPOSE_OVERRIDE_RULE` — ключ итога меняется вместе с `+init`.

Группа: долгоживущий

Модульный тест значения константы `orchestrator.acceptance` без песочницы.

Красен до реализации: `COMPOSE_OVERRIDE_RULE` ещё равен прежней строке версии «2: » без `+init`.
"""
import re

import pytest

from orchestrator import acceptance

pytestmark = pytest.mark.size("small")

PREVIOUS_RULE = (
    "2: services -ports +labels; networks +internal +labels, default "
    "добавляется; отказ: network_mode, volumes_from, container_name, сеть "
    "external, чужое name сети и тома, driver_opts тома local, сокет Docker "
    "в bind, secrets.file, configs.file; вне дерева прогона: источник bind, "
    "secrets.file, configs.file, build.context (и адрес git), "
    "build.additional_contexts (кроме service:); неверная форма поля; "
    "привилегии: privileged, pid/ipc/userns_mode/cgroup/uts host, "
    "security_opt unconfined/label disable, cap_add, devices, build.ssh, "
    "build.privileged, build.entitlements")


def test_ac4_override_rule_new_version_names_init():
    """Константа правила перекрытия — новая версия больше 2 и `+init` в части сервисов.

    Строка не равна прежнему литералу (версия «2: »), начинается с номера
    версии больше 2 и формы «<номер>: », а до первой `;` (часть правил
    сервисов) содержит `+init`.

    Ловит мутацию: `_compose_override` дописан `init`, а строка правила не
    тронута (ключ итога прежний — старый зелёный итог переиспользуется); либо
    `+init` дописан в часть сетей/отказов, а не сервисов; либо номер версии
    оставлен «2».
    """
    rule = acceptance.COMPOSE_OVERRIDE_RULE
    assert rule != PREVIOUS_RULE, rule
    match = re.match(r"(\d+): ", rule)
    assert match, f"нет номера версии в начале: {rule!r}"
    assert int(match.group(1)) > 2, rule
    services_part = rule.split(";", 1)[0]
    assert "+init" in services_part, services_part
