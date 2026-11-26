"""Discord webhook URL validation tests."""
from app.services.messaging.discord.webhook import mask_webhook_url, validate_webhook_url

VALID = (
    "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnop"
)


def test_validate_accepts_official_host():
    assert validate_webhook_url(VALID) is True


def test_validate_rejects_http():
    assert validate_webhook_url(VALID.replace("https://", "http://")) is False


def test_validate_rejects_wrong_host():
    assert validate_webhook_url("https://evil.com/api/webhooks/1/token") is False


def test_mask_hides_token():
    masked = mask_webhook_url(VALID)
    assert masked is not None
    assert "abcdefghij" not in masked
    assert "••••" in masked