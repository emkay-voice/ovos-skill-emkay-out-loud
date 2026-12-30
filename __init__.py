# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Reads Emkay Out Loud, the magazine about Emkay (emkay.ai/news), aloud and shows its pictures.

First the hello and the headlines, then one story at a time: what one can do, and what to say. After each it asks whether you want to know
more: how it works, and then what is under the hood. "Next", "back", "again", "tell me more" and a story's number work while it reads.

Made for Emkay, works on any OpenVoiceOS. See README.md.
"""
from ovos_bus_client.message import Message, dig_for_message
from ovos_bus_client.session import SessionManager
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills.converse import ConversationalSkill

from .ahead import Ahead, sentences
from .paper import EGG, PROOF, Paper, long_one, stories

#: what is said while it reads, in the order it is looked for
COMMANDS = ("again", "back", "next", "hood", "more")
#: the pipeline that reads stories aloud leaves the magazine to this skill when it is told its name
VOCABULARY = "ovos.common_reading.vocabulary"


def number_in(text, lang):
    """The number somebody said, or 0."""
    digits = "".join(c if c.isdigit() else " " for c in str(text or "")).split()
    if digits:
        return int(digits[0])
    try:
        from ovos_number_parser import extract_number
        # "five" first: in some languages it isn't found when "the fifth" is looked for
        return int(extract_number(str(text or ""), lang=lang) or extract_number(str(text or ""), lang=lang, ordinals=True) or 0)
    except Exception:       # not in that language
        return 0


def sentence(text):
    return text if text[-1:] in ".?!" else text + "."


class EmkayOutLoudSkill(ConversationalSkill):

    def __init__(self, *args, **kwargs):
        # before OVOSSkill's own setup: OVOS may ask can_converse early
        self._reading = False
        self._command = None             # what was said while it read
        self._ahead = Ahead()
        self._session = "default"        # whose reading it is
        self._shown = False
        self._screen = None              # is there a screen? It asks the bus, so it is asked once a reading
        super().__init__(*args, **kwargs)

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(internet_before_load=False, network_before_load=False, gui_before_load=False,
                                   requires_internet=False, requires_network=False, requires_gui=False,
                                   no_internet_fallback=True, no_network_fallback=True, no_gui_fallback=True)

    def initialize(self):
        self.paper = Paper(self.file_system.path)
        self.add_event(f"{VOCABULARY}.get", self.handle_vocabulary_get)
        self.handle_vocabulary_get()
        self.add_event("recognizer_loop:audio_output_end", lambda m: self._mine(m) and self._ahead.ended(), speak_errors=False)
        self.add_event("recognizer_loop:utterance_start", lambda m: self._mine(m) and self._ahead.started(m.data.get("utterance")), speak_errors=False)

    def _mine(self, message):
        return self._reading and SessionManager.get(message).session_id == self._session

    def handle_vocabulary_get(self, message=None):
        """"Read Emkay Out Loud" begins as a story does, but this skill reads it itself."""
        asked = {str(lang).lower().split("-")[0] for lang in (message.data.get("langs") if message else None) or self.native_langs}
        for lang in self.native_langs:
            names = self.voc_list("magazine", lang) if lang.lower().split("-")[0] in asked else None
            if names:
                self.bus.emit(Message(VOCABULARY, {"skill_id": self.skill_id, "lang": lang, "own": names}))

    def shutdown(self):
        self.bus.emit(Message(VOCABULARY, {"skill_id": self.skill_id, "remove": True}))
        super().shutdown()

    # -- what one can ask --------------------------------------------------------------

    @intent_handler("read.intent")
    def handle_read(self, message):
        """"Read Emkay Out Loud"."""
        issue = self._newest()
        if issue:
            self.read(issue)

    @intent_handler("headlines.intent")
    def handle_headlines(self, message):
        """"What is in Emkay Out Loud?"."""
        issue = self._newest()
        if issue:
            self._headlines(issue)

    @intent_handler("issue.intent")
    def handle_issue(self, message):
        """"Read issue one of Emkay Out Loud"."""
        number = number_in(message.data.get("number"), self.lang)
        found = self.paper.numbered(number)
        issue = self.paper.issue(found["data"], self.lang) if found else None
        if issue is None:
            return self.speak_dialog("no_issue", {"number": number or message.data.get("number", "")})
        self.read(issue)

    @intent_handler("find.intent")
    def handle_find(self, message):
        """"What did Emkay Out Loud write about the teachers?"."""
        topic = message.data.get("topic", "")
        found = self.paper.about(topic, self.lang, [PROOF] if self.settings.get("proof") else [])
        if not found:
            return self.speak_dialog("not_found", {"topic": topic})
        issue, place = found
        self.speak_dialog("found", {"number": issue.get("number", ""), "title": sentence((stories(issue) + long_one(issue))[place]["title"])}, wait=30)
        self.read(issue, only=place)

    def _newest(self):
        """The newest issue in the language spoken. None, and it is said why."""
        url = PROOF
        if not self.settings.get("proof"):
            issues = self.paper.issues()
            if not issues:
                self.speak_dialog("offline" if issues is None else "none_yet")
                return None
            url = issues[0]["data"]
        issue = self.paper.issue(url, self.lang)
        if issue is None:
            self.speak_dialog("offline")
        return issue

    # -- reading -----------------------------------------------------------------------

    def _say(self, *texts):
        """Some paragraphs, a sentence at a time. False when something was said meanwhile."""
        self._ahead = Ahead()
        stopped = lambda: self._command is not None
        for sentence_ in (s for text in texts for s in sentences(text)):
            self._ahead.wait(stopped)
            if stopped():
                return False
            self._ahead.sent(sentence_)
            self.speak(sentence_)
        self._ahead.wait(stopped, until_empty=True)
        return not stopped()

    def _render(self, name, data=None):
        return self.dialog_renderer.render(name, data or {})

    def _headlines(self, issue):
        rows = [s for s in stories(issue) if s["section"] != EGG]
        titles = " ".join(sentence(s["title"]) for s in rows)
        alone, self._reading = not self._reading, True
        if self._has_screen():
            self.gui["title"] = "Emkay Out Loud"
            self.gui["items"] = [{"title": f"{n}. {s['title']}", "subtitle": s.get("tag", "")} for n, s in enumerate(rows, 1)]
            self._show("SYSTEM_list")
        self._say(self._render("headlines", {"number": issue.get("number", ""), "count": len(rows), "titles": titles}))
        if alone:
            self._reading, self._command = False, None

    def read(self, issue, only=None):
        """The whole issue from the front page, or only the story in one place."""
        rows, long = stories(issue), long_one(issue)
        self._reading, self._command, self._screen = True, None, None
        self._session = SessionManager.get(dig_for_message()).session_id
        try:
            self._keep_active()
            if issue.get("language", "en") == "en" and not self.lang.lower().startswith("en"):
                self.speak_dialog("english_only", wait=True)
            if only is not None:
                self._story((rows + long)[only], titled=False)      # its title was said just now
                return
            if self._say(issue.get("hello", "")):
                self._headlines(issue)
            if self._command is None and not self.settings.get("heard_how"):
                self.settings["heard_how"] = True
                self._say(self._render("how_to"))
            place = self._command if self._command == "stop" else min(self._command, len(rows)) - 1 if isinstance(self._command, int) else 0
            while place != "stop" and place < len(rows):
                goes = self._story(rows[place])
                place = {"next": place + 1, "back": max(0, place - 1), "again": place, "stop": "stop"}.get(goes, goes)
                if isinstance(goes, int):       # the number of a story
                    place = min(goes, len(rows)) - 1
            if place == "stop":
                return
            if long and self._ask("ask_long", {"title": sentence(long[0]["title"])}) == "more":
                self._picture(long[0])
                self._say(*long[0]["how"])
            if self._command != "stop":
                self.speak_dialog("the_end", wait=True)
        finally:
            self._reading = False
            self._release()

    def _story(self, story, titled=True):
        """One story, as deep as somebody wants. Where to go then: next, back, again, stop, or the number of a story."""
        self._command = None
        self._keep_active()
        self._picture(story)
        first = [sentence(story["title"])] * titled + story["try"]
        if story.get("say"):
            first.append(self._render("try_it", {"say": story["say"]}))
        layers, at = [first, story.get("how") or [], story.get("hood") or []], 0
        while True:
            self._say(*layers[at])
            goes, self._command = self._command, None
            deeper = at < 2 and layers[at + 1]
            if goes is None:
                goes = self._ask("ask_hood" if at else "ask_more") if deeper else "next"
            if goes == "hood" and layers[2]:
                at = 2
            elif goes == "more" and deeper:
                at += 1
            else:
                return "next" if goes in ("hood", "more") else goes

    def _ask(self, dialog, data=None):
        """What to do next: yes is "more"; no, or nothing said, is "next"."""
        answer = self.ask_yesno(dialog, data)
        if self._command:           # stop, or something said as it asked
            goes, self._command = self._command, None
            return goes
        if answer in ("yes", "no", None):
            return "more" if answer == "yes" else "next"
        return self._command_in(answer) or "next"

    # -- what is said while it reads: next, back, again, more, a number (stop is OVOS' own) ----

    def _command_in(self, utterance):
        if len((utterance or "").split()) > 6:       # a sentence of its own, for somebody else
            return None
        for name in COMMANDS:
            if self.voc_match(utterance, name):
                return name
        return (number_in(utterance, self.lang) or None) if len((utterance or "").split()) <= 3 else None

    def _said(self, message):
        return next((c for u in (message.data.get("utterances") or [] if message else []) if (c := self._command_in(u))), None)

    def can_converse(self, message=None):
        return bool(self._reading and self._said(message))

    def converse(self, message=None):
        command = self._said(message) if self._reading else None
        if command:
            self._interrupt(command, message)
        return bool(command)

    def _interrupt(self, command, message=None):
        """What is being said stops, and so do the sentences that were sent ahead."""
        self._command = command
        self._ahead.wake()
        message = message or dig_for_message()
        self.bus.emit(message.forward("mycroft.audio.speech.stop") if message else Message("mycroft.audio.speech.stop"))

    def can_stop(self, message=None):
        return self._reading

    def stop(self):
        if not self._reading:
            return False
        self._interrupt("stop")
        return True

    def _keep_active(self):
        """What is said goes here first while it reads."""
        try:
            self.activate()
        except Exception:
            pass

    # -- the screen --------------------------------------------------------------------

    def _has_screen(self):
        if self._screen is None or not self._reading:
            self._screen = bool(self.gui.connected)
        return self._screen

    def _show(self, page):
        self.gui.show_page(page, override_idle=True if self._reading else 60)
        self._shown = self._reading

    def _picture(self, story):
        if not story.get("picture") or not self._has_screen():
            return
        self.gui["image"] = story["picture"]
        self.gui["title"] = story["title"]
        self.gui["caption"] = f"“{story['say']}”" if story.get("say") else ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = "#000000"
        self.gui["frame"] = True          # a picture beside the words: most of them are of a screen, and would look like this one
        self._show("SYSTEM_ImageFrame")

    def _release(self):
        if self._shown:
            self._shown = False
            self.gui.release()
