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
        "app_name": "RPG Nights",
        "footer_text": "This email was sent by RPG Nights. Please do not reply to this email.",
        "email_verification_subject": "Verify your email address",
        "email_verification_greeting": "Welcome to RPG Nights!",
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
        "password_changed_closing": "The RPG Nights Team",
        "password_reset_subject": "Reset your password",
        "password_reset_greeting": "Password Reset Request",
        "password_reset_hello": "Hello",
        "password_reset_intro": "We received a request to reset your password. Click the button below to create a new password.",
        "password_reset_action": "Reset my password",
        "password_reset_important": "Important",
        "password_reset_expiration": "This link will expire in 1 hour. If you did not request a password reset, you can safely ignore this email.",
        "password_reset_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "password_reset_closing": "The RPG Nights Team",
        "user_invite_subject": "You're invited to RPG Nights",
        "user_invite_greeting": "Welcome to RPG Nights",
        "user_invite_hello": "Hello",
        "user_invite_intro": "An administrator created an account for you. Set your password to activate it and start booking club nights.",
        "user_invite_action": "Accept invitation",
        "user_invite_important": "Important",
        "user_invite_expiration": "This link will expire in 7 days. If you were not expecting this, you can ignore this email.",
        "user_invite_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "user_invite_closing": "The RPG Nights Team",
        "superadmin_created_subject": "You have been given super admin access",
        "superadmin_created_greeting": "Super admin account created",
        "superadmin_created_hello": "Hello",
        "superadmin_created_intro": "A super admin account has been created for you on RPG Nights. Sign in with the password your administrator gave you; you will be asked to choose a new password.",
        "superadmin_created_action": "Sign in",
        "superadmin_created_link_instruction": "If the button doesn't work, copy and paste this link into your browser:",
        "superadmin_created_closing": "The RPG Nights Team",
        "night_hello": "Hello",
        "night_table_label": "Table",
        "night_when_label": "When",
        "night_where_label": "Where",
        "night_view_table": "View table",
        "night_closing": "See you at the table!",
        "night_calendar_attachment_add": "A calendar file (club-night.ics) is attached so you can add this session to your calendar.",
        "night_calendar_attachment_cancel": "A calendar file (club-night.ics) is attached so you can remove this session from your calendar.",
        "booking_confirmed_subject": "Your seat is confirmed",
        "booking_confirmed_greeting": "Booking confirmed",
        "booking_confirmed_intro": "You have a confirmed seat at the following club night table.",
        "booking_waitlisted_subject": "You are on the waitlist",
        "booking_waitlisted_greeting": "Waitlist",
        "booking_waitlisted_intro": "The table is full. You have been added to the waitlist and will be promoted if a seat opens.",
        "booking_promoted_subject": "A seat opened — you are in!",
        "booking_promoted_greeting": "Promoted from waitlist",
        "booking_promoted_intro": "A seat became available and you are now confirmed for this table.",
        "booking_promoted_gm_subject": "Waitlist promotion",
        "booking_promoted_gm_greeting": "Player promoted",
        "booking_promoted_gm_intro": "{player_name} was promoted from the waitlist to a confirmed seat on your table.",
        "series_cancelled_gm_subject": "Club night cancelled",
        "series_cancelled_gm_greeting": "Table cancelled",
        "series_cancelled_gm_intro": "The club nights this table belonged to have ended, so your table has been cancelled.",
        "series_cancelled_gm_subject": "Club night cancelled",
        "series_cancelled_gm_greeting": "Table cancelled",
        "series_cancelled_gm_intro": "The club nights this table belonged to have ended, so your table has been cancelled.",
        "booking_cancelled_gm_subject": "Player cancelled",
        "booking_cancelled_gm_greeting": "Booking cancelled",
        "booking_cancelled_gm_intro": "{player_name} cancelled their booking on your table.",
        "table_cancelled_subject": "Table cancelled",
        "table_cancelled_greeting": "Table cancelled",
        "table_cancelled_intro": "The following club night table has been cancelled. Your booking is no longer active.",
        "occurrence_cancelled_subject": "Club night cancelled",
        "occurrence_cancelled_greeting": "Night cancelled",
        "occurrence_cancelled_intro": "The following club night occurrence has been cancelled. Related tables and bookings are no longer active.",
        "co_gm_invited_subject": "Co-GM invitation",
        "co_gm_invited_greeting": "Co-GM invitation",
        "co_gm_invited_intro": "{inviter_name} invited you to co-host the table below. Open the session to accept or decline.",
        "discussion_post_subject": "New message on your table",
        "discussion_post_greeting": "Discussion update",
        "discussion_post_intro": "{author_name} posted: “{message_preview}”",
        "discussion_digest_subject": "New messages in your table discussion",
        "discussion_digest_greeting": "Discussion update",
        "discussion_digest_intro": "There are new messages in the discussion for the session below. Open the table to read them.",
    },
    "nl": {
        "app_name": "RPG Nights",
        "superadmin_created_subject": "Superbeheerdersrechten toegekend",
        "superadmin_created_greeting": "Superbeheerdersaccount aangemaakt",
        "superadmin_created_hello": "Hallo",
        "superadmin_created_intro": "Er is een superbeheerdersaccount voor je aangemaakt op RPG Nights. Log in met het wachtwoord dat je beheerder je heeft gegeven; je wordt gevraagd een nieuw wachtwoord te kiezen.",
        "superadmin_created_action": "Inloggen",
        "superadmin_created_link_instruction": "Als de knop niet werkt, kopieer dan deze link in je browser:",
        "superadmin_created_closing": "Het RPG Nights-team",
        "footer_text": "Deze e-mail is verzonden door RPG Nights. Reageer niet op dit bericht.",
        "night_hello": "Hallo",
        "night_table_label": "Tafel",
        "night_when_label": "Wanneer",
        "night_where_label": "Waar",
        "night_view_table": "Bekijk tafel",
        "night_closing": "Tot op de clubavond!",
        "night_calendar_attachment_add": "Er is een agenda-bestand (club-night.ics) bijgevoegd om deze sessie aan je agenda toe te voegen.",
        "night_calendar_attachment_cancel": "Er is een agenda-bestand (club-night.ics) bijgevoegd om deze sessie uit je agenda te verwijderen.",
        "booking_confirmed_subject": "Je plaats is bevestigd",
        "booking_confirmed_greeting": "Reservering bevestigd",
        "booking_confirmed_intro": "Je hebt een bevestigde plaats aan de volgende tafel.",
        "booking_waitlisted_subject": "Je staat op de wachtlijst",
        "booking_waitlisted_greeting": "Wachtlijst",
        "booking_waitlisted_intro": "De tafel is vol. Je staat op de wachtlijst en wordt bevorderd als er een plaats vrijkomt.",
        "booking_promoted_subject": "Er is een plaats vrij — je bent binnen!",
        "booking_promoted_greeting": "Van wachtlijst naar bevestigd",
        "booking_promoted_intro": "Er is een plaats vrijgekomen; je reservering is nu bevestigd.",
        "booking_promoted_gm_subject": "Wachtlijstpromotie",
        "booking_promoted_gm_greeting": "Speler bevorderd",
        "booking_promoted_gm_intro": "{player_name} is van de wachtlijst naar een bevestigde plaats op jouw tafel.",
        "series_cancelled_gm_subject": "Clubavond geannuleerd",
        "series_cancelled_gm_greeting": "Tafel geannuleerd",
        "series_cancelled_gm_intro": "De clubavonden waar deze tafel bij hoorde zijn gestopt, dus je tafel is geannuleerd.",
        "series_cancelled_gm_subject": "Clubavond geannuleerd",
        "series_cancelled_gm_greeting": "Tafel geannuleerd",
        "series_cancelled_gm_intro": "De clubavonden waar deze tafel bij hoorde zijn gestopt, dus je tafel is geannuleerd.",
        "booking_cancelled_gm_subject": "Speler geannuleerd",
        "booking_cancelled_gm_greeting": "Reservering geannuleerd",
        "booking_cancelled_gm_intro": "{player_name} heeft de reservering voor jouw tafel geannuleerd.",
        "co_gm_invited_subject": "Uitnodiging als co-GM",
        "co_gm_invited_greeting": "Co-GM uitnodiging",
        "co_gm_invited_intro": "{inviter_name} nodigt je uit om mee te hosten aan onderstaande tafel. Open de sessie om te accepteren of af te wijzen.",
        "discussion_post_subject": "Nieuw bericht op je tafel",
        "discussion_post_greeting": "Discussie",
        "discussion_post_intro": "{author_name} schreef: “{message_preview}”",
        "discussion_digest_subject": "Nieuwe berichten in je tafeldiscussie",
        "discussion_digest_greeting": "Discussie",
        "discussion_digest_intro": "Er zijn nieuwe berichten in de discussie voor onderstaande sessie. Open de tafel om ze te lezen.",
        "table_cancelled_subject": "Tafel geannuleerd",
        "table_cancelled_greeting": "Tafel geannuleerd",
        "table_cancelled_intro": "Deze tafel is geannuleerd. Je reservering is niet meer actief.",
        "occurrence_cancelled_subject": "Clubavond geannuleerd",
        "occurrence_cancelled_greeting": "Avond geannuleerd",
        "occurrence_cancelled_intro": "Deze clubavond is geannuleerd. Tafels en reserveringen zijn niet meer actief.",
    },
    "fr": {
        "app_name": "RPG Nights",
        "footer_text": "Cet e-mail a été envoyé par RPG Nights. Merci de ne pas y répondre.",
        "email_verification_subject": "Vérifiez votre adresse e-mail",
        "email_verification_greeting": "Bienvenue sur RPG Nights !",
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
        "password_changed_closing": "L'équipe RPG Nights",
        "password_reset_subject": "Réinitialisez votre mot de passe",
        "password_reset_greeting": "Demande de réinitialisation",
        "password_reset_hello": "Bonjour",
        "password_reset_intro": "Nous avons reçu une demande de réinitialisation de mot de passe. Cliquez sur le bouton ci-dessous.",
        "password_reset_action": "Réinitialiser mon mot de passe",
        "password_reset_important": "Important",
        "password_reset_expiration": "Ce lien expire dans 1 heure. Si vous n'avez pas fait cette demande, ignorez cet e-mail.",
        "password_reset_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "password_reset_closing": "L'équipe RPG Nights",
        "user_invite_subject": "Invitation à RPG Nights",
        "user_invite_greeting": "Bienvenue sur RPG Nights",
        "user_invite_hello": "Bonjour",
        "user_invite_intro": "Un administrateur a créé un compte pour vous. Définissez votre mot de passe pour l'activer.",
        "user_invite_action": "Accepter l'invitation",
        "user_invite_important": "Important",
        "user_invite_expiration": "Ce lien expire dans 7 jours. Si vous n'attendiez pas ce message, ignorez-le.",
        "user_invite_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "user_invite_closing": "L'équipe RPG Nights",
        "superadmin_created_subject": "Accès super administrateur accordé",
        "superadmin_created_greeting": "Compte super administrateur créé",
        "superadmin_created_hello": "Bonjour",
        "superadmin_created_intro": "Un compte super administrateur a été créé pour vous sur RPG Nights. Connectez-vous avec le mot de passe fourni par votre administrateur ; un nouveau mot de passe vous sera demandé.",
        "superadmin_created_action": "Se connecter",
        "superadmin_created_link_instruction": "Si le bouton ne fonctionne pas, copiez-collez ce lien dans votre navigateur :",
        "superadmin_created_closing": "L'équipe RPG Nights",
        "night_hello": "Bonjour",
        "night_table_label": "Table",
        "night_when_label": "Quand",
        "night_where_label": "Où",
        "night_view_table": "Voir la table",
        "night_closing": "À bientôt autour de la table !",
        "night_calendar_attachment_add": "Un fichier calendrier (club-night.ics) est joint pour ajouter cette session à votre agenda.",
        "night_calendar_attachment_cancel": "Un fichier calendrier (club-night.ics) est joint pour retirer cette session de votre agenda.",
        "booking_confirmed_subject": "Votre place est confirmée",
        "booking_confirmed_greeting": "Réservation confirmée",
        "booking_confirmed_intro": "Vous avez une place confirmée à la table suivante.",
        "booking_waitlisted_subject": "Vous êtes sur liste d'attente",
        "booking_waitlisted_greeting": "Liste d'attente",
        "booking_waitlisted_intro": "La table est complète. Vous êtes sur la liste d'attente et serez promu si une place se libère.",
        "booking_promoted_subject": "Une place s'est libérée — vous êtes inscrit !",
        "booking_promoted_greeting": "Promotion depuis la liste d'attente",
        "booking_promoted_intro": "Une place s'est libérée ; votre réservation est maintenant confirmée.",
        "booking_promoted_gm_subject": "Promotion liste d'attente",
        "booking_promoted_gm_greeting": "Joueur promu",
        "booking_promoted_gm_intro": "{player_name} a été promu de la liste d'attente vers une place confirmée sur votre table.",
        "series_cancelled_gm_subject": "Soirée annulée",
        "series_cancelled_gm_greeting": "Table annulée",
        "series_cancelled_gm_intro": "Les soirées auxquelles cette table appartenait sont terminées : votre table a été annulée.",
        "series_cancelled_gm_subject": "Soirée annulée",
        "series_cancelled_gm_greeting": "Table annulée",
        "series_cancelled_gm_intro": "Les soirées auxquelles cette table appartenait sont terminées : votre table a été annulée.",
        "booking_cancelled_gm_subject": "Joueur annulé",
        "booking_cancelled_gm_greeting": "Réservation annulée",
        "booking_cancelled_gm_intro": "{player_name} a annulé sa réservation sur votre table.",
        "table_cancelled_subject": "Table annulée",
        "table_cancelled_greeting": "Table annulée",
        "table_cancelled_intro": "Cette table a été annulée. Votre réservation n'est plus active.",
        "occurrence_cancelled_subject": "Soirée annulée",
        "occurrence_cancelled_greeting": "Soirée annulée",
        "occurrence_cancelled_intro": "Cette soirée a été annulée. Les tables et réservations ne sont plus actives.",
        "discussion_digest_subject": "Nouveaux messages dans la discussion de votre table",
        "discussion_digest_greeting": "Discussion",
        "discussion_digest_intro": "Il y a de nouveaux messages dans la discussion de la session ci-dessous. Ouvrez la table pour les lire.",
    },
}


