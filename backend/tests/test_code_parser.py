from backend.app.ingestion.code_parser import parse_python_file

SAMPLE = '''"""Module docstring."""
import os
from typing import Optional

CONSTANT = 42


def helper(x: int) -> int:
    """Double a number."""
    return x * 2


@decorator
def decorated(a, b):
    return a + b


class UserService:
    """Handles users."""

    def login(self, username: str, password: str) -> Optional[str]:
        if not password:
            raise ValueError("empty password")
        return username
'''


def test_extracts_functions_classes_and_imports():
    parsed = parse_python_file("app/services/user_service.py", SAMPLE)

    names = {(s.name, s.kind) for s in parsed.symbols}
    assert ("helper", "function") in names
    assert ("decorated", "function") in names
    assert ("UserService", "class") in names
    assert ("login", "function") in names  # method captured via recursion

    assert "import os" in parsed.imports
    assert "from typing import Optional" in parsed.imports


def test_line_ranges_are_one_based_and_inclusive():
    parsed = parse_python_file("m.py", SAMPLE)
    helper = next(s for s in parsed.symbols if s.name == "helper")
    lines = SAMPLE.splitlines()
    assert lines[helper.start_line - 1].startswith("def helper")
    assert "return x * 2" in lines[helper.end_line - 1]


def test_decorated_definition_range_includes_decorator():
    parsed = parse_python_file("m.py", SAMPLE)
    decorated = next(s for s in parsed.symbols if s.name == "decorated")
    assert SAMPLE.splitlines()[decorated.start_line - 1] == "@decorator"


def test_docstrings_extracted():
    parsed = parse_python_file("m.py", SAMPLE)
    helper = next(s for s in parsed.symbols if s.name == "helper")
    assert helper.docstring == "Double a number."
    service = next(s for s in parsed.symbols if s.name == "UserService")
    assert service.docstring == "Handles users."


def test_syntax_errors_do_not_crash_the_parser():
    parsed = parse_python_file("broken.py", "def oops(:\n    pass\n")
    assert parsed.path == "broken.py"
