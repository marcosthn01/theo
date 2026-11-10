"""Alle Einstellungen kommen aus Umgebungsvariablen (beim Hoster eintragen)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _flag(name: str, default: bool = False) -> bool:
    value = _env(name)
    if not value:
        return default
    return value.lower() in {"1", "true", "ja", "yes", "on"}


@dataclass
class ImapKonto:
    name: str
    adresse: str
    passwort: str
    imap_host: str
    smtp_host: str
    imap_port: int = 993
    smtp_port: int = 465


@dataclass
class Settings:
    # Kern
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    token: str = field(default_factory=lambda: _env("ASSISTENT_TOKEN"))
    name: str = field(default_factory=lambda: _env("ASSISTENT_NAME", "Theo"))
    model: str = field(default_factory=lambda: _env("ASSISTENT_MODELL", "claude-haiku-5-5"))
    effort: str = field(default_factory=lambda: _env("ASSISTENT_EFFORT", "low"))
    schnell: bool = field(default_factory=lambda: _flag("ASSISTENT_SCHNELL"))
    websuche: bool = field(default_factory=lambda: _flag("ASSISTENT_WEBSUCHE", True))
    zeitzone: str = field(default_factory=lambda: _env("ASSISTENT_ZEITZONE", "Europe/Berlin"))
    stadt: str = field(default_factory=lambda: _env("ASSISTENT_STADT"))
    zuhause: str = field(default_factory=lambda: _env("ASSISTENT_ZUHAUSE"))
    nutzername: str = field(default_factory=lambda: _env("ASSISTENT_NUTZERNAME"))
    daten_ordner: str = field(default_factory=lambda: _env("ASSISTENT_DATEN", "daten"))
    # Wie lange Siri höchstens auf eine Antwort wartet, bevor sie nachgeschickt wird.
    siri_budget_s: float = field(default_factory=lambda: float(_env("ASSISTENT_SIRI_SEKUNDEN", "20")))
    # Nach so vielen Minuten Pause beginnt ein neues Gespräch.
    gespraech_minuten: float = field(default_factory=lambda: float(_env("ASSISTENT_GESPRAECH_MINUTEN", "10")))
    oepnv_api: str = field(default_factory=lambda: _env("ASSISTENT_OEPNV_API", "https://v6.db.transport.rest"))

    # Google (Kalender, Gmail, Aufgaben, Kontakte)
    google_client_id: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_ID"))
    google_client_secret: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_SECRET"))
    google_refresh_token: str = field(default_factory=lambda: _env("GOOGLE_REFRESH_TOKEN"))
    gmail_aktiv: bool = field(default_factory=lambda: _flag("GMAIL_AKTIV", True))

    # Yahoo / beliebiges IMAP-Postfach
    imap_adresse: str = field(default_factory=lambda: _env("IMAP_ADRESSE"))
    imap_passwort: str = field(default_factory=lambda: _env("IMAP_PASSWORT"))
    imap_host: str = field(default_factory=lambda: _env("IMAP_HOST", "imap.mail.yahoo.com"))
    smtp_host: str = field(default_factory=lambda: _env("SMTP_HOST", "smtp.mail.yahoo.com"))
    imap_name: str = field(default_factory=lambda: _env("IMAP_NAME", "yahoo"))

    # WhatsApp (Meta-Brille)
    wa_token: str = field(default_factory=lambda: _env("WHATSAPP_TOKEN"))
    wa_phone_number_id: str = field(default_factory=lambda: _env("WHATSAPP_PHONE_NUMBER_ID"))
    wa_app_secret: str = field(default_factory=lambda: _env("WHATSAPP_APP_SECRET"))
    wa_verify_token: str = field(default_factory=lambda: _env("WHATSAPP_VERIFY_TOKEN"))
    wa_meine_nummer: str = field(default_factory=lambda: _env("WHATSAPP_MEINE_NUMMER"))
    wa_api_version: str = field(default_factory=lambda: _env("WHATSAPP_API_VERSION", "v21.0"))

    # Push (App „ntfy“): verspätete Antworten und Erinnerungen
    ntfy_topic: str = field(default_factory=lambda: _env("NTFY_TOPIC"))
    ntfy_server: str = field(default_factory=lambda: _env("NTFY_SERVER", "https://ntfy.sh"))

    @property
    def google_aktiv(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.google_refresh_token)

    @property
    def whatsapp_aktiv(self) -> bool:
        return bool(self.wa_token and self.wa_phone_number_id and self.wa_meine_nummer)

    @property
    def imap_konto(self) -> ImapKonto | None:
        if not (self.imap_adresse and self.imap_passwort):
            return None
        return ImapKonto(
            name=self.imap_name,
            adresse=self.imap_adresse,
            passwort=self.imap_passwort,
            imap_host=self.imap_host,
            smtp_host=self.smtp_host,
        )


def nur_ziffern(nummer: str) -> str:
    return "".join(ch for ch in nummer if ch.isdigit())
