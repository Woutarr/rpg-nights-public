"""
Email template rendering with i18n support.
"""
import os
from datetime import datetime
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)

EMAIL_STRINGS = {
    "en": {
        "app_name": "Structura Ludis",
        "footer_text": "This email was sent by Structura Ludis. Please do not reply to this email.",
        "email_verification_subject": "Verify your email address",
        "email_verification_greeting": "Welcome to Structura Ludis!",
        "email_verification_hello": "Hello",
        "email_verification_intro": "Thank you for signing up. Please verify your email address by clicking the button below.",
        "email_verification_action": "Verify my email",
        "email_verification_important": "Important",
        "email_verification_expiration": "This link will expire in 7 days. If you did not create an account, you can safely ignore this email.",
        "email_verification_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "email_verification_closing": "Thank you for joining us!",
        "email_change_subject": "Confirm your new email address",
        "email_change_greeting": "Email Change Request",
        "email_change_hello": "Hello",
        "email_change_intro": "You requested to change your email address to this one. Please confirm by clicking the button below.",
        "email_change_action": "Confirm new email",
        "email_change_important": "Important",
        "email_change_expiration": "This link will expire in 7 days. If you did not request this change, you can safely ignore this email.",
        "email_change_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "email_change_closing": "Thank you!",
        "password_changed_subject": "Your password has been changed",
        "password_changed_greeting": "Password Changed",
        "password_changed_hello": "Hello",
        "password_changed_intro": "Your password was successfully changed.",
        "password_changed_warning": "If you did not make this change, please contact support immediately and secure your account.",
        "password_changed_when": "Changed at",
        "password_changed_closing": "The Structura Ludis Team",
        "password_reset_subject": "Reset your password",
        "password_reset_greeting": "Password Reset Request",
        "password_reset_hello": "Hello",
        "password_reset_intro": "We received a request to reset your password. Click the button below to create a new password.",
        "password_reset_action": "Reset my password",
        "password_reset_important": "Important",
        "password_reset_expiration": "This link will expire in 1 hour. If you did not request a password reset, you can safely ignore this email.",
        "password_reset_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "password_reset_closing": "The Structura Ludis Team",
    },
    "fr": {
        "app_name": "Structura Ludis",
        "footer_text": "Cet e-mail a été envoyé par Structura Ludis. Merci de ne pas y répondre.",
        "email_verification_subject": "Vérifiez votre adresse e-mail",
        "email_verification_greeting": "Bienvenue sur Structura Ludis !",
        "email_verification_hello": "Bonjour",
        "email_verification_intro": "Merci pour votre inscription. Veuillez vérifier votre adresse e-mail en cliquant sur le bouton ci-dessous.",
        "email_verification_action": "Vérifier mon e-mail",
        "email_verification_important": "Important",
        "email_verification_expiration": "Ce lien expire dans 7 jours. Si vous n'avez pas créé de compte, ignorez cet e-mail.",
        "email_verification_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "email_verification_closing": "Merci de nous rejoindre !",
        "email_change_subject": "Confirmez votre nouvelle adresse e-mail",
        "email_change_greeting": "Demande de changement d'e-mail",
        "email_change_hello": "Bonjour",
        "email_change_intro": "Vous avez demandé à utiliser cette adresse e-mail. Confirmez en cliquant sur le bouton ci-dessous.",
        "email_change_action": "Confirmer le nouvel e-mail",
        "email_change_important": "Important",
        "email_change_expiration": "Ce lien expire dans 7 jours. Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail.",
        "email_change_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "email_change_closing": "Merci !",
        "password_changed_subject": "Votre mot de passe a été modifié",
        "password_changed_greeting": "Mot de passe modifié",
        "password_changed_hello": "Bonjour",
        "password_changed_intro": "Votre mot de passe a été modifié avec succès.",
        "password_changed_warning": "Si vous n'êtes pas à l'origine de ce changement, contactez le support immédiatement.",
        "password_changed_when": "Modifié le",
        "password_changed_closing": "L'équipe Structura Ludis",
        "password_reset_subject": "Réinitialisez votre mot de passe",
        "password_reset_greeting": "Demande de réinitialisation",
        "password_reset_hello": "Bonjour",
        "password_reset_intro": "Nous avons reçu une demande de réinitialisation de mot de passe. Cliquez sur le bouton ci-dessous.",
        "password_reset_action": "Réinitialiser mon mot de passe",
        "password_reset_important": "Important",
        "password_reset_expiration": "Ce lien expire dans 1 heure. Si vous n'avez pas fait cette demande, ignorez cet e-mail.",
        "password_reset_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "password_reset_closing": "L'équipe Structura Ludis",
    },
}


