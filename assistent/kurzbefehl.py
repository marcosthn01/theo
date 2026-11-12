"""Erzeugt den Siri-Kurzbefehl „Theo“ als Datei – so muss niemand Blöcke von Hand zusammenklicken.

Aufbau (4 Aktionen): Wiederholen 20× { Text diktieren (Deutsch, Ende nach Pause) → Inhalte von URL abrufen
(POST, JSON text = diktierter Text, Antwort ist eine MP3) → Ton abspielen } → Nichts (damit Siri am Ende
nichts mehr vorliest).

Apple öffnet nur signierte Kurzbefehle. Signieren geht am Mac mit einem Befehl:
  shortcuts sign -m anyone -i theo-roh.shortcut -o Theo.shortcut
"""

from __future__ import annotations

import plistlib
import uuid


def _id() -> str:
    return str(uuid.uuid4()).upper()


def erzeugen(url: str) -> bytes:
    gruppe, diktat, abruf = _id(), _id(), _id()
    aktionen = [
        {"WFWorkflowActionIdentifier": "is.workflow.actions.repeat.count",
         "WFWorkflowActionParameters": {"GroupingIdentifier": gruppe, "WFControlFlowMode": 0, "WFRepeatCount": 20}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.dictatetext",
         "WFWorkflowActionParameters": {"UUID": diktat, "WFSpeechLanguage": "de-DE",
                                        "WFDictateTextStopListening": "After Pause"}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
         "WFWorkflowActionParameters": {
             "UUID": abruf, "WFURL": url, "WFHTTPMethod": "POST", "WFHTTPBodyType": "JSON", "ShowHeaders": True,
             "WFJSONValues": {"WFSerializationType": "WFDictionaryFieldValue", "Value": {"WFDictionaryFieldValueItems": [{
                 "WFItemType": 0,
                 "WFKey": {"WFSerializationType": "WFTextTokenString", "Value": {"string": "text"}},
                 "WFValue": {"WFSerializationType": "WFTextTokenString", "Value": {
                     "string": "￼",
                     "attachmentsByRange": {"{0, 1}": {"Type": "ActionOutput", "OutputName": "Diktierter Text",
                                                       "OutputUUID": diktat}}}},
             }]}},
         }},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.playsound",
         "WFWorkflowActionParameters": {"WFInput": {"WFSerializationType": "WFTextTokenAttachment", "Value": {
             "Type": "ActionOutput", "OutputName": "Inhalte von URL", "OutputUUID": abruf}}}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.repeat.count",
         "WFWorkflowActionParameters": {"GroupingIdentifier": gruppe, "WFControlFlowMode": 2, "UUID": _id()}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.nothing", "WFWorkflowActionParameters": {}},
    ]
    return plistlib.dumps({
        "WFWorkflowClientVersion": "2302.0.4",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4292093695, "WFWorkflowIconGlyphNumber": 59511},
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowTypes": [],
        "WFQuickActionSurfaces": [],
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowActions": aktionen,
    }, fmt=plistlib.FMT_BINARY)


# --------------------------------------------------------------------------- Version 2: Siri spricht, eine Stimme

def _var(name: str) -> dict:
    return {"WFSerializationType": "WFTextTokenAttachment", "Value": {"Type": "Variable", "VariableName": name}}


def _ausgabe(uuid_: str, name: str) -> dict:
    return {"WFSerializationType": "WFTextTokenAttachment", "Value": {"Type": "ActionOutput", "OutputUUID": uuid_, "OutputName": name}}


def _text_mit(uuid_: str, name: str) -> dict:
    return {"WFSerializationType": "WFTextTokenString", "Value": {
        "string": "￼", "attachmentsByRange": {"{0, 1}": {"Type": "ActionOutput", "OutputUUID": uuid_, "OutputName": name}}}}


def _text_var(name: str) -> dict:
    return {"WFSerializationType": "WFTextTokenString", "Value": {
        "string": "￼", "attachmentsByRange": {"{0, 1}": {"Type": "Variable", "VariableName": name}}}}


def _wert(aus: str, schluessel: str) -> tuple[str, dict]:
    u = _id()
    return u, {"WFWorkflowActionIdentifier": "is.workflow.actions.getvalueforkey", "WFWorkflowActionParameters": {
        "UUID": u, "WFInput": _ausgabe(aus, "Inhalte von URL"), "WFDictionaryKey": schluessel}}


def _wenn_wert(u: str, gruppe: str) -> dict:
    return {"WFWorkflowActionIdentifier": "is.workflow.actions.conditional", "WFWorkflowActionParameters": {
        "GroupingIdentifier": gruppe, "WFControlFlowMode": 0, "WFCondition": 100,
        "WFInput": {"Type": "Variable", "Variable": _ausgabe(u, "Wörterbuchwert")}}}


