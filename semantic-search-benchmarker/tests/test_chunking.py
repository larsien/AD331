import pytest

from src.chunking import FixedSizeChunker, SourceDocument, StructureAwareChunker, encoding


@pytest.mark.parametrize("size", [256, 512, 1024])
def test_exact_source_token_overlap_and_determinism(size):
    doc = SourceDocument("sample.md", " alpha" * 2500)
    chunker = FixedSizeChunker(size, overlap=32)
    chunks = chunker.chunk(doc)
    assert chunks == chunker.chunk(doc)
    assert len({chunk.id for chunk in chunks}) == len(chunks)
    assert chunks[0].token_count == size
    assert chunks[-1].end_char == len(doc.text)
    for left, right in zip(chunks, chunks[1:]):
        assert encoding().encode_ordinary(left.content)[-32:] == encoding().encode_ordinary(right.content)[:32]
        assert doc.text[right.start_char:left.end_char] == " alpha" * 32


@pytest.mark.parametrize("size, overlap", [(0, 0), (8, 8), (8, -1)])
def test_invalid_overlap(size, overlap):
    with pytest.raises(ValueError, match="overlap"):
        FixedSizeChunker(size, overlap)


def test_multibyte_boundaries_and_token_budget():
    text = ("hello xyz 🧪 你好 👩🏽‍💻 " * 100) + "the end"
    chunks = FixedSizeChunker(24, 4).chunk(SourceDocument("unicode", text))
    assert chunks[-1].end_char == len(text)
    for chunk in chunks:
        assert chunk.content == text[chunk.start_char:chunk.end_char]
        assert chunk.token_count <= 24
        assert "\ufffd" not in chunk.content
    for left, right in zip(chunks, chunks[1:]):
        assert right.start_char <= left.end_char
    with pytest.raises(ValueError, match="Unicode-safe"):
        FixedSizeChunker(2).chunk(SourceDocument("unicode", "a 🧪 b"))


def test_fences_and_heading_hierarchy():
    text = "# Root\n## Child\n```yaml\n# Fake heading\nx: yes\n```\n\n~~~\n# Also fake\n~~~\n## Sibling\nDone.\n"
    chunks = StructureAwareChunker().chunk(SourceDocument("md", text))
    assert [chunk.headers for chunk in chunks] == [("Root",), ("Root", "Child"), ("Root", "Sibling")]
    assert chunks[1].content.count("```") == chunks[1].content.count("~~~") == 2
    assert (chunks[1].start_line, chunks[1].end_line) == (2, 10)
    assert "".join(chunk.content for chunk in chunks) == text


def test_markdown_front_matter_and_html_source_coordinates(tmp_path):
    markdown = tmp_path / "test.md"
    markdown.write_text("---\ntitle: ignored\n---\n# Section\ntext\n")
    md = StructureAwareChunker().chunk(SourceDocument.from_path(markdown, id="md"))[0]
    assert (md.start_line, md.end_line, md.headers) == (4, 5, ("Section",))

    html = tmp_path / "sample.html"
    html.write_text("<head><title>Hidden</title></head>\n<h1>Root</h1>\n<h2>Child</h2>\n"
                    "<p>A <em>link</em> &amp; Unicode 東京.</p>\n"
                    "<pre><code># Fake\n~~~~\nfoo</code></pre>\n<h2>Next</h2>")
    chunks = StructureAwareChunker().chunk(SourceDocument.from_path(html, id="html"))
    assert [chunk.headers for chunk in chunks] == [("Root",), ("Root", "Child"), ("Root", "Next")]
    assert "A link & Unicode 東京." in chunks[1].content
    assert "# Fake\n~~~~\nfoo" in chunks[1].content
    assert chunks[1].start_line == 3
    assert chunks[2].start_line == 8
    assert all("Hidden" not in chunk.content for chunk in chunks)