def get_string(key: str, locale: str = "en", **kwargs: Any) -> str:
    locale = locale if locale in EMAIL_STRINGS else "en"
    value = EMAIL_STRINGS[locale].get(key) or EMAIL_STRINGS["en"].get(key, key)
    if kwargs:
        return value.format(**kwargs)
    return value


def format_datetime(dt: datetime, locale: str = "en") -> tuple[str, str]:
    if locale == "fr":
        return dt.strftime("%d/%m/%Y"), dt.strftime("%H:%M")
    return dt.strftime("%B %d, %Y"), dt.strftime("%I:%M %p")


def render_email_template(
    template_name: str,
    locale: str = "en",
    **context: Any,
) -> tuple[str, str]:
    template = _env.get_template(f"email/{template_name}.html")
    full_context = {
        "locale": locale,
        "app_name": get_string("app_name", locale),
        "footer_text": get_string("footer_text", locale),
        **context,
    }
    html = template.render(**full_context)
    subject = context.get("subject", get_string(f"{template_name}_subject", locale, **context))
    return subject, html


def render_email_verification(
    locale: str,
    verification_url: str,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    return render_email_template(
        "email_verification",
        locale=locale,
        verification_url=verification_url,
        user_name=user_name,
        greeting=get_string("email_verification_greeting", locale),
        hello_text=get_string("email_verification_hello", locale),
        intro_text=get_string("email_verification_intro", locale),
        action_button_text=get_string("email_verification_action", locale),
        important_text=get_string("email_verification_important", locale),
        expiration_text=get_string("email_verification_expiration", locale),
        link_instruction=get_string("email_verification_link_instruction", locale),
        closing_text=get_string("email_verification_closing", locale),
    )


def render_email_change(
    locale: str,
    verification_url: str,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    return render_email_template(
        "email_change",
        locale=locale,
        verification_url=verification_url,
        user_name=user_name,
        greeting=get_string("email_change_greeting", locale),
        hello_text=get_string("email_change_hello", locale),
        intro_text=get_string("email_change_intro", locale),
        action_button_text=get_string("email_change_action", locale),
        important_text=get_string("email_change_important", locale),
        expiration_text=get_string("email_change_expiration", locale),
        link_instruction=get_string("email_change_link_instruction", locale),
        closing_text=get_string("email_change_closing", locale),
    )


def render_password_changed(
    locale: str,
    changed_at: datetime,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    date_str, time_str = format_datetime(changed_at, locale)
    return render_email_template(
        "password_changed",
        locale=locale,
        user_name=user_name,
        changed_at=f"{date_str} {time_str}",
        greeting=get_string("password_changed_greeting", locale),
        hello_text=get_string("password_changed_hello", locale),
        intro_text=get_string("password_changed_intro", locale),
        warning_text=get_string("password_changed_warning", locale),
        when_label=get_string("password_changed_when", locale),
        closing_text=get_string("password_changed_closing", locale),
    )


def render_password_reset(
    locale: str,
    reset_url: str,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    return render_email_template(
        "password_reset",
        locale=locale,
        reset_url=reset_url,
        user_name=user_name,
        greeting=get_string("password_reset_greeting", locale),
        hello_text=get_string("password_reset_hello", locale),
        intro_text=get_string("password_reset_intro", locale),
        action_button_text=get_string("password_reset_action", locale),
        important_text=get_string("password_reset_important", locale),
        expiration_text=get_string("password_reset_expiration", locale),
        link_instruction=get_string("password_reset_link_instruction", locale),
        closing_text=get_string("password_reset_closing", locale),
    )