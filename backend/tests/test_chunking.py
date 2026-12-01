from app.ingest import chunk_document, clean_pages, count_tokens, paragraphs


def pages():
    para = ("Northbeam Cloud Enterprise tier guarantees 99.95% monthly uptime with service credits. " * 12).strip()
    return [f"Header line\n\n# Enterprise SLA\n\n{para}\n\nFooter - Sample document",
            f"Header line\n\n## Recovery\n\nRPO is 15 minutes and RTO is 1 hour.\n\n{para}\n\nFooter - Sample document",
            "Header line\n\n## Residency\n\nData can be kept in the EU, US or APJ.\n\nFooter - Sample document"]


def test_clean_removes_repeated_headers_and_footers():
    cleaned = clean_pages(pages())
    assert all("Header line" not in p and "Footer - Sample document" not in p for p in cleaned)
    assert "RPO is 15 minutes" in cleaned[1]


def test_paragraph_pages_start_at_one():
    paras = paragraphs(clean_pages(pages()))
    assert paras[0][1] == 1
    assert any(p == 3 and "Residency" in t for t, p in paras)


def test_children_are_small_and_keep_pages_and_parents():
    chunks = chunk_document(clean_pages(pages()), "spec.pdf")
    assert chunks, "no chunks"
    assert all(count_tokens(c["text"]) <= 300 * 1.2 for c in chunks)
    assert all(c["text"] in c["parent_text"] or c["text"][:40] in c["parent_text"] for c in chunks)
    assert {c["page"] for c in chunks} >= {1, 2, 3}
    assert len({c["id"] for c in chunks}) == len(chunks)


def test_chunk_ids_are_stable():
    a = [c["id"] for c in chunk_document(clean_pages(pages()), "spec.pdf")]
    b = [c["id"] for c in chunk_document(clean_pages(pages()), "spec.pdf")]
    assert a == b
