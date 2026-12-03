"""Чистые функции пакетного чтения и записи документов: разбор ответа `git cat-file --batch` и конфликт «файл против каталога».

Группа: долгоживущий
Красен до реализации: модуля `orchestrator.docs_batch` ещё нет — первое утверждение каждого теста (`find_spec`) падает `AssertionError`.

Малые тесты без песочницы и без git: входы — литералы, ожидаемое —
литералы в теле теста.
"""
import importlib.util

SHA = "0123456789abcdef0123456789abcdef01234567"
OID_A = "78981922613b2afb6025042ff6bd878ac1994e85"
OID_RAW = "5f6e0d1c2b3a49586776655443322110ffeeddcc"
OID_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
RAW = b"caf\xe9\xff\x00\n"
TREE_BODY = b"100644 a.md\x00" + bytes(range(20))


def blob_answer(oid: str, data: bytes, kind: str = "blob") -> bytes:
    return f"{oid} {kind} {len(data)}\n".encode() + data + b"\n"


def test_ac8_batch_blobs_reads_answers_in_request_order():
    """Ответ пакета из пяти запросов: blob, `missing`, байтовый blob, `missing` пути с пробелом, объект `tree`.

    Содержимое отдаётся по порядку запросов: `[b"a\\n", None, <байты>,
    None, None]`. Тот же ответ, оборванный посреди третьего blob, —
    `[b"a\\n", None, None, None, None]`. Заголовок `missing` из любого
    числа слов не обрывает разбор: blob после него читается.

    Ловит мутацию: `missing` обрывает разбор (третий blob — `None`);
    оборванный blob отдаётся обрезанным (третий элемент — неполные байты,
    а не `None`); не blob отдаётся как содержимое (пятый элемент — байты
    дерева); заголовок `missing` из трёх и более слов считается
    неразобранным — blob после него теряется (`None` вместо `b"a\\n"`).
    """
    assert importlib.util.find_spec("orchestrator.docs_batch") is not None, "модуля ещё нет"
    from orchestrator import docs_batch
    assert hasattr(docs_batch, "batch_blobs"), "функции ещё нет"

    out = (blob_answer(OID_A, b"a\n")
           + f"{SHA}:docs/absent.md missing\n".encode()
           + blob_answer(OID_RAW, RAW)
           + f"{SHA}:docs/путь с пробелом.md missing\n".encode("utf-8")
           + blob_answer(OID_TREE, TREE_BODY, kind="tree"))
    assert docs_batch.batch_blobs(out, 5) == [b"a\n", None, RAW, None, None]

    cut = out.index(RAW) + 3
    assert docs_batch.batch_blobs(out[:cut], 5) == [b"a\n", None, None, None, None]

    spaced_first = (f"{SHA}:docs/путь с пробелом.md missing\n".encode("utf-8")
                    + blob_answer(OID_A, b"a\n"))
    assert docs_batch.batch_blobs(spaced_first, 2) == [None, b"a\n"]


def test_ac9_file_dir_conflicts_names_sorted_conflicting_written_paths():
    """Конфликт «файл против каталога» по путям родителя и между записываемыми путями.

    Родитель `["docs/d/f", "docs/e"]` и запись `["docs/d", "docs/e/g",
    "docs/h"]` — `["docs/d", "docs/e/g"]`; родитель `[]` и запись файла и
    его же каталога в обоих порядках — оба пути, отсортированно; файл
    родителя внутри записываемого каталога и файл родителя на пути под
    записываемым — по одному пути; совпадение путей и запись в несвязанный
    каталог — пусто.

    Ловит мутацию: проверяется только одно направление конфликта (родитель
    `["docs/e"]` с записью `["docs/e/g"]` даёт `[]`); конфликт между
    записываемыми путями не ищется или зависит от их порядка (родитель
    `[]` даёт `[]` или один путь); совпадение префикса строки (`docs/d` и
    `docs/dd`) принимается за конфликт; результат не отсортирован
    (`["docs/x/y", "docs/x"]` для обратного порядка).
    """
    assert importlib.util.find_spec("orchestrator.docs_batch") is not None, "модуля ещё нет"
    from orchestrator import docs_batch
    assert hasattr(docs_batch, "file_dir_conflicts"), "функции ещё нет"

    conflicts = docs_batch.file_dir_conflicts
    assert conflicts(["docs/d/f", "docs/e"],
                     ["docs/d", "docs/e/g", "docs/h"]) == ["docs/d", "docs/e/g"]
    assert conflicts([], ["docs/x", "docs/x/y"]) == ["docs/x", "docs/x/y"]
    assert conflicts([], ["docs/x/y", "docs/x"]) == ["docs/x", "docs/x/y"]
    assert conflicts(["docs/k/l"], ["docs/k"]) == ["docs/k"]
    assert conflicts(["docs/e"], ["docs/e/g"]) == ["docs/e/g"]
    assert conflicts(["docs/d/f", "docs/e"], ["docs/d/f", "docs/k/l"]) == []
    assert conflicts(["docs/dd/f", "docs/ee"], ["docs/d", "docs/e/g"]) == []
