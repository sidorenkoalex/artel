"""Правило поиска образцов токенов в документах задачи: `artifact_branch.token_sample_hits` и перечень `TOKEN_SAMPLES`.

Группа: долгоживущий
Красен до реализации: в `orchestrator.artifact_branch` нет ни `token_sample_hits`, ни `TOKEN_SAMPLES` — каждый тест падает на `AttributeError` атрибута модуля.

Поверхность решения — чистая функция над словарём `{путь: значение}`:
песочница, git и БД не нужны. Образцы строятся склейкой строк (префикс
литералом, тело — от `random`), ни один литерал файла образца целиком не
содержит. Тела положительных случаев — от 20 до 23 знаков: вложенный в тело
префикс (не короче 4 знаков) оставил бы за собой меньше 20 знаков и
лишней находки не дал бы. Зерно печатается и входит в текст провала.

Модуль поверхности берётся атрибутом соседнего модуля
(`retro.artifact_branch`, приём долгоживущего файла задачи
01M5R45M0FQB2WVRHYBRF81JM6): правило файлов `tests/` не пускает импорт
`orchestrator.artifact_branch` по имени, а SPEC кладёт тесты правила в
долгоживущий файл — предмет здесь свойство кода, не git-история задачи.

Провалидирован временным стабом реализации (удалён, не закоммичен): все
методы зелёные.
"""
import random

import pytest

from orchestrator import retro

artifact_branch = retro.artifact_branch

pytestmark = pytest.mark.size("small")

PREFIXES = ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "glpat-",
            "sk-ant-", "sk-proj-")
BODY_CHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
              "0123456789_-")
DASHES = "-" * 5
CLEAN = "Обычный текст документа: виды токенов названы без тел.\n"


@pytest.fixture
def rng():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


def body(rng, size: int, head: str = "") -> str:
    """Тело образца ровно `size` знаков класса `[A-Za-z0-9_-]`."""
    return head + "".join(rng.choice(BODY_CHARS)
                          for _ in range(size - len(head)))


def pem(word: str = "") -> str:
    return f"{DASHES}BEGIN {word}PRIVATE KEY{DASHES}"


@pytest.mark.parametrize("prefix", PREFIXES)
def test_ac1_prefix_with_twenty_body_chars_is_hit(rng, prefix):
    """Префикс и 20–23 знака тела — находка с префиксом как видом, где бы ни стоял.

    Сценарий: для префикса строятся строки «префикс + тело» отдельной
    строкой, внутри слова (буквы вплотную перед префиксом), после текста
    и с телом, где стоят `-` и `_`; каждая строка — отдельный файл.
    Каждая даёт ровно одну находку `(путь, 1, префикс)`.

    Ловит мутацию: префикс ищется только с границей слова (`\\b` или
    начало строки) — образец внутри слова находки не даёт; класс тела без
    `-` или `_` — тело с ними обрывается раньше 20 знаков; порог
    «не менее 20» превращён в «более 20» — 20-знаковое тело не находка.
    """
    note = f"зерно {rng.seed_value}"
    cases = {
        "alone.md": prefix + body(rng, 20),
        "inside.md": "word" + prefix + body(rng, rng.randint(20, 23)),
        "after.md": "Значение: " + prefix + body(rng, 21) + " конец",
        "dash.md": "x " + prefix + body(rng, 22, head="a-b_c-") + "\n",
    }
    for path, text in cases.items():
        hits = artifact_branch.token_sample_hits({path: text})
        assert hits == [(path, 1, prefix)], f"{note}: {path} {hits!r}"


@pytest.mark.parametrize("prefix, head", [
    ("sk-ant-", "api03-"),
    ("sk-ant-", "oat01-"),
])
def test_ac1_sk_ant_body_with_dash_head_is_hit(rng, prefix, head):
    """Тело `sk-ant-`, начинающееся с `api03-`/`oat01-`, — находка вида `sk-ant-`.

    Ловит мутацию: тело читается до первого `-` (класс без дефиса) —
    после `api03` тела меньше 20 знаков, находки нет.
    """
    text = "token " + prefix + body(rng, 20 + len(head), head=head)
    hits = artifact_branch.token_sample_hits({"k.md": text})
    assert hits == [("k.md", 1, prefix)], f"зерно {rng.seed_value}: {hits!r}"


