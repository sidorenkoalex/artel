"""Файл перекрытия пульта раннера `compose`: `init: true` каждому сервису, прежние правила целы.

Группа: долгоживущий

Песочница — фикстура `stand` файла ядра
`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` (настоящий git
`real_git`, учебный проект в дереве, подменённый `docker` в PATH теста):
единственный канал — ответ `config --format json` подменённой программы;
функции модуля пульта не подменяются, настоящий Docker не вызывается.
Подменённый `docker` снимает содержимое файлов `-f` в момент каждого вызова —
так наблюдается файл перекрытия пульта, переданный `up` и `run`.

Имена сервисов, сетей, значения окружения и образов — случайные на каждом
прогоне; зерно печатает фикстура и оно входит в текст провала.

Красен до реализации: `_compose_override` не ставит сервисам `init` — в файле перекрытия `up`/`run` поля `init` нет (AC-1), `init: false` проекта проходит как есть (AC-2); тест AC-3 держит прежние правила перекрытия и зелен до кода.
"""
import random
from pathlib import Path

import pytest

from tests.test_01m6paj61d4pyap79adrpa6mwv_compose_run import (  # noqa: F401
    RUN_LABELS, global_opts, labels_of, parse_file, stand, word)

pytestmark = pytest.mark.size("medium")


def pult_files(st) -> dict:
    """{подкоманда: разобранный файл перекрытия пульта} для `up` и `run`.

    Файл перекрытия — последний `-f` вызова; содержимое — снимок подменённого
    `docker` в момент вызова."""
    out = {}
    for sub in ("up", "run"):
        calls = st.compose(sub)
        assert calls, st.where(f"{sub} не вызван", st.subs())
        call = calls[-1]
        opts = global_opts(call["argv"])
        path = (opts.get("-f") or opts.get("--file") or [""])[-1]
        assert Path(path).name == "compose.json", \
            st.where(f"{sub}: -f {path!r}")
        text = call["files"].get(path)
        assert text is not None, st.where(f"{sub}: файл {path} не прочитан")
        out[sub] = parse_file(text)
    return out


def run_with(st, cfg) -> dict:
    profile = st.profile()
    st.scenario(config_obj=cfg)
    run = st.report_run(profile)
    st.last_output = run.text()[-600:] if run else ""
    return pult_files(st)


# --------------------------------------------------------------- AC-1

def test_ac1_both_services_get_init_in_up_and_run(stand):
    """Два сервиса без `init` — в `compose.json` у `up` и `run` у обоих `init: true`.

    Сервис тестов зависит (`depends_on`) от службы со случайным именем; ни у
    одного нет `init`. Прогон места `report_run`: службы поднимаются `up`, тесты
    идут `run`; оба вызова получают один файл перекрытия пульта, и в нём у
    каждого сервиса — `init: true` (именно булево `True`).

    Ловит мутацию: `init` ставится только сервису тестов (`compose_service`), а
    служба из `depends_on`, которую поднимает `up`, остаётся без `init`; либо
    `init` добавлен в argv `run` (`--init`) вместо файла перекрытия — у `up`
    служба без `init`; либо значение — строка `"true"` вместо булева.
    """
    st = stand
    cfg = st.base_config(tests_image=random.Random(st.seed).random() < 0.5)
    files = run_with(st, cfg)
    for sub, data in files.items():
        services = data.get("services") or {}
        assert set(services) >= {st.service, st.db}, \
            st.where(sub, sorted(services), st.last_output)
        for name in (st.service, st.db):
            assert services[name].get("init") is True, \
                st.where(sub, name, services[name], st.last_output)


# --------------------------------------------------------------- AC-2

@pytest.mark.parametrize("which", ["tests", "dependency", "both"])
def test_ac2_project_init_false_overridden_to_true(stand, which):
    """`init: false` в конфигурации проекта — в перекрытии `up` и `run` у этого сервиса `init: true`.

    Собранная конфигурация несёт `init: false` у сервиса тестов, у службы из
    `depends_on` или у обоих. Процесс номер 1 стенда обязан быть `init`
    Docker: в файле перекрытия пульта, переданном `up` и `run`, у каждого такого
    сервиса `init: true`.

    Ловит мутацию: `service.setdefault("init", True)` вместо перекрытия —
    `init: false` проекта проходит в файл перекрытия как есть; либо условие
    «нет ключа `init`» вместо «нет `init: true`».
    """
    st = stand
    cfg = st.base_config(tests_image=True)
    names = {"tests": [st.service], "dependency": [st.db],
             "both": [st.service, st.db]}[which]
    for name in names:
        cfg["services"][name]["init"] = False
    files = run_with(st, cfg)
    for sub, data in files.items():
        services = data.get("services") or {}
        for name in names:
            assert name in services, st.where(sub, which, sorted(services))
            assert services[name].get("init") is True, \
                st.where(sub, which, name, services[name], st.last_output)


# --------------------------------------------------------------- AC-3

def test_ac3_previous_rules_and_project_fields_kept(stand):
    """Прежние правила перекрытия целы, поля сервиса проекта сохранены с прежними значениями.

    У службы-зависимости — `ports` и случайное `environment`, у сервиса
    тестов — образ, `depends_on` и случайное `environment`; объявлена ещё одна
    сеть проекта. В файле перекрытия пульта (`up` и `run`): ни у одного
    сервиса нет `ports`, у каждой сети (и `default`) `internal: true`, у
    сервисов и сетей метки прогона `artel.run-*`, а `image`, `depends_on`,
    `environment` каждого сервиса равны значениям конфигурации проекта.

    Ловит мутацию: словарь сервиса заменяется `{"init": True, "labels": …}`
    вместо добавления поля — `image`/`depends_on`/`environment` пропадают; либо
    при добавлении `init` строится сервис из исходного словаря и `ports`
    возвращаются; либо снято `internal` у сетей или метки у сервисов.
    """
    st = stand
    rng = random.Random(st.seed)
    cfg = st.base_config(tests_image=True)
    net = f"net_{word(rng)}"
    cfg["networks"][net] = {"name": f"@PROJECT@_{net}"}
    svc, db = cfg["services"][st.service], cfg["services"][st.db]
    svc["environment"] = {f"E_{word(rng).upper()}": word(rng)
                          for _ in range(rng.randint(1, 3))}
    db["environment"] = {f"POSTGRES_{word(rng).upper()}": word(rng)}
    db["networks"] = {"default": None, net: None}
    expected = {name: {k: cfg["services"][name][k]
                       for k in ("image", "depends_on", "environment")
                       if k in cfg["services"][name]}
                for name in (st.service, st.db)}
    files = run_with(st, cfg)
    for sub, data in files.items():
        services = data.get("services") or {}
        for name, fields in expected.items():
            assert name in services, st.where(sub, sorted(services))
            service = services[name]
            assert "ports" not in service, st.where(sub, "ports у", name)
            for key, value in fields.items():
                assert service.get(key) == value, \
                    st.where(sub, name, key, service.get(key), value)
            labels = labels_of(service)
            assert all(label in labels for label in RUN_LABELS), \
                st.where(sub, "метки сервиса", name, labels)
        networks = data.get("networks") or {}
        assert {"default", net} <= set(networks), st.where(sub, networks)
        for key, value in networks.items():
            assert (value or {}).get("internal") is True, \
                st.where(sub, "сеть", key, value)
            labels = labels_of(value or {})
            assert all(label in labels for label in RUN_LABELS), \
                st.where(sub, "метки сети", key, labels)
