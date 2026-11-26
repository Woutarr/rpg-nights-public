"""Messaging secret encryption tests."""
from app.core.crypto import decrypt_secret, encrypt_secret


def test_encrypt_round_trip():
    plain = "https://discord.com/api/webhooks/1/secret-token"
    enc = encrypt_secret(plain)
    assert enc != plain
    assert decrypt_secret(enc) == plain