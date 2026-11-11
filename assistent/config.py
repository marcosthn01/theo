"""Alle Einstellungen kommen aus Umgebungsvariablen (beim Hoster eintragen)."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _schluessel(name: str) -> str:
    """API-Schlüssel ohne mitkopierte Leerzeichen, Zeilenumbrüche, Anführungszeichen oder unsichtbare Zeichen.

    Ein einziges solches Zeichen (z. B. vom Kopieren am iPhone) lässt jede Anfrage als „nicht erreichbar“ scheitern.
    """
    return re.sub(r"[^\x21-\x7e]", "", os.environ.get(name, "")).strip("\"'`")


def _anthropic_schluessel() -> str:
    key = _schluessel("ANTHROPIC_API_KEY")
    # Das iPhone macht gern „Sk-ant-…“ daraus – der Anfang ist immer klein.
    if key[:7].lower() == "sk-ant-":
        key = "sk-ant-" + key[7:]
    return key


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
class Nutzer:
    """Eine Person, die Theo benutzt (du, Jenny, …). Alles hier ist pro Person getrennt."""

    id: str
    name: str
    token: str
    hauptnutzer: bool = False
    google_refresh_token: str = ""
    imap: ImapKonto | None = None
    ntfy_topic: str = ""
    whatsapp_nummer: str = ""
    zuhause: str = ""
    puls_url: str = ""
    puls_passwort: str = ""
    telefon: str = ""  # Handynummer, unter der Theo anruft bzw. Anrufe annimmt


def _ableiten(geheim: str, zweck: str, laenge: int = 24) -> str:
    return hmac.new(geheim.encode(), zweck.encode(), hashlib.sha256).hexdigest()[:laenge]


@dataclass
class Settings:
    # Kern
    anthropic_api_key: str = field(default_factory=lambda: _anthropic_schluessel())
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
    siri_budget_s: float = field(default_factory=lambda: float(_env("ASSISTENT_SIRI_SEKUNDEN", "12")))
    # Nach so vielen Minuten Pause beginnt ein neues Gespräch.
    gespraech_minuten: float = field(default_factory=lambda: float(_env("ASSISTENT_GESPRAECH_MINUTEN", "10")))
    oepnv_api: str = field(default_factory=lambda: _env("ASSISTENT_OEPNV_API", "https://v6.db.transport.rest"))
    # Öffentliche Adresse des Servers (Render setzt RENDER_EXTERNAL_URL automatisch)
    adresse: str = field(default_factory=lambda: _env("ASSISTENT_ADRESSE") or _env("RENDER_EXTERNAL_URL"))
    # iCloud-Link zum fertigen Siri-Kurzbefehl (fragt beim Hinzufügen nach dem persönlichen Schlüssel)
    kurzbefehl_link: str = field(default_factory=lambda: _env("ASSISTENT_KURZBEFEHL_LINK"))
    # Weitere Personen, z. B. "Jenny" oder "Jenny, Oma". Ihre Einstellungen: JENNY_GOOGLE_REFRESH_TOKEN usw.
    weitere_nutzer: str = field(default_factory=lambda: _env("ASSISTENT_WEITERE_NUTZER"))
    # Stimme: edge (gratis), openai, elevenlabs oder aus (dann liest Siri vor)
    stimme: str = field(default_factory=lambda: _env("ASSISTENT_STIMME", "auto"))
    google_tts_key: str = field(default_factory=lambda: _schluessel("GOOGLE_TTS_KEY"))
    google_stimme: str = field(default_factory=lambda: _env("GOOGLE_STIMME"))
    # Monatliche Grenze für die Google-Stimme (Gratis-Kontingent); darüber spricht die Ersatzstimme
    google_stimme_grenze: int = field(default_factory=lambda: int(_env("GOOGLE_STIMME_GRENZE", "900000")))
    openai_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY"))
    elevenlabs_key: str = field(default_factory=lambda: _env("ELEVENLABS_API_KEY"))
    openai_stimme: str = field(default_factory=lambda: _env("OPENAI_STIMME"))
    elevenlabs_stimme: str = field(default_factory=lambda: _env("ELEVENLABS_STIMME"))
    edge_stimme: str = field(default_factory=lambda: _env("EDGE_STIMME"))
    # Gesprächsmodus: nach jeder Antwort hört Theo wieder zu, bis du „danke“ o. Ä. sagst
    gespraechsmodus: bool = field(default_factory=lambda: _flag("ASSISTENT_GESPRAECHSMODUS", True))
    # Lernen: nach jeder Runde im Hintergrund merken, was Theo über dich gelernt hat
    lernen: bool = field(default_factory=lambda: _flag("ASSISTENT_LERNEN", True))
    # Mails an bekannte Kontakte ohne Rückfrage abschicken
    mail_direkt: bool = field(default_factory=lambda: _flag("ASSISTENT_MAIL_DIREKT", True))
    lern_modell: str = field(default_factory=lambda: _env("ASSISTENT_LERN_MODELL", "claude-haiku-5-5"))
    # Autopilot: Theo arbeitet selbstständig (voll = erledigt Routine selbst, melden = nur beobachten, aus)
    autonomie: str = field(default_factory=lambda: _env("ASSISTENT_AUTONOMIE", "voll").lower())
    autonom_minuten: float = field(default_factory=lambda: float(_env("ASSISTENT_AUTONOM_MINUTEN", "15")))
    abendbericht: str = field(default_factory=lambda: _env("ASSISTENT_ABENDBERICHT", "20:30"))
    # Telefon (Twilio): Theo ruft an und nimmt Anrufe an
    twilio_sid: str = field(default_factory=lambda: _schluessel("TWILIO_ACCOUNT_SID"))
    twilio_token: str = field(default_factory=lambda: _schluessel("TWILIO_AUTH_TOKEN"))
    twilio_nummer: str = field(default_factory=lambda: _env("TWILIO_NUMMER"))
    telefon_nummer: str = field(default_factory=lambda: _env("MEINE_TELEFONNUMMER"))
    # Echtzeit-Gespräch (Twilio ConversationRelay): reden wie mit einem Menschen, ins Wort fallen erlaubt
    telefon_echtzeit: bool = field(default_factory=lambda: _flag("TELEFON_ECHTZEIT", True))
    telefon_stimme: str = field(default_factory=lambda: _env("TELEFON_STIMME") or _env("GOOGLE_STIMME") or "de-DE-Chirp3-HD-Charon")
    telefon_stimme_anbieter: str = field(default_factory=lambda: _env("TELEFON_STIMME_ANBIETER", "Google"))
    telefon_erkennung: str = field(default_factory=lambda: _env("TELEFON_ERKENNUNG", "Deepgram"))
    telefon_erkennung_modell: str = field(default_factory=lambda: _env("TELEFON_ERKENNUNG_MODELL", "nova-3-general"))
    puls_url: str = field(default_factory=lambda: _env("PULS_URL"))
    puls_passwort: str = field(default_factory=lambda: _env("PULS_PASSWORT"))

    # Google (Kalender, Gmail, Aufgaben, Kontakte)
    google_client_id: str = field(default_factory=lambda: _schluessel("GOOGLE_CLIENT_ID"))
    google_client_secret: str = field(default_factory=lambda: _schluessel("GOOGLE_CLIENT_SECRET"))
    google_refresh_token: str = field(default_factory=lambda: _schluessel("GOOGLE_REFRESH_TOKEN"))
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
    wa_anzeige_nummer: str = field(default_factory=lambda: _env("WHATSAPP_THEO_NUMMER"))
    wa_api_version: str = field(default_factory=lambda: _env("WHATSAPP_API_VERSION", "v21.0"))

    # Push (App „ntfy“): verspätete Antworten und Erinnerungen
    ntfy_topic: str = field(default_factory=lambda: _env("NTFY_TOPIC"))
    ntfy_server: str = field(default_factory=lambda: _env("NTFY_SERVER", "https://ntfy.sh"))

    @property
    def google_aktiv(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.google_refresh_token)

    @property
    def whatsapp_aktiv(self) -> bool:
        return bool(self.wa_token and self.wa_phone_number_id)

    @property
    def telefon_aktiv(self) -> bool:
        return bool(self.twilio_sid and self.twilio_token and self.twilio_nummer)

    @property
    def google_app(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    def ntfy_fuer(self, nutzer_id: str, eingestellt: str) -> str:
        """Eigenes Push-Thema pro Person; ohne Einstellung ein geheimes, abgeleitetes Thema."""
        return eingestellt or f"theo-{_ableiten(self.token, 'ntfy:' + nutzer_id, 16)}"

    def nutzer(self) -> list[Nutzer]:
        haupt_id = (self.nutzername or "ich").strip().lower() or "ich"
        haupt_id = re.sub(r"[^a-z0-9]", "", haupt_id) or "ich"
        alle = [
            Nutzer(
                id=haupt_id,
                name=self.nutzername,
                token=self.token,
                hauptnutzer=True,
                google_refresh_token=self.google_refresh_token,
                imap=self.imap_konto,
                ntfy_topic=self.ntfy_fuer(haupt_id, self.ntfy_topic) if self.token else self.ntfy_topic,
                whatsapp_nummer=self.wa_meine_nummer,
                zuhause=self.zuhause,
                puls_url=self.puls_url,
                puls_passwort=self.puls_passwort,
                telefon=self.telefon_nummer or self.wa_meine_nummer,
            )
        ]
        for roh in re.split(r"[,;]", self.weitere_nutzer):
            name = roh.strip()
            nid = re.sub(r"[^a-z0-9]", "", name.lower())
            if not nid or nid == haupt_id or not self.token:
                continue
            p = nid.upper() + "_"
            imap = None
            if _env(p + "IMAP_ADRESSE") and _env(p + "IMAP_PASSWORT"):
                imap = ImapKonto(
                    name=_env(p + "IMAP_NAME", "mail"),
                    adresse=_env(p + "IMAP_ADRESSE"),
                    passwort=_env(p + "IMAP_PASSWORT"),
                    imap_host=_env(p + "IMAP_HOST", "imap.mail.yahoo.com"),
                    smtp_host=_env(p + "SMTP_HOST", "smtp.mail.yahoo.com"),
                )
            alle.append(
                Nutzer(
                    id=nid,
                    name=name,
                    # Schlüssel wird aus ASSISTENT_TOKEN abgeleitet – keine weitere Einstellung nötig.
                    token=_env(p + "TOKEN") or _ableiten(self.token, "nutzer:" + nid),
                    google_refresh_token=_schluessel(p + "GOOGLE_REFRESH_TOKEN"),
                    imap=imap,
                    ntfy_topic=self.ntfy_fuer(nid, _env(p + "NTFY_TOPIC")),
                    whatsapp_nummer=_env(p + "WHATSAPP_NUMMER"),
                    zuhause=_env(p + "ZUHAUSE"),
                    puls_url=_env(p + "PULS_URL"),
                    puls_passwort=_env(p + "PULS_PASSWORT"),
                    telefon=_env(p + "TELEFONNUMMER") or _env(p + "WHATSAPP_NUMMER"),
                )
            )
        return alle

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
