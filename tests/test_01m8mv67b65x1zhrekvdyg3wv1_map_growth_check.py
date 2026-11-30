"""Проверка роста карты `doctor` держит одно открытое оповещение `map.growth` на проект.

Группа: долгоживущий
Красен до реализации: повтор оповещения распознаётся только по полному совпадению текста (`alerts.raise_alert`) — второе измерение с другими размерами и другим выросшим каталогом заводит второе открытое оповещение — краснеют AC-2 и AC-3 (его начало — сценарий AC-2). Случаи AC-4 держат нынешнее поведение и зелены с рождения.

Связка «проверка `doctor.check_map_growth` — база пульта»: база —
временная (фикстура `tmp_root`, `tests.sandbox.TmpRootTest`, схема
`store.create_schema`), ряд «карта: размер» пишется `store.journal` в
задачи проекта, оповещения читаются `alerts.open_alerts` и
`store.alerts_older_than`, подтверждение — `alerts.ack`. Часы хранилища
(`store.now`) подменены строго возрастающими отметками — время записей
ряда и подтверждения различимо без ожиданий. Размеры ряда и имена
проектов — из `random`; зерно печатается и входит в текст каждого провала.
"""
import itertools
import json
import random
from datetime import datetime, timedelta, timezone
from unittest import mock

import pytest

from orchestrator import alerts, config, doctor, store

pytestmark = pytest.mark.size("medium")

SOURCE = "map.growth"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
FAR_FUTURE = "9999-12-31 23:59:59Z"
DIRS = ("orchestrator", "scripts", "tests")


@pytest.fixture
def conn(tmp_root):
    """Временная база пульта со схемой и часами хранилища, идущими вперёд на секунду за вызов."""
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ticks = itertools.count(1)

    def clock() -> str:
        return (start + timedelta(seconds=next(ticks))).strftime("%Y-%m-%d %H:%M:%SZ")

    with mock.patch.object(store, "now", side_effect=clock):
        connection = store.db()
        store.create_schema(connection)
        yield connection


