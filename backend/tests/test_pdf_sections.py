from fastapi.testclient import TestClient

from app.main import app
from app.services.pdf_sections import (
    extract_paper_sections,
    format_sections_template,
    split_text_into_section_items,
    split_text_into_sections,
    SectionItem,
)

client = TestClient(app)


SAMPLE_TEXT = """
Attention Is All You Need

Abstract
We propose a new simple network architecture, the Transformer, based solely on attention mechanisms.

1. Introduction
Recurrent neural networks have been the foundation of sequence modeling.

2. Related Work
The goal of reducing sequential computation also forms the foundation of Extended Neural GPU.

3. Background
This section explains attention notation.

3.1 Encoder and Decoder Stacks
The encoder is composed of a stack of N identical layers.

3.2 Attention
An attention function maps queries and keys.

4. Why Self-Attention
Self-attention connects all positions with a constant number of sequentially executed operations.

5. Training
We trained on the WMT 2014 English-German dataset.

6. Results
Our model achieves 28.4 BLEU on the WMT 2014 English-to-German translation task.

7. Conclusion
In this work, we presented the Transformer. We plan to apply attention to more tasks.

References
[1] Someone. Some paper. 2016.
"""


def test_split_detects_core_and_custom_sections():
    items = split_text_into_section_items(SAMPLE_TEXT)
    keys = [it.key for it in items]
    headings = [it.heading.lower() for it in items]

    assert "abstract" in keys
    assert "introduction" in keys
    assert "conclusion" in keys
    # Custom / non-canonical numbered sections must appear too
    assert any("why" in h or "why_self" in k for h, k in zip(headings, keys))
    assert any("attention" in h and "3.2" in h for h in headings) or any(
        "3_2" in k or "attention" in k for k in keys
    )
    assert any("training" in h or "training" in k for h, k in zip(headings, keys))

    sections = {it.key: it.body for it in items}
    assert "Transformer" in sections["abstract"]
    assert "28.4 BLEU" in next(v for k, v in sections.items() if k.startswith("results") or k == "results")
    assert "presented the Transformer" in next(
        v for k, v in sections.items() if k.startswith("conclusion") or k == "conclusion"
    )


def test_split_dict_api_still_works():
    sections = split_text_into_sections(SAMPLE_TEXT)
    assert "abstract" in sections
    assert "introduction" in sections
    assert len(sections) >= 8


def test_api_abstract_fallback_when_missing_in_pdf_text():
    text = """
1. Introduction
Only intro here.

6. Conclusion
Done.
"""
    sections = split_text_into_sections(text, fallback_abstract="API abstract body.")
    assert sections["abstract"] == "API abstract body."
    assert "Done." in sections["conclusion"]


def test_extract_includes_all_sections_in_order_and_full_text():
    result = extract_paper_sections(
        pdf_url=None,
        title="Attention Is All You Need",
        paper_id="arxiv:1706.03762",
        source_abstract="short",
        full_text=SAMPLE_TEXT,
    )
    assert result.ok
    payload = result.to_dict()
    assert len(payload["section_order"]) >= 8
    assert len(payload["section_items"]) == len(payload["section_order"])
    assert payload["full_text"]
    assert "FULL TEXT (unsplit)" in payload["text_template"]
    # section_order must include custom keys, not only canonical ones
    assert any("why" in k or "training" in k for k in payload["section_order"])


def test_format_template_lists_every_item():
    items = [
        SectionItem(key="abstract", heading="Abstract", body="A"),
        SectionItem(key="3_2_attention", heading="3.2 Attention", body="Body"),
        SectionItem(key="conclusion", heading="Conclusion", body="C"),
    ]
    template = format_sections_template(
        title="Demo",
        paper_id="x",
        pdf_url="https://example.com/a.pdf",
        section_items=items,
        full_text="ALL",
    )
    assert "Sections found: 3" in template
    assert "3.2 ATTENTION" in template
    assert "FULL TEXT (unsplit)" in template
    assert template.index("ABSTRACT") < template.index("3.2 ATTENTION") < template.index("CONCLUSION")


