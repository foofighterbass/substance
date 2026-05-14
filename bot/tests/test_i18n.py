from bot.i18n import t


def test_known_key_returns_string() -> None:
    s = t("start_welcome")
    assert isinstance(s, str)
    assert "ФЗ-152" in s
    assert "[missing" not in s


def test_unknown_key_returns_marker() -> None:
    s = t("definitely_missing_key_zzzzzz")
    assert s == "[missing: definitely_missing_key_zzzzzz]"
