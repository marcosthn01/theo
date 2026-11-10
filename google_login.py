#!/usr/bin/env python3
"""Einmalig auf deinem Mac ausführen, um den GOOGLE_REFRESH_TOKEN für den Assistenten zu bekommen.

    python3 google_login.py

Braucht nur Python, keine Zusatzpakete. Öffnet den Browser, du meldest dich bei Google an,
und am Ende steht der Token im Terminal.
"""

from __future__ import annotations

import http.server
import json
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser

PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}"
SCOPES = [
    "https://www.googleapis.com/auth/calendar",  # Termine lesen/eintragen/ändern
    "https://www.googleapis.com/auth/gmail.modify",  # Mails lesen, markieren, senden
    "https://www.googleapis.com/auth/tasks",  # To-dos, Listen, Gedächtnis
    "https://www.googleapis.com/auth/contacts.readonly",  # Kontakte finden
    "https://www.googleapis.com/auth/contacts.other.readonly",  # Adressen von Leuten, mit denen du gemailt hast
    "https://www.googleapis.com/auth/drive.appdata",  # Theos unsichtbarer Speicher (Planer, Verbrauch)
]


def main() -> None:
    print("Google-Anmeldung für deinen Assistenten\n")
    client_id = input("GOOGLE_CLIENT_ID: ").strip()
    client_secret = input("GOOGLE_CLIENT_SECRET: ").strip()
    if not client_id or not client_secret:
        sys.exit("Beides wird gebraucht (aus der Google Cloud Console, OAuth-Client vom Typ 'Desktop-App').")

    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    ergebnis: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state and "code" in q:
                ergebnis["code"] = q["code"][0]
                text = "Fertig! Du kannst dieses Fenster schließen und zurück ins Terminal gehen."
            else:
                ergebnis["fehler"] = q.get("error", ["unbekannt"])[0]
                text = f"Fehler: {ergebnis['fehler']}"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    print("\nIch öffne jetzt den Browser. Falls nicht, diesen Link öffnen:\n" + url + "\n")
    print("Hinweis: Google warnt evtl. 'App nicht überprüft' -> 'Erweitert' -> 'Weiter zu …'.\n")
    webbrowser.open(url)
    while not ergebnis:
        server.handle_request()
    server.server_close()
    if "code" not in ergebnis:
        sys.exit(f"Anmeldung abgebrochen: {ergebnis.get('fehler')}")

    daten = urllib.parse.urlencode(
        {
            "code": ergebnis["code"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
        }
    ).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=daten) as r:
        token = json.load(r)
    refresh = token.get("refresh_token")
    if not refresh:
        sys.exit(f"Kein Refresh-Token bekommen: {token}")
    print("Geschafft! Trag das beim Hoster als Variable ein:\n")
    print(f"GOOGLE_REFRESH_TOKEN={refresh}\n")


if __name__ == "__main__":
    main()
