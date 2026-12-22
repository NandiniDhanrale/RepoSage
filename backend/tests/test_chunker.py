from backend.app.ingestion.chunker import chunk_file
from backend.app.ingestion.code_parser import parse_python_file

SMALL = '''import os

def alpha():
    return 1

def beta():
    return 2
'''


def test_each_symbol_becomes_a_chunk():
    parsed = parse_python_file("pkg/mod.py", SMALL)
    chunks = chunk_file(parsed, SMALL)
    symbol_chunks = [c for c in chunks if c.symbol_type == "function"]
    assert {c.symbol_name for c in symbol_chunks} == {"alpha", "beta"}
    for chunk in symbol_chunks:
        assert chunk.file_path == "pkg/mod.py"
        assert "def " in chunk.content


def test_module_chunk_captures_imports_and_constants():
    parsed = parse_python_file("pkg/mod.py", SMALL)
    chunks = chunk_file(parsed, SMALL)
    module = next(c for c in chunks if c.symbol_type == "module")
    assert "import os" in module.content
    assert "def alpha" not in module.content  # covered by the symbol chunk


def test_oversized_symbols_split_with_overlap():
    body = "\n".join(f"    value_{i} = {i}" for i in range(300))
    big = f"def huge():\n{body}\n"
    parsed = parse_python_file("big.py", big)
    chunks = chunk_file(parsed, big, max_lines=100, overlap=10)
    huge = [c for c in chunks if c.symbol_name == "huge"]
    assert len(huge) > 1
    for a, b in zip(huge, huge[1:], strict=False):
        assert b.start_line < a.end_line  # overlap between consecutive windows


def test_retrieval_text_has_location_header():
    parsed = parse_python_file("pkg/mod.py", SMALL)
    chunks = chunk_file(parsed, SMALL)
    alpha = next(c for c in chunks if c.symbol_name == "alpha")
    assert alpha.retrieval_text.startswith("# pkg/mod.py :: alpha (function)")