@pytest.mark.parametrize("prefix", PREFIXES)
@pytest.mark.parametrize("stop", [" ", ".", "\n", "Ж", "!"])
def test_ac1_nineteen_body_chars_is_not_hit(rng, prefix, stop):
    """Префикс и 19 знаков тела, за которыми знак вне класса, — не находка.

    Ловит мутацию: порог тела 19 вместо 20 (`{19,}`) — 19-знаковое тело
    даёт находку; знак остановки считается телом (класс шире
    `[A-Za-z0-9_-]`, например `\\S`) — тело дотягивает до 20.
    """
    text = "до " + prefix + body(rng, 19) + stop + "после"
    hits = artifact_branch.token_sample_hits({"n.md": text})
    assert hits == [], f"зерно {rng.seed_value}: {text!r} {hits!r}"


@pytest.mark.parametrize("prefix", PREFIXES)
def test_ac1_bare_prefix_and_other_case_are_not_hits(rng, prefix):
    """Голый префикс в тексте о видах токенов и префикс в другом регистре — не находки.

    Сценарий: документ перечисляет вид токена («токен вида `ghp_`»), а
    второй файл несёт префикс в верхнем регистре с телом в 20 знаков.

    Ловит мутацию: поиск без учёта регистра (`re.IGNORECASE`, `.lower()`
    перед поиском) — верхний регистр даёт находку; порог тела снят —
    голый префикс даёт находку.
    """
    files = {
        "kinds.md": f"Токены вида `{prefix}` и {prefix} в тексте.\n{prefix}\n",
        "upper.md": prefix.upper() + body(rng, 20),
    }
    hits = artifact_branch.token_sample_hits(files)
    assert hits == [], f"зерно {rng.seed_value}: {hits!r}"


def test_ac1_token_samples_are_nine_prefixes_and_pem():
    """`TOKEN_SAMPLES` — кортеж ровно из девяти префиксов требования 2 и вида `PEM`.

    Ловит мутацию: в перечне пропущен префикс (например, `ghr_` или
    `sk-proj-`), добавлен лишний вид или перечень — список, а не кортеж.
    """
    samples = artifact_branch.TOKEN_SAMPLES
    assert isinstance(samples, tuple), type(samples)
    assert all(isinstance(kind, str) for kind in samples), samples
    assert len(samples) == 10, samples
    assert set(samples) == set(PREFIXES) | {"PEM"}, samples


@pytest.mark.parametrize("word", ["", "RSA ", "EC ", "DSA ", "OPENSSH ",
                                  "ENCRYPTED "])
def test_ac2_pem_header_is_hit(word):
    """Заголовок закрытого ключа без слова вида и с каждым словом вида — находка `PEM`.

    Сценарий: заголовок стоит отдельной строкой, после кавычки и после
    текста; каждый случай — отдельный файл, у каждого одна находка
    `(путь, 1, "PEM")`.

    Ловит мутацию: из набора слов вида пропущено слово (например,
    `OPENSSH` или `ENCRYPTED`); слово вида обязательно (нет заголовка
    `BEGIN PRIVATE KEY`); заголовок ищется только с начала строки.
    """
    cases = {
        "alone.md": pem(word) + "\n",
        "quoted.md": 'key = "' + pem(word) + '\\nMII..."',
        "after.md": "Ключ: " + pem(word),
    }
    for path, text in cases.items():
        hits = artifact_branch.token_sample_hits({path: text})
        assert hits == [(path, 1, "PEM")], f"{path}: {hits!r}"