class Series:
    """Ряд «карта: размер» одного проекта в базе песочницы."""

    counter = itertools.count(1)

    def __init__(self, conn, target: str):
        self.conn = conn
        self.target = target
        self.task_id = f"01MAPGROWTHCHECK{next(self.counter):010d}"
        store.insert_task(conn, self.task_id, "Задача", "in_dev",
                          f"task/{self.task_id.lower()}", target, 25.0)

    def add(self, by_dir: dict) -> int:
        total = sum(by_dir.values())
        detail = json.dumps({
            "bytes_total": total, "sections_total": len(DIRS),
            "bytes_by_dir": {d: by_dir.get(d, 0) for d in DIRS},
            "top_sections": [{"name": f"{d}/x.py", "bytes": by_dir[d]}
                             for d in sorted(by_dir, key=by_dir.get, reverse=True)],
            "sha": "0" * 40,
        }, ensure_ascii=False, separators=(",", ":"))
        store.journal(self.conn, self.task_id, "orchestrator",
                      doctor.MAP_SIZE_ACTION, detail)
        return total

    def calibrate(self, base: int) -> None:
        for _ in range(config.MAP_GROWTH_CALIBRATION_MERGES):
            self.add({"orchestrator": base, "scripts": base // 10, "tests": base // 10})


def random_target(rng: random.Random) -> str:
    return "p" + "".join(rng.choice(ALPHABET) for _ in range(rng.randint(3, 8)))


def growth_step(base: int, rng: random.Random) -> dict:
    """Измерение, превышающее порог ползучего роста за счёт каталога `orchestrator`."""
    grown = int(base * (1 + 2 * config.MAP_GROWTH_RATIO + config.MAP_JUMP_RATIO)) + rng.randint(1, 1000)
    return {"orchestrator": grown, "scripts": base // 10, "tests": base // 10}


def open_growth(conn, target: str) -> list:
    return [row for row in alerts.open_alerts(conn, "trigger")
            if row["source"] == SOURCE and row["target"] == target]


def acked_growth(conn, target: str) -> list:
    return [row for row in store.alerts_older_than(conn, FAR_FUTURE)
            if row["source"] == SOURCE and row["target"] == target
            and row["kind"] == "trigger" and row["ack_ts"] is not None]


def check_of(conn, target: str):
    return {c.name: c for c in doctor.check_map_growth(conn)}[f"map-growth:{target}"]


def open_first_alert(conn, rng: random.Random, target: str) -> tuple:
    """Ряд проекта откалиброван и превысил порог, проверка прогнана один раз."""
    base = rng.randint(200_000, 2_000_000)
    series = Series(conn, target)
    series.calibrate(base)
    first = growth_step(base, rng)
    series.add(first)
    doctor.check_map_growth(conn)
    return series, base, first


def test_ac2_second_measurement_keeps_single_open_alert(conn):
    """Второе измерение с другими размерами и другим выросшим каталогом не заводит второго оповещения.

    Ряд проекта прошёл калибровку и превысил порог ростом каталога
    `orchestrator` — после первого прогона проверки у проекта одно
    открытое оповещение `map.growth`. Затем в ряд добавлено измерение,
    где сильнее всего вырос уже каталог `scripts` и все размеры другие,
    рост сохраняется. После второго прогона открытое оповещение
    источника у проекта по-прежнему одно и его текст равен тексту после
    первого прогона; строка `map-growth:<проект>` — `warn`, её текст
    отличается от текста оповещения и несёт размер последнего измерения.

    Ловит мутацию: повтор оповещения отсекается по совпадению текста, а
    не проверкой открытого оповещения проекта — после второго прогона
    открытых оповещений два; текст открытого оповещения переписан
    последним измерением — текст оповещения расходится с первым.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    target = random_target(rng)
    series, base, first = open_first_alert(conn, rng, target)
    after_first = open_growth(conn, target)
    assert len(after_first) == 1, f"зерно: {seed}; после первого прогона: {after_first!r}"
    first_text = after_first[0]["message"]

    second = dict(first)
    second["scripts"] = first["scripts"] + base + rng.randint(1, 1000)
    second["tests"] = first["tests"] + rng.randint(1, 100)
    series.add(second)

    check = check_of(conn, target)

    after_second = open_growth(conn, target)
    assert len(after_second) == 1, (
        f"зерно: {seed}; открытых оповещений после второго прогона "
        f"{len(after_second)}: {[r['message'] for r in after_second]!r}")
    assert after_second[0]["message"] == first_text, (
        f"зерно: {seed}; текст открытого оповещения переписан: "
        f"{after_second[0]['message']!r} вместо {first_text!r}")
    assert check.status == "warn", f"зерно: {seed}; строка проверки: {check!r}"
    assert check.detail != first_text, (
        f"зерно: {seed}; строка проверки не несёт последнее измерение: {check.detail!r}")
    assert str(second["scripts"]) in check.detail, (
        f"зерно: {seed}; в строке проверки нет размера последнего измерения "
        f"{second['scripts']}: {check.detail!r}")


def test_ac3_new_alert_after_acknowledgement(conn):
    """После подтверждения оповещения новое срабатывание заводит новое.

    Сценарий AC-2 (два измерения роста, одно открытое оповещение), затем
    оповещение подтверждено Оператором с текстом решения. После
    подтверждения ряд проекта заново проходит калибровку и снова
    превышает порог; прогон проверки. У проекта одно открытое оповещение
    `map.growth` и одно подтверждённое.

    Ловит мутацию: подтверждённое оповещение тоже считается имеющимся
    (правило смотрит на все оповещения источника, а не на открытые) —
    сигнал заглушён навсегда, открытых оповещений после прогона ноль.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    target = random_target(rng)
    series, base, first = open_first_alert(conn, rng, target)
    second = dict(first)
    second["scripts"] = first["scripts"] + base + rng.randint(1, 1000)
    series.add(second)
    doctor.check_map_growth(conn)
    opened = open_growth(conn, target)
    assert len(opened) == 1, f"зерно: {seed}; до подтверждения: {opened!r}"
    refusal = alerts.ack(conn, opened[0]["id"], "operator", "отложено до ревизии карты")
    assert refusal is None, f"зерно: {seed}; подтверждение отклонено: {refusal}"

    new_base = rng.randint(200_000, 2_000_000)
    series.calibrate(new_base)
    series.add(growth_step(new_base, rng))
    check = check_of(conn, target)

    assert check.status == "warn", f"зерно: {seed}; строка проверки: {check!r}"
    assert len(open_growth(conn, target)) == 1, (
        f"зерно: {seed}; открытых оповещений: {open_growth(conn, target)!r}")
    assert len(acked_growth(conn, target)) == 1, (
        f"зерно: {seed}; подтверждённых оповещений: {acked_growth(conn, target)!r}")


def test_ac4_open_alert_of_one_project_does_not_block_another(conn):
    """Открытое оповещение первого проекта не глушит оповещение второго.

    У первого проекта ряд превысил порог и оповещение `map.growth` уже
    открыто. Затем ряд второго проекта проходит калибровку и превышает
    порог; прогон проверки. У второго проекта есть своё открытое
    оповещение источника, у первого оно по-прежнему одно.

    Ловит мутацию: ключ без проекта — открытое оповещение первого
    проекта глушит второй, у второго открытых оповещений ноль.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    first_target = random_target(rng)
    second_target = random_target(rng) + "b"
    open_first_alert(conn, rng, first_target)
    assert len(open_growth(conn, first_target)) == 1, f"зерно: {seed}"

    base = rng.randint(200_000, 2_000_000)
    other = Series(conn, second_target)
    other.calibrate(base)
    other.add(growth_step(base, rng))
    doctor.check_map_growth(conn)

    assert len(open_growth(conn, second_target)) == 1, (
        f"зерно: {seed}; у второго проекта: {open_growth(conn, second_target)!r}")
    assert len(open_growth(conn, first_target)) == 1, (
        f"зерно: {seed}; у первого проекта: {open_growth(conn, first_target)!r}")


@pytest.mark.parametrize("foreign", ["same_target_other_source", "other_target_same_source"])
def test_ac4_foreign_open_alert_does_not_block_growth_alert(conn, foreign):
    """Открытое оповещение `trigger` чужого ключа не мешает поднять оповещение о росте карты.

    До прогона в базе открыто оповещение вида `trigger` либо того же
    проекта, но другого источника, либо источника `map.growth`, но
    другого проекта (без ряда измерений). Ряд проекта прошёл калибровку и
    превысил порог; прогон проверки. У проекта одно открытое оповещение
    `map.growth`, чужое оповещение по-прежнему открыто.

    Ловит мутацию: условие «есть открытое оповещение» проверяется без
    источника или без проекта — чужое оповещение принимается за своё, у
    проекта открытых оповещений о росте карты ноль.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    target = random_target(rng)
    if foreign == "same_target_other_source":
        foreign_target, foreign_source = target, "src." + random_target(rng)
    else:
        foreign_target, foreign_source = random_target(rng) + "z", SOURCE
    alerts.raise_alert(conn, foreign_target, "trigger", foreign_source,
                       f"чужое оповещение {rng.randrange(10**6)}")

    base = rng.randint(200_000, 2_000_000)
    series = Series(conn, target)
    series.calibrate(base)
    series.add(growth_step(base, rng))
    check = check_of(conn, target)

    assert check.status == "warn", f"зерно: {seed}; строка проверки: {check!r}"
    assert len(open_growth(conn, target)) == 1, (
        f"зерно: {seed}; чужое оповещение {foreign}: открытых у проекта "
        f"{open_growth(conn, target)!r}")
    still_open = [row for row in alerts.open_alerts(conn, "trigger")
                  if row["target"] == foreign_target and row["source"] == foreign_source]
    assert len(still_open) == 1, f"зерно: {seed}; чужое оповещение: {still_open!r}"