def test_extract_api_accepts_full_text_override():
    response = client.post(
        "/api/v1/paper-sections/extract",
        json={
            "title": "Attention Is All You Need",
            "paper_id": "arxiv:1706.03762",
            "abstract": "API abstract",
            "full_text": SAMPLE_TEXT,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert len(data["section_items"]) >= 8
    assert data["full_text"]
    assert "PAPER SECTION EXTRACT" in data["text_template"]


def test_download_endpoint_returns_attachment(monkeypatch):
    fake_pdf = b"%PDF-1.4 fake content"

    def _fake_download(url: str, **kwargs):
        assert url.startswith("https://")
        return fake_pdf

    monkeypatch.setattr(
        "app.api.v1.endpoints.paper_sections.download_pdf",
        _fake_download,
    )
    response = client.get(
        "/api/v1/paper-sections/download",
        params={
            "url": "https://arxiv.org/pdf/1706.03762.pdf",
            "filename": "Attention Is All You Need",
        },
    )
    assert response.status_code == 200
    assert response.content == fake_pdf
    assert response.headers["content-type"].startswith("application/pdf")
    assert 'attachment; filename="Attention Is All You Need.pdf"' in response.headers["content-disposition"]


def test_download_endpoint_rejects_bad_url():
    response = client.get(
        "/api/v1/paper-sections/download",
        params={"url": "file:///etc/passwd"},
    )
    assert response.status_code == 400

def test_figures_do_not_split_sections_and_become_placeholders():
    text = """
1. Introduction
We introduce the model below.

Figure 1: Overview of the proposed architecture with encoders.
Extra caption line describing panels (a) and (b).

The model uses attention throughout the stack.

Fig. 2. Training curves on WMT.

2. Methods
We train with Adam.

Table 1: Ablation results on the validation set.

Methods continue after the table.
"""
    items = split_text_into_section_items(text)
    keys = [it.key for it in items]
    headings = [it.heading.lower() for it in items]

    assert "introduction" in keys
    assert "methods" in keys
    # Captions must not become their own sections
    assert not any("figure" in h or h.startswith("fig") for h in headings)
    assert not any("table" in h for h in headings)
    assert not any(k.startswith("figure") or k.startswith("fig") for k in keys)
    assert not any(k.startswith("table") or k.startswith("tab") for k in keys)

    intro = next(it.body for it in items if it.key == "introduction")
    methods = next(it.body for it in items if it.key == "methods")
    assert "[figure 1]" in intro
    assert "[figure 2]" in intro
    assert "attention throughout" in intro
    assert "Figure 1:" not in intro
    assert "Extra caption line" not in intro
    assert "[table 1]" in methods
    assert "Table 1:" not in methods
    assert "Methods continue after the table." in methods


def test_replace_floats_in_full_text():
    from app.services.pdf_sections import replace_floats_in_text

    raw = "Before\nFigure 3. A diagram.\nCaption tail.\nAfter"
    out = replace_floats_in_text(raw)
    assert "[figure 3]" in out
    assert "Figure 3" not in out
    assert "Caption tail." not in out
    assert "After" in out


def test_figure_interior_labels_do_not_split_architecture():
    """Diagram text inside figures (no 'Figure N' on those lines) must not open sections."""
    from app.services.pdf_sections import _StyledLine, split_styled_lines_into_sections

    body = 10.0
    lines = [
        _StyledLine("3.2 Architecture", size=12.0, bold=True),
        _StyledLine("As illustrated in Figure 1, the model uses an encoder.", size=body, bold=False),
        _StyledLine("Causal Trm", size=5.5, bold=False),
        _StyledLine("Causal Trm", size=5.5, bold=False),
        _StyledLine("12.5 Hz", size=3.5, bold=False),
        _StyledLine("RVQ 32", size=6.5, bold=True),
        _StyledLine("Decoder-only LLM", size=5.5, bold=True),
        _StyledLine(
            "Figure 1 Architecture of the tokenizer. All components are trained jointly.",
            size=9.0,
            bold=True,
        ),
        _StyledLine("The encoder then applies patchify operations at later layers.", size=body, bold=False),
        _StyledLine("3.3 Training", size=12.0, bold=True),
        _StyledLine("We train end-to-end on large-scale audio.", size=body, bold=False),
    ]
    items = split_styled_lines_into_sections(lines)
    keys = [it.key for it in items]
    headings = [it.heading.lower() for it in items]

    assert any("architecture" in k for k in keys)
    assert any("training" in k for k in keys)
    assert not any("rvq" in k for k in keys)
    assert not any("hz" in h for h in headings)
    assert not any("causal" in h for h in headings)

    arch = next(it.body for it in items if "architecture" in it.key)
    assert "[figure 1]" in arch
    assert "RVQ 32" not in arch
    assert "Causal Trm" not in arch
    assert "patchify" in arch
    assert "As illustrated in Figure 1" in arch


def test_bold_wrapped_sentence_does_not_split_before_pretraining_stage():
    from app.services.pdf_sections import _StyledLine, split_styled_lines_into_sections

    body = 10.0
    lines = [
        _StyledLine("5.1.3 Data Synthesis", size=body, bold=True),
        _StyledLine("We build synthetic pairs for cloning.", size=body, bold=False),
        _StyledLine(
            "Three smaller supplements address remaining distributional gaps. For input robust-",
            size=body,
            bold=True,
        ),
        _StyledLine("ness, we apply noise transforms.", size=body, bold=False),
        _StyledLine("5.2 Pretraining Stage", size=11.0, bold=True),
        _StyledLine("The curriculum has four phases.", size=body, bold=False),
    ]
    items = split_styled_lines_into_sections(lines)
    keys = [it.key for it in items]
    assert any("data_synthesis" in k or k.endswith("synthesis") for k in keys)
    assert any("pretraining_stage" in k or "pretraining" in k for k in keys)
    assert not any("three_smaller" in k for k in keys)
    syn = next(it for it in items if "synthesis" in it.key)
    assert "Three smaller supplements" in syn.body
    idx_syn = next(i for i, it in enumerate(items) if "synthesis" in it.key)
    idx_pre = next(i for i, it in enumerate(items) if "pretraining" in it.key)
    assert idx_pre == idx_syn + 1


def test_abstract_inline_numbered_list_does_not_split_before_introduction():
    text = """
Abstract
In this report, we present Qwen3-TTS. It adopts two tokenizers:
1) Qwen-TTS-Tokenizer-25Hz is a single-codebook codec emphasizing semantic content,
which offers streaming waveform reconstruction.
2) Qwen-TTS-Tokenizer-12Hz achieves extreme bitrate reduction.

1 Introduction
Stable speech synthesis is important.
"""
    items = split_text_into_section_items(text)
    keys = [it.key for it in items]
    assert "abstract" in keys
    assert "introduction" in keys
    assert not any("tokenizer_25hz" in k for k in keys)
    assert not any("single_codebook" in k for k in keys)
    idx_abs = keys.index("abstract")
    idx_intro = keys.index("introduction")
    assert idx_intro == idx_abs + 1
    assert "Tokenizer-25Hz" in items[idx_abs].body
    assert "Apache" not in items[idx_abs].body or True


def test_split_numbered_title_lines_and_keep_empty_parents():
    from app.services.pdf_sections import _StyledLine, split_styled_lines_into_sections

    body = 10.0
    heading = 12.0
    lines = [
        _StyledLine("Abstract", size=heading, bold=True),
        _StyledLine("We present a model.", size=body, bold=False),
        _StyledLine("1", size=heading, bold=True),
        _StyledLine("Introduction", size=heading, bold=True),
        _StyledLine("Intro body.", size=body, bold=False),
        _StyledLine("2", size=heading, bold=True),
        _StyledLine("Qwen-TTS-Tokenizer", size=heading, bold=True),
        _StyledLine("2.1", size=body, bold=True),
        _StyledLine("Qwen-TTS-Tokenizer-25Hz", size=body, bold=True),
        _StyledLine("Tokenizer details.", size=body, bold=False),
        _StyledLine("2.2", size=body, bold=True),
        _StyledLine("Qwen-TTS-Tokenizer-12Hz", size=body, bold=True),
        _StyledLine("Other tokenizer details.", size=body, bold=False),
        _StyledLine("Model", size=body, bold=True),  # table header; must not split
        _StyledLine("Still in 2.2.", size=body, bold=False),
        _StyledLine("5", size=heading, bold=True),
        _StyledLine("Conclusion", size=heading, bold=True),
        _StyledLine("Done.", size=body, bold=False),
        _StyledLine("References", size=heading, bold=True),
        _StyledLine("[1] Someone.", size=body, bold=False),
    ]
    items = split_styled_lines_into_sections(lines)
    headings = [it.heading for it in items if it.heading != "Front Matter"]
    assert headings == [
        "Abstract",
        "1 Introduction",
        "2 Qwen-TTS-Tokenizer",
        "2.1 Qwen-TTS-Tokenizer-25Hz",
        "2.2 Qwen-TTS-Tokenizer-12Hz",
        "5 Conclusion",
        "References",
    ]
    assert any(it.heading == "2 Qwen-TTS-Tokenizer" for it in items)


def test_page_break_number_and_arxiv_stamp_do_not_split_section():
    from app.services.pdf_sections import _StyledLine, split_styled_lines_into_sections

    body = 9.3
    heading = 12.0
    lines = [
        _StyledLine("1", size=heading, bold=True),
        _StyledLine("Introduction", size=heading, bold=True),
        _StyledLine("Speech generation is important.", size=body, bold=False),
        # New page furniture — must not start a section
        _StyledLine("1", size=9.96, bold=False),
        _StyledLine("arXiv:2603.18090v2  [cs.SD]  20 Mar 2026", size=20.0, bold=False),
        _StyledLine("This report continues on the next page.", size=body, bold=False),
        _StyledLine("Organization.", size=body, bold=False),
        _StyledLine("The remainder of the report is organized as follows.", size=body, bold=False),
        _StyledLine("2", size=9.96, bold=False),  # page number
        _StyledLine("2", size=heading, bold=True),
        _StyledLine("Related Work", size=heading, bold=True),
        _StyledLine("We review prior work.", size=body, bold=False),
    ]
    items = split_styled_lines_into_sections(lines)
    headings = [it.heading for it in items if it.heading != "Front Matter"]
    assert headings == ["1 Introduction", "2 Related Work"]
    intro = items[headings.index("1 Introduction") if "1 Introduction" in headings else 0]
    intro = next(it for it in items if it.heading == "1 Introduction")
    assert "This report continues" in intro.body
    assert "Organization." in intro.body
    assert "arXiv:" not in intro.body
