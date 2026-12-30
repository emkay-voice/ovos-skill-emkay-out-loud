"""The skill on a bus of its own, with a magazine made up for the tests. The package is installed (pip install -e .)."""
import itertools
import os
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="out-loud-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402
from ovos_bus_client.message import Message  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text; others may come one file at a time from OVOS Localize
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL", "pt-BR", "pt-PT", "sv-SE"]
A = "https://emkay.ai/news/"
_ids = itertools.count(1)


def story(section, title, say="", how=True, **more):
    return {"section": section, "title": title, "tag": "", "say": say, "picture": f"{A}img/{title[0]}.png",
            "try": [f"{title} try."], "how": [f"{title} how."] if how else [], "hood": [f"{title} hood."] if how else [], **more}


def issue(language, *titles):
    old, maths, egg, door = titles
    return {"id": "2027-01-01-issue-1", "number": "Issue 1" if language == "en" else "Nummer 1", "title": old, "hello": "Hi!", "language": language,
            "languages": {"en": A + "one.json", "da": A + "one.da.json"},
            "stories": [story("lead", old), story("New this month", maths, "Teach me maths"), story("News from the egg", egg, how=False), story("Fixed", "Fixed", how=False),
                        story("Thinking out loud", door, how=False) | {"how": ["Door one.", "Door two."]}]}


@pytest.fixture
def web():
    return {A + "issues.json": {"issues": [{"id": "2027-01-01-issue-1", "number": "Issue 1", "data": A + "one.json"}]},
            A + "one.json": issue("en", "The old phone", "Learn maths", "Better Norwegian", "The door"),
            A + "one.da.json": issue("da", "Den gamle telefon", "Lær matematik", "Bedre norsk", "Døren"),
            A + "this-issue.json": issue("en", "The old phone", "Learn maths", "Better Norwegian", "The door")}


@pytest.fixture
def skill(web, monkeypatch):
    from ovos_utils.fakebus import FakeBus

    from ovos_skill_emkay_out_loud import EmkayOutLoudSkill, Paper
    EmkayOutLoudSkill.__del__ = lambda self: None
    # the language normally comes with what was said; here a test sets it
    EmkayOutLoudSkill.lang = property(lambda self: getattr(self, "_test_lang", "en-US"), lambda self, value: setattr(self, "_test_lang", value))
    bus = FakeBus()
    bus.sent, emit = [], bus.emit
    bus.emit = lambda message: (bus.sent.append(message), emit(message))[1]
    s = EmkayOutLoudSkill(bus=bus, skill_id=f"ovos-skill-emkay-out-loud.test{next(_ids)}")
    s.settings.clear()
    s.settings["heard_how"] = True
    s.paper = Paper(tempfile.mkdtemp(), lambda url: web[url])
    s.said, s.replies, s.asked, s.meanwhile = [], [], [], {}

    def speak(text, *args, **kwargs):
        s.said.append(text)
        if text in s.meanwhile:                 # somebody says something while this is read
            said = s.meanwhile.pop(text)
            s.stop() if said == "stop" else s.converse(Message("x", {"utterances": [said]}))
        s._ahead.ended()

    def ask(dialog, data=None):
        s.asked.append(dialog)
        return s.replies.pop(0) if s.replies else None
    s.speak, s.ask_yesno = speak, ask
    s.speak_dialog = lambda name, data=None, **kwargs: speak(name)
    real = s._render
    s._render = lambda name, data=None: real(name, data) if name == "try_it" else name
    from ovos_skill_emkay_out_loud import Ahead
    monkeypatch.setattr(Ahead, "sent", lambda self, text: None)          # nothing is said aloud here, so nothing is waited for
    s.activate = lambda *a, **k: None
    yield s
    s.shutdown()
