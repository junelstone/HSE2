from datetime import datetime, timedelta

from hse_app import legal, scoring, storage
from hse_app.checklists import load_library
from hse_app.pdf_report import build_pdf


def test_every_legal_page_renders_in_both_languages():
    settings = legal.load_settings()
    for page in legal.PAGES:
        for lang in ("fr", "en"):
            text = legal.render(page, lang, settings)
            assert text.startswith("# ")
            assert "{" not in text  # every placeholder was filled or bracketed


def test_empty_settings_show_as_brackets_and_filled_ones_appear():
    settings = dict(legal.load_settings(), publisher="", email="contact@example.com")
    text = legal.render("privacy", "en", settings)
    assert "[publisher]" in text
    assert "contact@example.com" in text
    assert "publisher" in legal.missing_settings(settings)


def test_retention_defaults():
    assert legal.retention({}) == (30, 5)
    assert legal.retention({"draft_retention_days": 10, "report_retention_years": 2}) == (10, 2)


def test_purge_expired_and_activity_log(tmp_path):
    db = tmp_path / "r.db"
    sections = load_library().sections_for("production")
    item = sections[0].items[0]
    insp = {"lang": "fr", "site": "S", "inspectors": "Ann", "results": {item.id: {
        "status": scoring.NON_CONFORM, "action": "Fix", "owner": "Bob"}}}
    old_id = storage.save_inspection(insp, sections, b"%PDF", path=db)
    new_id = storage.save_inspection(insp, sections, b"%PDF", path=db)
    storage.save_draft("old", {"x": 1}, path=db)
    storage.save_draft("new", {"x": 1}, path=db)
    long_ago = (datetime.now() - timedelta(days=6 * 365)).isoformat(timespec="seconds")
    month_ago = (datetime.now() - timedelta(days=31)).isoformat(timespec="seconds")
    with storage.connect(db) as conn:
        conn.execute("UPDATE inspections SET created_at = ? WHERE id = ?", (long_ago, old_id))
        conn.execute("UPDATE drafts SET updated_at = ? WHERE id = 'old'", (month_ago,))
    action = storage.open_actions(path=db)[0]
    storage.close_action(action["id"], path=db, closed_by="Cy", note="done")

    events = [e["event"] for e in storage.activity(path=db)]
    assert events == ["action_closed", "inspection_saved", "inspection_saved"]

    deleted = storage.purge_expired(30, 5, path=db)
    assert deleted["drafts"] == 1 and deleted["inspections"] == 1
    assert [r["id"] for r in storage.list_inspections(path=db)] == [new_id]
    assert storage.load_draft("new", path=db) and not storage.load_draft("old", path=db)
    assert all(r["inspection_id"] == new_id for r in storage.all_results(path=db))


def test_pdf_carries_disclaimer():
    import zlib, re
    sections = load_library().sections_for("drilling")
    pdf = build_pdf({"lang": "en", "results": {}}, sections, "Drilling")
    text = b"".join(zlib.decompress(m) for m in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S)
                    if m[:2] in (b"x\x9c", b"x\xda"))
    assert b"not a certification" in text
