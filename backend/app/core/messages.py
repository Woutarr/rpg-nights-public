"""
Internationalized error messages for API responses.
"""
from typing import Optional

MESSAGES = {
    "invalid_credentials": {
        "en": "Invalid email or password",
        "fr": "Email ou mot de passe invalide",
    },
    "account_deactivated": {
        "en": "Your account has been deactivated. Contact the administrator.",
        "fr": "Votre compte a été désactivé. Contactez l'administrateur.",
    },
    "email_not_verified": {
        "en": "Email not verified. Please check your inbox.",
        "fr": "Email non vérifié. Veuillez vérifier votre boîte de réception.",
    },
    "not_authenticated": {
        "en": "Not authenticated",
        "fr": "Non authentifié",
    },
    "forbidden": {
        "en": "Access denied",
        "fr": "Accès refusé",
    },
}


def get_message(key: str, locale: str = "en", **kwargs) -> str:
    translations = MESSAGES.get(key, {})
    message = translations.get(locale) or translations.get("en") or key
    if kwargs:
        return message.format(**kwargs)
    return message