@pytest.mark.parametrize("text", [
    f"{DASHES}BEGIN ... PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN описание ключа PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN PGP PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN RSA EC PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN  PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN RSA  PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN PRIVATE  KEY{DASHES}",
    f"----BEGIN PRIVATE KEY{DASHES}",
    f"{DASHES}BEGIN PRIVATE KEY----",
    f"----BEGIN RSA PRIVATE KEY----",
])
def test_ac2_pem_lookalikes_are_not_hits(text):
    """Иной текст между `BEGIN` и `PRIVATE KEY`, два пробела, четыре дефиса — не находка.

    Ловит мутацию: между `BEGIN` и `PRIVATE KEY` допускается любой текст
    (`.*`/`.+?`) — многоточие и описание дают находку; пробел — `\\s+`
    вместо одного — два пробела дают находку; дефисов `-{4,}` или без
    замыкающих — четыре дефиса дают находку.
    """
    hits = artifact_branch.token_sample_hits({"doc.md": "x " + text + " y\n"})
    assert hits == [], f"{text!r}: {hits!r}"


def test_ac3_hits_per_triple_sorted_with_lines_from_one(rng):
    """Находки — по одной на тройку (путь, строка, вид), строки с 1, список по возрастанию.

    Сценарий: словарь в неотсортированном порядке ключей; в `z.md`
    образцы в строках 2 и 5 (разных видов), в `a.md` в строке 1 два
    разных вида (префикс и `PEM`) и в строке 3 два образца одного вида;
    `m.md` — байты UTF-8 с образцом в строке 4; `b.md` — чистый текст,
    `c.bin` — байты с `\\xff` рядом с образцом. Ожидаемый список задан
    литералом-сборкой в тесте.

    Ловит мутацию: номер строки от 0 (`count("\\n")` без `+1`); находка
    на каждое вхождение, а не на тройку (два образца одного вида в строке
    дают две); список в порядке обхода словаря без сортировки; байты UTF-8
    не проверяются; байты с `\\xff` декодируются с `errors="ignore"` или
    `"replace"` и дают находку; значение или тело попадает в находку.
    """
    first, second, third = rng.sample(PREFIXES, 3)
    files = {
        "z.md": ("заголовок\n"
                 f"a {first}{body(rng, 20)}\n"
                 "\n"
                 "текст\n"
                 f"{second}{body(rng, 21)} хвост\n"),
        "a.md": (f"{third}{body(rng, 22)} и {pem('RSA ')}\n"
                 "чисто\n"
                 f"{first}{body(rng, 20)} {first}{body(rng, 23)}\n"),
        "m.md": ("один\nдва\nтри\n"
                 f"ключ {pem()}\n").encode("utf-8"),
        "b.md": CLEAN,
        "c.bin": b"\xff" + f"{first}{body(rng, 20)}".encode("utf-8"),
    }
    expected = sorted([
        ("z.md", 2, first),
        ("z.md", 5, second),
        ("a.md", 1, third),
        ("a.md", 1, "PEM"),
        ("a.md", 3, first),
        ("m.md", 4, "PEM"),
    ])
    hits = artifact_branch.token_sample_hits(files)
    assert isinstance(hits, list), type(hits)
    assert hits == expected, f"зерно {rng.seed_value}: {hits!r}"


def test_ac3_bytes_utf8_like_string_and_empty_inputs(rng):
    """Байты UTF-8 с образцом дают ту же находку, что строка; пустой словарь и чистый текст — пусто.

    Ловит мутацию: байтовые значения пропускаются (`isinstance(v, str)`
    фильтром) — у байтов нет находки; пустой словарь даёт не список
    (`None`), чистый текст — ложную находку.
    """
    prefix = rng.choice(PREFIXES)
    text = f"строка\nключ {prefix}{body(rng, 20)}\n"
    assert (artifact_branch.token_sample_hits({"s.md": text.encode("utf-8")})
            == artifact_branch.token_sample_hits({"s.md": text})
            == [("s.md", 2, prefix)]), f"зерно {rng.seed_value}"
    assert artifact_branch.token_sample_hits({}) == []
    assert artifact_branch.token_sample_hits({"c.md": CLEAN,
                                              "d.md": CLEAN.encode()}) == []
    undecodable = b"\xff\xfe " + f"{prefix}{body(rng, 20)}".encode("utf-8")
    assert artifact_branch.token_sample_hits({"e.bin": undecodable}) == [], \
        f"зерно {rng.seed_value}"
