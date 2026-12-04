"""Тесты команды pin.

tasks/01M1NGFK3N6MRMYGCC09H975V3/SPEC.md — срез, который приёмочные
тесты `tasks/
01M1NGFK3N6MRMYGCC09H975V3/acceptance_tests/` не покрывают дословно:
факт, что гейт AC-1 отказывает ДО `merge` (после `fetch` — REVIEW.md
итерации 1, R1-F1: возраст считается `merge-base`/`rev-list`, которым
нужен ЛОКАЛЬНЫЙ объект целевого sha, обычно ещё не принесённый), сам
сценарий R1-F1 (sha, известный только ПОСЛЕ fetch), и отказ самого
`git reset --hard` в `pin --to` (там `reset` во всех сценариях успешен).

Сквозной сценарий гейта `pin-update` (AC-1/AC-2) и отката `pin --to`
(AC-5/AC-6/AC-7, включая журнал) уже исчерпывающе покрыт приёмочными
тестами тем же приёмом песочницы (реальный git, реальный bare origin) —
здесь не дублируется.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import ci, config, gitcmd, pin, store  # noqa: E402
from tests.sandbox import (ConnRealGitSandbox, RealGitSandbox,  # noqa: E402
                           SyncedOriginConnSandbox, init_bare_origin)


class PinUpdateGateOrderTest(ConnRealGitSandbox):
    """AC-1 (ANSWER-1 п.4): «отказ не трогает HEAD» — гейт стоит ПОСЛЕ
    `fetch` (fetch сам HEAD не двигает — только remote-tracking ref'ы),
    но ДО `merge`: сам факт, что `git merge` не вызывается вовсе, когда
    гейт отказывает, и HEAD остаётся прежним."""

    def test_refusal_after_fetch_never_calls_merge(self):
        """Ловит мутацию: гейт передвинут ПОСЛЕ `merge` (или убран
        вовсе) — отказ случился бы уже после того, как HEAD сдвинулся
        `git merge --ff-only`, нарушая ANSWER-1 п.4."""
        target = self.git("rev-parse", "HEAD").strip()
        real_git = gitcmd.git
        calls = []

        def spy(*args):
            calls.append(args)
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", side_effect=spy):
            with self.assertRaises(SystemExit):
                pin.cmd_pin_update(target)

        self.assertFalse(
            any(a and a[0] == "merge" for a in calls),
            f"гейт обязан отказать ДО merge, вызовы git: {calls}")
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), target,
                         "отказ не должен двигать HEAD")


class PinUpdateRefusalMessageTest(SyncedOriginConnSandbox):
    """SPEC 01M2B6K02YVJBWE1JDWP85EJH0, требование 2/AC-6: отказ
    `pin-update` называет sha и команду с `--sha <sha>` для его
    получения — не старую `canary --k 1` без привязки к целевому sha."""

    def test_refusal_names_sha_and_the_canary_command_with_sha_flag(self):
        """Ловит мутацию: текст отказа сохраняет старую команду `canary
        --k 1` без `--sha <sha>` — Оператор получил бы команду,
        прогоняющую канарейку на случайном шаблоне без привязки к
        нужному целевому sha (регрессия к тупику, который эта задача
        устраняет, см. `canary.py`)."""
        target = self.git("rev-parse", "HEAD").strip()

        with self.assertRaises(SystemExit) as ctx:
            pin.cmd_pin_update(target)

        message = str(ctx.exception)
        self.assertIn(target[:7], message)
        self.assertIn(f"canary --k 1 --sha {target}", message)


class PinUpdateGateAfterFetchTest(RealGitSandbox):
    """Регрессия R1-F1 (REVIEW.md итерации 1, blocker): sha, ради
    которого обычно и вызывают `pin-update`, — коммит main, ушедший
    вперёд origin'а, которого `config.ROOT` ЕЩЁ НЕ ВИДЕЛ локально. Гейт
    AC-1 считает возраст `merge-base`/`rev-list`, которым нужен
    ЛОКАЛЬНЫЙ объект — гейт ДО `fetch` (прежняя реализация) не мог
    резолвить такой sha и ОТКАЗЫВАЛ, даже когда валидный свежий зелёный
    прогон уже был в журнале (воспроизведено эмпирически ревьювером
    итерации 1: bare origin, второй клон пушит новый коммит, `config.
    ROOT` о нём не знает без fetch)."""

    def setUp(self):
        super().setUp()
        self.conn = store.db()
        bare_tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, bare_tmp, ignore_errors=True)
        self.origin = Path(bare_tmp) / "origin.git"
        init_bare_origin(self.origin)
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "-q", "origin", config.MAIN_BRANCH)

    def _insert_green(self, main_sha: str) -> None:
        store.insert_canary_run(
            self.conn, "20260101T000000Z", "t", "01AAA", steps=1,
            cost_usd=0.1, review_iterations=0, escalations=0,
            outcome="killed", expected_escalation=None,
            actual_escalation=False, marker_mismatch=False,
            main_sha=main_sha, verdict="green")

    def test_pin_update_succeeds_on_a_sha_not_yet_fetched_locally(self):
        """Ловит мутацию: гейт (`canary.merges_since_last_green_run`)
        вызван ДО `git fetch` — sha второго клона ещё не в локальной базе
        `config.ROOT`, `is_ancestor`/`merges_between` не могут его
        резолвить, гейт отказывает вместо ожидаемого успешного
        обновления пина (валидный свежий зелёный прогон в журнале есть,
        AC-2)."""
        old_sha = self.git("rev-parse", "HEAD").strip()
        self._insert_green(old_sha)

        clone_tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, clone_tmp, ignore_errors=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), clone_tmp],
                       check=True, capture_output=True, text=True)
        subprocess.run(["git", "-C", clone_tmp, "config", "user.email",
                        "artel@example.invalid"], check=True)
        subprocess.run(["git", "-C", clone_tmp, "config", "user.name",
                        "artel tests"], check=True)
        (Path(clone_tmp) / "new.txt").write_text("x\n", encoding="utf-8")
        subprocess.run(["git", "-C", clone_tmp, "add", "-A"], check=True)
        subprocess.run(["git", "-C", clone_tmp, "commit", "-q", "-m",
                        "новый коммит main, ещё не притянутый в ROOT"],
                       check=True)
        subprocess.run(["git", "-C", clone_tmp, "push", "-q", "origin",
                        config.MAIN_BRANCH], check=True)
        new_sha = subprocess.run(
            ["git", "-C", clone_tmp, "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True).stdout.strip()

        # Зелёный CI коммита — второе условие `pin-update` (SPEC
        # 01M3SF7DPFGEZ7VYEGGXGTX49E, AC-2); предмет этого теста — порядок
        # гейта канарейки и `fetch`, поэтому CI подставлен зелёным.
        green = ci.MainLineStatus(ci.MAIN_GREEN, new_sha, [], [], "",
                                  "CI main зелёный")
        with mock.patch.object(ci, "main_line_status", return_value=green):
            pin.cmd_pin_update(new_sha)

        self.assertEqual(self.git("rev-parse", "HEAD").strip(), new_sha)


class PinToResetFailureTest(ConnRealGitSandbox):
    """`pin.cmd_pin_to` — отказ самого `git reset --hard` (край, не
    покрытый приёмочными тестами: там reset всегда успешен) журналируется
    тем же действием «pin откат отклонён», что и прочие отказы (AC-7)."""

    def test_reset_failure_is_journaled_as_a_refusal(self):
        """Ловит мутацию: отказ `git reset --hard` в `cmd_pin_to`
        обрабатывается тем же путём `sys.exit`, что и прочие отказы, но
        БЕЗ журналирования — AC-7 требует ровно одной записи журнала на
        КАЖДЫЙ вызов, включая отказавший."""
        old_sha = self.git("rev-parse", "HEAD").strip()
        self.checkout("feature", create=True)
        (self.root / "f.txt").write_text("x\n", encoding="utf-8")
        self.git("add", "f.txt")
        self.git("commit", "-q", "-m", "работа")
        self.checkout(config.MAIN_BRANCH)
        self.git("merge", "--no-ff", "-q", "-m", "merge feature", "feature")
        real_git = gitcmd.git

        def fake_git(*args):
            if args and args[0] == "reset":
                return subprocess.CompletedProcess(args, 1, "", "отказ теста")
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", side_effect=fake_git):
            with self.assertRaises(SystemExit):
                pin.cmd_pin_to(old_sha)

        rows = self.conn.execute(
            "SELECT actor, action, detail FROM steps WHERE task_id=? "
            "AND action=?",
            (config.PIN_UPDATE_JOURNAL_TASK_ID, "pin откат отклонён")).fetchall()
        self.assertTrue(rows, "отказ reset обязан журналироваться")
        self.assertEqual(rows[0]["actor"], "operator")


class AlreadyAtRunShaTest(unittest.TestCase):
    """`pin._already_at_run_sha` (SPEC 01M3GKJFN90ATK2KECNDZXPPP6,
    требование 9): `canary_runs.main_sha` живой БД несёт короткие строки
    прогонов 26.09, и миграция их не дописывает — сравнение с текущим
    пином обязано читать их по префиксу."""

    HEAD = "3f2a9c1d8e7b6a5f4e3d2c1b0a99887766554433"

    def test_short_main_sha_prefixing_head_counts_as_already_pinned(self):
        """Ловит мутацию: префиксное сравнение написано в другую сторону
        (`main_sha.startswith(head)`) — короткая запись перестала бы
        узнаваться, и `pin --to` снова выполнял бы `git reset --hard` на
        семисимвольную строку."""
        self.assertTrue(pin._already_at_run_sha(self.HEAD, self.HEAD[:7]))
        self.assertTrue(pin._already_at_run_sha(self.HEAD, self.HEAD))

    def test_foreign_sha_and_empty_main_sha_are_not_already_pinned(self):
        """Пустой `main_sha` (в живой БД такие строки есть) — не «уже на
        пине»: префиксом пустой строки является любой HEAD.

        Ловит мутацию: проверка непустоты снята (`return head.startswith(
        main_sha)`) — прогон без записанного sha читался бы как совпавший
        с ЛЮБЫМ пином, и откат на последний зелёный прогон перестал бы
        работать вовсе."""
        self.assertFalse(pin._already_at_run_sha(self.HEAD, ""))
        self.assertFalse(pin._already_at_run_sha(self.HEAD, None))
        self.assertFalse(pin._already_at_run_sha(self.HEAD, "0" * 40))

    def test_ac1_latest_green_ancestor_run_picks_freshest_ancestor(self):
        """Отбор цели отката среди предков пина: четыре случая подряд.

        Группа: долгоживущий

        `store.green_canary_runs` подменён литеральным списком строк (самые
        свежие первыми), `gitcmd.is_ancestor` — функцией над литеральным
        множеством предков, отвечающей истиной только на точное равенство
        первого аргумента элементу множества (префиксов не разбирает);
        вместо `conn` — `None`. Случай 1: впереди пина «d», пустой и `None`
        `main_sha`, затем предки «a» (R1) и «b» — ждём R1, и git ни разу не
        спрошен о пустом значении. Случай 2: только «d» и пустой — `None`.
        Случай 3: первая строка — полный sha пина — возвращается она, без
        вызова `is_ancestor`. Случай 4: первая строка — первые 7 знаков
        пина — возвращается она, без вызова `is_ancestor`.

        Ловит мутацию: отбор по предкам снят — случай 1 возвращает строку
        «d»*40 (пин уехал бы вперёд); пустой или `None` `main_sha` уходит в
        git — в вызовах `is_ancestor` случая 1 появляется `""`/`None`;
        возвращается самая старая подходящая строка — случай 1 даёт «b»*40;
        сам пин исключён из предков строгим неравенством либо сверка по
        префиксу пропущена — случаи 3/4 дают «a»*40 или зовут
        `is_ancestor`; при отсутствии предков возвращается любая строка —
        случай 2 не `None`.
        """
        assert hasattr(pin, "latest_green_ancestor_run"), "функции ещё нет"
        pin_sha = "c" * 40
        ancestors = {"a" * 40, "b" * 40, "c" * 40}
        calls = []

        def fake_is_ancestor(ancestor, descendant, repo=None):
            calls.append((ancestor, descendant))
            return ancestor in ancestors

        def select(rows):
            calls.clear()
            with mock.patch.object(store, "green_canary_runs",
                                   return_value=rows), \
                    mock.patch.object(gitcmd, "is_ancestor",
                                      side_effect=fake_is_ancestor):
                return pin.latest_green_ancestor_run(None, pin_sha)

        # Случай 1: свежие впереди пина и без sha пропускаются, берётся
        # самый свежий предок R1, а не более старый «b».
        r1 = {"run_stamp": "R1", "main_sha": "a" * 40}
        rows = [{"run_stamp": "R5", "main_sha": "d" * 40},
                {"run_stamp": "R4", "main_sha": ""},
                {"run_stamp": "R3", "main_sha": None},
                r1,
                {"run_stamp": "R0", "main_sha": "b" * 40}]
        found = select(rows)
        self.assertIsNotNone(found, "случай 1: предок есть, а строки нет")
        self.assertEqual(found["run_stamp"], "R1", f"случай 1: {found}")
        self.assertEqual(found["main_sha"], "a" * 40)
        self.assertFalse(
            [c for c in calls if not c[0]],
            f"случай 1: is_ancestor вызван с пустым main_sha: {calls}")

        # Случай 2: подходящих строк нет.
        found = select([{"run_stamp": "R5", "main_sha": "d" * 40},
                        {"run_stamp": "R4", "main_sha": ""}])
        self.assertIsNone(found, f"случай 2: ждали None, получили {found}")

        # Случай 3: полный sha пина — пин сам себе предок.
        found = select([{"run_stamp": "RP", "main_sha": "c" * 40},
                        {"run_stamp": "R1", "main_sha": "a" * 40}])
        self.assertIsNotNone(found, "случай 3: строка пина не найдена")
        self.assertEqual(found["main_sha"], "c" * 40, f"случай 3: {found}")
        self.assertEqual(calls, [], "случай 3: is_ancestor вызван")

        # Случай 4: короткий sha пина — совпадение по префиксу без git.
        found = select([{"run_stamp": "RS", "main_sha": "c" * 7},
                        {"run_stamp": "R1", "main_sha": "a" * 40}])
        self.assertIsNotNone(found, "случай 4: строка пина не найдена")
        self.assertEqual(found["main_sha"], "c" * 7, f"случай 4: {found}")
        self.assertEqual(calls, [], "случай 4: is_ancestor вызван")

    def test_ac5_pin_update_lists_stale_cycles_under_pin_update_header(self):
        """`pin-update` на подменах внешних вызовов называет живой цикл.

        Группа: долгоживущий

        Успешный `cmd_pin_update("f"*40)` без песочницы: `store.db` —
        заглушка, `store.journal` запоминает вызовы, `gitcmd.head_sha`
        отвечает «e»*40, затем «f»*40, `gitcmd.git` — успех с пустым
        выводом, возраст зелёного прогона 0, CI зелёный,
        `doctor.stale_cycles` возвращает один литеральный цикл. Проверяется
        вывод: заголовок перечня начинается с «[pin-update]» и не несёт
        «pin обновлён», после него — строка с `task_id` цикла; ни одна
        строка не начинается с «[pin]».

        Ловит мутацию: общая функция перечня печатает один заголовок
        «[pin]» для `pin-update` и `pin --to` — в выводе `pin-update`
        появляется строка «[pin] …», заголовка «[pin-update]» над циклом
        нет.
        """
        from types import SimpleNamespace

        from orchestrator import canary, doctor
        from tests.sandbox import capture

        task_id = "01CCCCCCCCCCCCCCCCCCCCCCCC"
        cycle = {"task_id": task_id, "pid": 4242, "started": None,
                 "state": "in_dev", "observation_args": ()}
        journaled = []

        def fake_journal(*args, **kwargs):
            journaled.append(args)

        def fake_git(*args, **kwargs):
            return subprocess.CompletedProcess(args, 0, "", "")

        green = SimpleNamespace(kind=ci.MAIN_GREEN, note="")
        with mock.patch.object(store, "db", return_value=mock.MagicMock()), \
                mock.patch.object(store, "journal", side_effect=fake_journal), \
                mock.patch.object(gitcmd, "head_sha",
                                  side_effect=["e" * 40, "f" * 40]), \
                mock.patch.object(gitcmd, "git", side_effect=fake_git), \
                mock.patch.object(canary, "merges_since_last_green_run",
                                  return_value=0), \
                mock.patch.object(ci, "main_line_status", return_value=green), \
                mock.patch.object(doctor, "stale_cycles", return_value=[cycle]):
            out = capture(pin.cmd_pin_update, "f" * 40)

        lines = out.splitlines()
        headers = [i for i, line in enumerate(lines)
                   if line.startswith("[pin-update]")
                   and "pin обновлён" not in line]
        self.assertTrue(headers, f"нет заголовка перечня «[pin-update]»: {out}")
        self.assertTrue(
            any(task_id in line for line in lines[headers[0] + 1:]),
            f"после заголовка перечня нет строки цикла: {out}")
        self.assertEqual(
            [], [line for line in lines if line.startswith("[pin]")],
            f"pin-update напечатал строку «[pin]»: {out}")


class PinToShortGreenShaTest(ConnRealGitSandbox):
    """`pin --to` без аргумента на коротком `main_sha` последнего зелёного
    прогона (AC-11): отказ «пин уже на sha последнего зелёного прогона» и
    ни одного `git reset --hard`."""

    def test_short_green_sha_prefixing_head_refuses_before_any_reset(self):
        """Ловит мутацию: сравнение оставлено строгим (`target == old_sha`)
        — короткая строка пину не равна, отказа нет, и команда доходит до
        `git reset --hard` семисимвольной строки."""
        head = self.git("rev-parse", "HEAD").strip()
        store.insert_canary_run(
            self.conn, "20260926T101500Z", "t", "01AAA", steps=1,
            cost_usd=0.1, review_iterations=0, escalations=0,
            outcome="killed", expected_escalation=None,
            actual_escalation=False, marker_mismatch=False,
            main_sha=head[:7], verdict="green")
        real_git = gitcmd.git
        calls = []

        def spy(*args):
            calls.append(args)
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", side_effect=spy):
            with self.assertRaises(SystemExit) as ctx:
                pin.cmd_pin_to(None)

        self.assertIn("пин уже на sha последнего зелёного прогона",
                     str(ctx.exception))
        self.assertEqual(
            [], [a for a in calls if a[:2] == ("reset", "--hard")],
            f"git reset --hard выполнен после отказа: {calls}")

    def test_ac2_rollback_without_sha_goes_to_green_ancestor_and_names_cycles(self):
        """Откат без аргумента при зелёном прогоне впереди пина.

        Группа: долгоживущий

        История: начальный коммит A, коммит B, коммит D поверх B, затем
        `git reset --hard B` — D впереди пина B. Зелёные строки
        `canary_runs`: на A («20261201T000000Z»), затем на D
        («20261203T000000Z»). `doctor.stale_cycles` подменён и называет
        один литеральный цикл, вызовы `gitcmd.git` под наблюдением с
        моментом возврата `reset --hard`. Вызов `pin.cmd_pin_to(None)`.
        Ждём: HEAD равен A; одна запись «pin откатан» с «20261201T000000Z»;
        после строки «[pin] pin откатан» — заголовок перечня «[pin]…»,
        затем строка с `task_id` цикла; запись `pin.STALE_CYCLES_ACTION`
        с `task_id` позже записи об откате; отбор вызван один раз с
        моментом не раньше возврата `reset --hard`.

        Ловит мутацию: откат берёт самую свежую строку без отбора — HEAD
        равен D, пин сдвинут вперёд; `cmd_pin_to` не называет циклы — нет
        заголовка и записи `STALE_CYCLES_ACTION`; заголовок перечня
        «[pin-update]» — строки «[pin]…» без «pin откатан» нет; момент взят
        из прежней записи пина или в начале команды до `reset` — момент
        отбора раньше возврата `reset --hard`; перечень составлен до записи
        об откате — запись `STALE_CYCLES_ACTION` с меньшим `id`, заголовок
        выше строки «[pin] pin откатан».
        """
        from datetime import datetime, timezone

        from orchestrator import doctor
        from tests.sandbox import capture

        sha_a = self.git("rev-parse", "HEAD").strip()
        (self.root / "b.txt").write_text("b\n", encoding="utf-8")
        self.git("add", "b.txt")
        self.git("commit", "-q", "-m", "коммит B")
        sha_b = self.git("rev-parse", "HEAD").strip()
        (self.root / "d.txt").write_text("d\n", encoding="utf-8")
        self.git("add", "d.txt")
        self.git("commit", "-q", "-m", "коммит D")
        sha_d = self.git("rev-parse", "HEAD").strip()
        self.git("reset", "-q", "--hard", sha_b)
        for stamp, sha in (("20261201T000000Z", sha_a),
                           ("20261203T000000Z", sha_d)):
            store.insert_canary_run(
                self.conn, stamp, "t", "01AAA", steps=1, cost_usd=0.1,
                review_iterations=0, escalations=0, outcome="killed",
                expected_escalation=None, actual_escalation=False,
                marker_mismatch=False, main_sha=sha, verdict="green")

        task_id = "01CCCCCCCCCCCCCCCCCCCCCCCC"
        cycle = {"task_id": task_id, "pid": 4242, "started": None,
                 "state": "in_dev", "observation_args": ()}
        moments = []
        reset_returned = []
        real_git = gitcmd.git

        def fake_stale_cycles(conn, pin_moment):
            moments.append(pin_moment)
            return [cycle]

        def spy(*args, **kwargs):
            res = real_git(*args, **kwargs)
            if args[:2] == ("reset", "--hard"):
                reset_returned.append(datetime.now(timezone.utc))
            return res

        with mock.patch.object(gitcmd, "git", side_effect=spy), \
                mock.patch.object(doctor, "stale_cycles",
                                  side_effect=fake_stale_cycles):
            out = capture(pin.cmd_pin_to, None)

        self.assertEqual(self.git("rev-parse", "HEAD").strip(), sha_a,
                         f"откат обязан уйти на предка A, а не на D {sha_d}")
        rows = self.conn.execute(
            "SELECT id, action, detail FROM steps WHERE task_id=? "
            "ORDER BY id",
            (config.PIN_UPDATE_JOURNAL_TASK_ID,)).fetchall()
        rolled = [r for r in rows if r["action"] == "pin откатан"]
        self.assertEqual(len(rolled), 1, f"записи «pin откатан»: {rolled}")
        self.assertIn("20261201T000000Z", rolled[0]["detail"])

        lines = out.splitlines()
        rolled_line = [i for i, line in enumerate(lines)
                       if line.startswith("[pin] pin откатан")]
        self.assertTrue(rolled_line, f"нет строки «[pin] pin откатан»: {out}")
        headers = [i for i, line in enumerate(lines)
                   if line.startswith("[pin]") and "pin откатан" not in line]
        self.assertTrue(headers, f"нет заголовка перечня «[pin]»: {out}")
        self.assertGreater(headers[0], rolled_line[0],
                           f"заголовок перечня выше записи об откате: {out}")
        self.assertTrue(
            any(task_id in line for line in lines[headers[0] + 1:]),
            f"после заголовка перечня нет строки цикла: {out}")

        listed = [r for r in rows if r["action"] == pin.STALE_CYCLES_ACTION]
        self.assertTrue(listed, f"нет записи перечня циклов в журнале: {rows}")
        self.assertIn(task_id, listed[-1]["detail"])
        self.assertGreater(listed[-1]["id"], rolled[0]["id"],
                           "запись перечня циклов раньше записи об откате")

        self.assertEqual(len(moments), 1, f"вызовы отбора: {moments}")
        self.assertEqual(len(reset_returned), 1)
        self.assertGreaterEqual(moments[0], reset_returned[0],
                                "момент отбора взят до возврата reset --hard")

    def test_ac3_rollback_without_green_ancestor_refuses(self):
        """Откат без аргумента, когда среди предков пина нет зелёного прогона.

        Группа: долгоживущий

        История та же: A, B, D поверх B, пин B. Одна песочница, два
        случая по порядку; `doctor.stale_cycles` подменён, вызовы
        `gitcmd.git` под наблюдением. Случай 1: строк `canary_runs` нет.
        Случай 2: затем зелёные строки на D, затем более свежие с
        `main_sha` `""` и «0»*40 (коммита нет в базе). В каждом случае:
        `SystemExit` с «нет зелёного прогона канарейки среди предков
        пина», первыми 8 знаками B и «pin --to»; HEAD равен B; ни одного
        `reset --hard`; ровно одна новая запись «pin откат отклонён», ни
        одной «pin откатан»; отбор циклов не вызван.

        Ловит мутацию: при отсутствии предка откат берёт любую зелёную
        строку — `reset --hard` на D или на «0»*40, HEAD сдвинут или есть
        запись отказа reset вместо нужного текста; отказ без записи в
        журнал — число записей «pin откат отклонён» не растёт; отказ без
        sha пина или без подсказки `pin --to` — текст без них; перечень
        циклов составляется при отказе — отбор вызван; пустой журнал
        прогонов отказывает прежним текстом «в журнале нет зелёного
        прогона канарейки» (случай 1).
        """
        from orchestrator import doctor

        (self.root / "b.txt").write_text("b\n", encoding="utf-8")
        self.git("add", "b.txt")
        self.git("commit", "-q", "-m", "коммит B")
        sha_b = self.git("rev-parse", "HEAD").strip()
        (self.root / "d.txt").write_text("d\n", encoding="utf-8")
        self.git("add", "d.txt")
        self.git("commit", "-q", "-m", "коммит D")
        sha_d = self.git("rev-parse", "HEAD").strip()
        self.git("reset", "-q", "--hard", sha_b)

        real_git = gitcmd.git
        calls = []

        def spy(*args, **kwargs):
            calls.append(args)
            return real_git(*args, **kwargs)

        def count(action):
            return self.conn.execute(
                "SELECT COUNT(*) FROM steps WHERE task_id=? AND action=?",
                (config.PIN_UPDATE_JOURNAL_TASK_ID, action)).fetchone()[0]

        def attempt(case, refusals):
            calls.clear()
            with mock.patch.object(gitcmd, "git", side_effect=spy), \
                    mock.patch.object(doctor, "stale_cycles",
                                      return_value=[]) as selection:
                with self.assertRaises(SystemExit) as ctx:
                    pin.cmd_pin_to(None)
            message = str(ctx.exception)
            self.assertIn("нет зелёного прогона канарейки среди предков пина",
                          message, f"{case}: {message}")
            self.assertIn(sha_b[:8], message, f"{case}: {message}")
            self.assertIn("pin --to", message, f"{case}: {message}")
            self.assertEqual(self.git("rev-parse", "HEAD").strip(), sha_b,
                             f"{case}: HEAD сдвинут")
            self.assertEqual(
                [], [a for a in calls if a[:2] == ("reset", "--hard")],
                f"{case}: git reset --hard выполнен: {calls}")
            self.assertEqual(count("pin откат отклонён"), refusals, case)
            self.assertEqual(count("pin откатан"), 0, case)
            selection.assert_not_called()

        # Случай 1: журнал прогонов пуст.
        attempt("случай 1", 1)

        # Случай 2: зелёные строки только впереди пина и вне базы.
        for stamp, sha in (("20261203T000000Z", sha_d),
                           ("20261204T000000Z", ""),
                           ("20261205T000000Z", "0" * 40)):
            store.insert_canary_run(
                self.conn, stamp, "t", "01AAA", steps=1, cost_usd=0.1,
                review_iterations=0, escalations=0, outcome="killed",
                expected_escalation=None, actual_escalation=False,
                marker_mismatch=False, main_sha=sha, verdict="green")
        attempt("случай 2", 2)


if __name__ == "__main__":
    unittest.main()
