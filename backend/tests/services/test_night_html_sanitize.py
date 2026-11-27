from app.services.night.html_sanitize import sanitize_night_table_description


def test_sanitize_strips_script_tags():
    raw = "<p>Hello</p><script>alert(1)</script>"
    cleaned = sanitize_night_table_description(raw)
    assert cleaned is not None
    assert "<script>" not in cleaned
    assert "Hello" in cleaned
