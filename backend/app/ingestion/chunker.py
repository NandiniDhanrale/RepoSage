"""Code-aware chunking.

Turns a ParsedFile into retrieval chunks aligned to symbol boundaries
(functions/classes) rather than arbitrary text windows. Oversized symbols
are split into sliding line windows with overlap; everything outside
symbols (imports, module constants, comments) becomes a module chunk.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.app.ingestion.code_parser import ParsedFile

DEFAULT_MAX_CHUNK_LINES = 120
DEFAULT_OVERLAP_LINES = 15
MIN_SYMBOL_LINES = 3


@dataclass
class CodeChunkData:
    file_path: str
    symbol_name: str
    symbol_type: str  # "module" | "class" | "function"
    start_line: int
    end_line: int
    content: str

    @property
    def retrieval_text(self) -> str:
        """Text actually embedded: location header + code."""
        header = f"# {self.file_path} :: {self.symbol_name} ({self.symbol_type})"
        return f"{header}\n{self.content}"


def _split_lines(content: str, max_lines: int, overlap: int) -> list[tuple[int, str]]:
    """Split content into (offset, window_text) line windows with overlap."""
    lines = content.splitlines()
    if len(lines) <= max_lines:
        return [(0, content)]
    windows = []
    step = max_lines - overlap
    start = 0
    while start < len(lines):
        window = "\n".join(lines[start : start + max_lines])
        windows.append((start, window))
        if start + max_lines >= len(lines):
            break
        start += step
    return windows


def chunk_file(
    parsed: ParsedFile,
    source: str,
    max_lines: int = DEFAULT_MAX_CHUNK_LINES,
    overlap: int = DEFAULT_OVERLAP_LINES,
) -> list[CodeChunkData]:
    chunks: list[CodeChunkData] = []
    covered: set[int] = set()

    for symbol in parsed.symbols:
        for offset, window in _split_lines(symbol.content, max_lines, overlap):
            start = symbol.start_line + offset
            end = min(symbol.end_line, start + window.count("\n"))
            chunks.append(
                CodeChunkData(
                    file_path=parsed.path,
                    symbol_name=symbol.name,
                    symbol_type=symbol.kind,
                    start_line=start,
                    end_line=end,
                    content=window,
                )
            )
        covered.update(range(symbol.start_line, symbol.end_line + 1))

    # Module-level chunk: imports + anything not inside a symbol.
    module_lines = [
        line
        for lineno, line in enumerate(source.splitlines(), start=1)
        if lineno not in covered and line.strip()
    ]
    if module_lines:
        chunks.insert(
            0,
            CodeChunkData(
                file_path=parsed.path,
                symbol_name="<module>",
                symbol_type="module",
                start_line=1,
                end_line=len(source.splitlines()),
                content="\n".join(module_lines)[:4000],
            ),
        )
    return chunks
