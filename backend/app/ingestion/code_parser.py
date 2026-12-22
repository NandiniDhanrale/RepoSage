"""Tree-sitter based parsing of Python source files.

Extracts classes, functions and imports with exact line ranges so the
chunker can build code-aware chunks instead of splitting text blindly.

Python-only for now, per the project recommendation; the interface is
language-agnostic so more tree-sitter grammars can be added later.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tree_sitter import Language, Parser

_PARSER_CACHE: dict[str, Parser] = {}


def _python_parser() -> Parser:
    if "python" not in _PARSER_CACHE:
        import tree_sitter_python  # lazy: heavy-ish binding import

        _PARSER_CACHE["python"] = Parser(Language(tree_sitter_python.language()))
    return _PARSER_CACHE["python"]


@dataclass
class Symbol:
    name: str
    kind: str  # "class" | "function"
    start_line: int  # 1-based, inclusive
    end_line: int  # 1-based, inclusive
    signature: str
    docstring: str | None
    content: str


@dataclass
class ParsedFile:
    path: str
    symbols: list[Symbol] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)


def _text(source: bytes, node) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _first_line(source: bytes, node) -> str:
    return _text(source, node).splitlines()[0].strip() if node else ""


def _docstring(source: bytes, body_node) -> str | None:
    """Extract the docstring from a function/class body block, if present."""
    if body_node is None or body_node.type != "block" or not body_node.children:
        return None
    first = body_node.children[0]
    if first.type == "expression_statement" and first.children:
        inner = first.children[0]
        if inner.type == "string":
            return _text(source, inner).strip("'\"")
    return None


def _unwrap_decorated(node):
    """Return (outermost_node, definition_node) for decorated definitions."""
    if node.type == "decorated_definition":
        definition = node.child_by_field_name("definition")
        if definition is not None:
            return node, definition
    return node, node


def parse_python_file(path: str, source: str) -> ParsedFile:
    """Parse one Python file into symbols and imports."""
    src = source.encode("utf-8")
    tree = _python_parser().parse(src)
    parsed = ParsedFile(path=path)

    def visit(node) -> None:
        outer, node = _unwrap_decorated(node)
        if node.type in ("function_definition", "class_definition"):
            name_node = node.child_by_field_name("name")
            body_node = node.child_by_field_name("body")
            parsed.symbols.append(
                Symbol(
                    name=_text(src, name_node) if name_node else "<anonymous>",
                    kind="class" if node.type == "class_definition" else "function",
                    start_line=outer.start_point[0] + 1,
                    end_line=outer.end_point[0] + 1,
                    signature=_first_line(src, node),
                    docstring=_docstring(src, body_node),
                    content=_text(src, outer),
                )
            )
            # Recurse so methods and nested functions are captured too.
            if body_node is not None:
                for child in body_node.children:
                    visit(child)
            return
        if node.type in ("import_statement", "import_from_statement"):
            parsed.imports.append(_text(src, node).strip())
            return
        for child in node.children:
            visit(child)

    visit(tree.root_node)
    return parsed