def _sonst(gruppe: str) -> dict:
    return {"WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
            "WFWorkflowActionParameters": {"GroupingIdentifier": gruppe, "WFControlFlowMode": 1}}


def _ende_wenn(gruppe: str) -> dict:
    return {"WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
            "WFWorkflowActionParameters": {"GroupingIdentifier": gruppe, "WFControlFlowMode": 2, "UUID": _id()}}


def _fragen(prompt: dict) -> tuple[str, list[dict]]:
    """Siri spricht den Text und hört dann zu; die Antwort landet in der Variable „Frage“."""
    u = _id()
    return u, [
        {"WFWorkflowActionIdentifier": "is.workflow.actions.ask", "WFWorkflowActionParameters": {
            "UUID": u, "WFInputType": "Text", "WFAskActionPrompt": prompt}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.setvariable", "WFWorkflowActionParameters": {
            "WFVariableName": "Frage", "WFInput": _ausgabe(u, "Eingegebener Text")}},
    ]


def erzeugen_siri(url: str) -> bytes:
    """Gespräch über Siri mit nur einer Stimme: Siri fragt, Theo denkt, Siri spricht Theos Antwort und hört wieder zu.

    Will Theo eine WhatsApp schicken (nachricht_an/nachricht_text), verschickt das iPhone sie über WhatsApp.
    Ohne „weiter“ (z. B. nach „danke“) spricht Siri die letzte Antwort und beendet.
    """
    schleife, wa, ende = _id(), _id(), _id()
    abruf = _id()
    _, start = _fragen({"WFSerializationType": "WFTextTokenString", "Value": {"string": "Ja?"}})
    u_text, wert_text = _wert(abruf, "nachricht_text")
    u_an, wert_an = _wert(abruf, "nachricht_an")
    u_antwort, wert_antwort = _wert(abruf, "antwort")
    u_weiter, wert_weiter = _wert(abruf, "weiter")
    _, weiterfragen = _fragen(_text_mit(u_antwort, "Wörterbuchwert"))
    aktionen = start + [
        {"WFWorkflowActionIdentifier": "is.workflow.actions.repeat.count",
         "WFWorkflowActionParameters": {"GroupingIdentifier": schleife, "WFControlFlowMode": 0, "WFRepeatCount": 30}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl", "WFWorkflowActionParameters": {
            "UUID": abruf, "WFURL": url, "WFHTTPMethod": "POST", "WFHTTPBodyType": "JSON", "ShowHeaders": True,
            "WFJSONValues": {"WFSerializationType": "WFDictionaryFieldValue", "Value": {"WFDictionaryFieldValueItems": [{
                "WFItemType": 0, "WFKey": {"WFSerializationType": "WFTextTokenString", "Value": {"string": "text"}},
                "WFValue": _text_var("Frage")}]}}}},
        # WhatsApp verschicken, wenn Theo eine Nachricht formuliert hat
        wert_text, _wenn_wert(u_text, wa), wert_an,
        {"WFWorkflowActionIdentifier": "is.workflow.actions.sendmessage", "WFWorkflowActionParameters": {
            "IntentAppDefinition": {"BundleIdentifier": "net.whatsapp.WhatsApp", "Name": "WhatsApp", "TeamIdentifier": "57T9237FN3"},
            "WFSendMessageActionRecipients": _text_mit(u_an, "Wörterbuchwert"),
            "WFSendMessageContent": _text_mit(u_text, "Wörterbuchwert"), "ShowWhenRun": False}},
        _ende_wenn(wa),
        # Antwort sprechen: weiterreden oder beenden
        wert_antwort, wert_weiter, _wenn_wert(u_weiter, ende), *weiterfragen, _sonst(ende),
        {"WFWorkflowActionIdentifier": "is.workflow.actions.output", "WFWorkflowActionParameters": {
            "WFOutput": _text_mit(u_antwort, "Wörterbuchwert"), "WFNoOutputSurfaceBehavior": "Respond"}},
        _ende_wenn(ende),
        {"WFWorkflowActionIdentifier": "is.workflow.actions.repeat.count",
         "WFWorkflowActionParameters": {"GroupingIdentifier": schleife, "WFControlFlowMode": 2, "UUID": _id()}},
    ]
    return plistlib.dumps({
        "WFWorkflowClientVersion": "2302.0.4", "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4292093695, "WFWorkflowIconGlyphNumber": 59511},
        "WFWorkflowImportQuestions": [], "WFWorkflowInputContentItemClasses": [], "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowTypes": [], "WFQuickActionSurfaces": [], "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowActions": aktionen,
    }, fmt=plistlib.FMT_BINARY)
