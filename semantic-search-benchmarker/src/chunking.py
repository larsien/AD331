"""Deterministic chunking with source coordinates."""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re

from markdown_it import MarkdownIt
from pydantic import BaseModel, ConfigDict, Field
import tiktoken


class DocumentChunk(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    parent_document: str
    source_url: str
    url: str
    content: str
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    start_line: int = Field(gt=0)
    end_line: int = Field(gt=0)
    token_count: int = Field(gt=0)
    headers: tuple[str, ...]


class HTMLText(HTMLParser):
    """Emit Markdown-shaped text and retain each fragment's HTML input line."""

    blocks = {"article", "blockquote", "br", "div", "li", "main", "p", "section", "tr"}

    def __init__(self, html: str) -> None:
        super().__init__()
        longest = max((len(run) for run in re.findall(r"~+", unescape(html))), default=0)
        self.fence = "~" * max(4, longest + 1)
        self.parts: list[tuple[str, int]] = []
        self.hidden = 0
        self.pre = False

    def emit(self, text: str) -> None:
        self.parts.append((text, self.getpos()[0]))

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in {"head", "script", "style"}:
            self.hidden += 1
        if self.hidden:
            return
        if re.fullmatch(r"h[1-6]", tag):
            self.emit("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "pre":
            self.pre = True
            self.emit("\n\n" + self.fence + "\n")
        elif tag in self.blocks:
            self.emit("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"head", "script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        if self.hidden:
            return
        if tag == "pre":
            self.pre = False
            self.emit("\n" + self.fence + "\n\n")
        elif re.fullmatch(r"h[1-6]", tag) or tag in self.blocks:
            self.emit("\n\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden and data:
            line = self.getpos()[0]
            self.parts.extend((part, line + i) for i, part in enumerate(data.splitlines(True)))


@dataclass(frozen=True)
class SourceDocument:
    id: str
    text: str
    url: str = ""
    source_url: str = ""
    body_start: int = 0
    html_offsets: tuple[int, ...] = ()
    html_lines: tuple[int, ...] = ()

    @classmethod
    def from_path(cls, path: Path, *, id: str, url: str = "", source_url: str = "") -> "SourceDocument":
        text = path.read_bytes().decode("utf-8")
        if path.suffix.lower() in {".html", ".htm"}:
            parser = HTMLText(text)
            parser.feed(text)
            parser.close()
            offset = 0
            offsets, lines = [], []
            for part, line in parser.parts:
                offsets.append(offset)
                lines.append(line)
                offset += len(part)
            return cls(id, "".join(part for part, _ in parser.parts), url, source_url,
                       html_offsets=tuple(offsets), html_lines=tuple(lines))
        if path.suffix.lower() not in {".md", ".markdown"}:
            raise ValueError(f"Unsupported document format: {path.suffix}")
        front_matter = re.match(r"\A---[ \t]*\r?\n.*?^---[ \t]*(?:\r?\n|$)", text,
                                re.DOTALL | re.MULTILINE)
        return cls(id, text, url, source_url, front_matter.end() if front_matter else 0)

    def line_at(self, offset: int) -> int:
        if self.html_offsets:
            return self.html_lines[bisect_right(self.html_offsets, offset) - 1]
        return self.text.count("\n", 0, offset) + 1

    def sections(self) -> list[tuple[int, tuple[str, ...]]]:
        body = self.text[self.body_start:]
        offsets = [self.body_start, *(self.body_start + m.end() for m in re.finditer("\n", body))]
        sections: dict[int, tuple[str, ...]] = {self.body_start: ()}
        headers: dict[int, str] = {}
        tokens = MarkdownIt().parse(body)
        for i, token in enumerate(tokens):
            if token.type == "heading_open" and token.map is not None:
                depth = int(token.tag[1])
                headers = {level: title for level, title in headers.items() if level < depth}
                headers[depth] = tokens[i + 1].content
                sections[offsets[token.map[0]]] = tuple(headers.values())
        return list(sections.items())

    def chunk(self, start: int, end: int, headers: tuple[str, ...], config: str) -> DocumentChunk:
        content = self.text[start:end]
        identifier = sha256(f"{config}\0{self.id}\0{start}\0{end}\0{content}".encode()).hexdigest()
        return DocumentChunk(id=identifier, parent_document=self.id, content=content,
                             source_url=self.source_url, url=self.url, start_char=start, end_char=end,
                             start_line=self.line_at(start), end_line=self.line_at(end - 1),
                             token_count=len(encoding().encode_ordinary(content)), headers=headers)


@lru_cache(maxsize=1)
def encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


class FixedSizeChunker:
    def __init__(self, size: int, overlap: int = 0):
        if not 0 <= overlap < size:
            raise ValueError("Require 0 <= overlap < size")
        self.size = size
        self.overlap = overlap

    def chunk(self, doc: SourceDocument) -> list[DocumentChunk]:
        body = doc.text[doc.body_start:]
        enc = encoding()
        tokens = enc.encode_ordinary(body)
        byte_offsets = [0]
        for token in tokens:
            byte_offsets.append(byte_offsets[-1] + len(enc.decode_single_token_bytes(token)))
        char_at_byte = {0: doc.body_start}
        offset = 0
        for position, char in enumerate(body, doc.body_start + 1):
            offset += len(char.encode("utf-8"))
            char_at_byte[offset] = position
        char_at_token = [char_at_byte.get(offset) for offset in byte_offsets]
        sections = dict(doc.sections())
        starts = list(sections)
        chunks = []
        left = 0
        while left < len(tokens):
            start = char_at_token[left]
            assert start is not None
            for right in range(min(left + self.size, len(tokens)), left, -1):
                end = char_at_token[right]
                if end is None:
                    continue
                if right < len(tokens) and (right - left <= self.overlap or
                                           char_at_token[right - self.overlap] is None):
                    continue
                if len(enc.encode_ordinary(doc.text[start:end])) <= self.size:
                    break
            else:
                raise ValueError("Token budget and overlap cannot fit a Unicode-safe window")
            chunks.append(doc.chunk(start, end, sections[starts[bisect_right(starts, start) - 1]],
                                    f"fixed-{self.size}-{self.overlap}"))
            if right == len(tokens):
                break
            left = right - self.overlap
        return chunks


class StructureAwareChunker:
    def chunk(self, doc: SourceDocument) -> list[DocumentChunk]:
        sections = doc.sections()
        ends = [start for start, _ in sections[1:]] + [len(doc.text)]
        return [doc.chunk(start, end, headers, "structure")
                for (start, headers), end in zip(sections, ends) if doc.text[start:end].strip()]
