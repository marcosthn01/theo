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
