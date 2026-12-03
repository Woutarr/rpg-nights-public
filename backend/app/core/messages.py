"""
Internationalized error messages for API responses.
"""
from typing import Optional

MESSAGES = {
    "invalid_credentials": {
        "en": "Invalid email or password",
        "nl": "Ongeldig e-mailadres of wachtwoord",
    },
    "account_deactivated": {
        "en": "Your account has been deactivated. Contact the administrator.",
        "nl": "Je account is gedeactiveerd. Neem contact op met de beheerder.",
    },
    "email_not_verified": {
        "en": "Email not verified. Please check your inbox.",
        "nl": "E-mail niet geverifieerd. Controleer je inbox.",
    },
    "not_authenticated": {
        "en": "Not authenticated",
        "nl": "Niet ingelogd",
    },
    "forbidden": {
        "en": "Access denied",
        "nl": "Toegang geweigerd",
    },
}


def get_message(key: str, locale: str = "en", **kwargs) -> str:
    translations = MESSAGES.get(key, {})
    message = translations.get(locale) or translations.get("en") or key
    if kwargs:
        return message.format(**kwargs)
    return message