def night_calendar_attachment_note(
    locale: str, *, cancel: bool
) -> str:
    key = (
        "night_calendar_attachment_cancel"
        if cancel
        else "night_calendar_attachment_add"
    )
    return get_string(key, locale)


def get_string(key: str, locale: str = "en", **kwargs: Any) -> str:
    locale = locale if locale in EMAIL_STRINGS else "en"
    value = EMAIL_STRINGS[locale].get(key) or EMAIL_STRINGS["en"].get(key, key)
    if kwargs:
        return value.format(**kwargs)
    return value


def format_datetime(
    dt: datetime, locale: str = "en", tz_name: str | None = None
) -> tuple[str, str]:
    from zoneinfo import ZoneInfo

    if tz_name:
        dt = dt.astimezone(ZoneInfo(tz_name))
    if locale in ("fr", "nl"):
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


def render_superadmin_created(
    locale: str,
    login_url: str,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    return render_email_template(
        "superadmin_created",
        locale=locale,
        login_url=login_url,
        user_name=user_name,
        greeting=get_string("superadmin_created_greeting", locale),
        hello_text=get_string("superadmin_created_hello", locale),
        intro_text=get_string("superadmin_created_intro", locale),
        action_button_text=get_string("superadmin_created_action", locale),
        link_instruction=get_string("superadmin_created_link_instruction", locale),
        closing_text=get_string("superadmin_created_closing", locale),
        subject=get_string("superadmin_created_subject", locale),
    )


def render_user_invite(
    locale: str,
    invite_url: str,
    user_name: Optional[str] = None,
) -> tuple[str, str]:
    return render_email_template(
        "user_invite",
        locale=locale,
        invite_url=invite_url,
        user_name=user_name,
        greeting=get_string("user_invite_greeting", locale),
        hello_text=get_string("user_invite_hello", locale),
        intro_text=get_string("user_invite_intro", locale),
        action_button_text=get_string("user_invite_action", locale),
        important_text=get_string("user_invite_important", locale),
        expiration_text=get_string("user_invite_expiration", locale),
        link_instruction=get_string("user_invite_link_instruction", locale),
        closing_text=get_string("user_invite_closing", locale),
        subject=get_string("user_invite_subject", locale),
    )


def render_night_booking_email(
    template_key: str,
    locale: str,
    *,
    table_title: str,
    when_text: Optional[str] = None,
    where_text: Optional[str] = None,
    action_url: Optional[str] = None,
    user_name: Optional[str] = None,
    intro_extra: Optional[dict[str, Any]] = None,
    calendar_note: Optional[str] = None,
) -> tuple[str, str]:
    intro = get_string(f"{template_key}_intro", locale, **(intro_extra or {}))
    return render_email_template(
        "night_booking",
        locale=locale,
        subject=get_string(f"{template_key}_subject", locale),
        user_name=user_name,
        greeting=get_string(f"{template_key}_greeting", locale),
        hello_text=get_string("night_hello", locale),
        intro_text=intro,
        table_label=get_string("night_table_label", locale),
        table_title=table_title,
        when_label=get_string("night_when_label", locale),
        when_text=when_text,
        where_label=get_string("night_where_label", locale),
        where_text=where_text,
        action_url=action_url,
        action_button_text=get_string("night_view_table", locale) if action_url else None,
        calendar_note=calendar_note,
        closing_text=get_string("night_closing", locale),
    )