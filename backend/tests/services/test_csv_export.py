from app.services.csv_export import rows_to_csv_bytes


def test_rows_to_csv_bytes_includes_bom_and_header():
    body = rows_to_csv_bytes(["a", "b"], [["x", "y"]])
    text = body.decode("utf-8")
    assert text.startswith("\ufeff")
    assert "a,b" in text
    assert "x,y" in text


def test_rows_to_csv_bytes_escapes_commas():
    body = rows_to_csv_bytes(["name"], [['say "hi", friend']])
    text = body.decode("utf-8")
    assert '"say ""hi"", friend"' in text