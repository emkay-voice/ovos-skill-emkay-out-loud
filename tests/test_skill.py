"""Reading an issue, and what one can say meanwhile."""
import json
import re

from ovos_bus_client.message import Message

from conftest import A, LANGS, ROOT
from ovos_skill_emkay_out_loud import VOCABULARY, number_in
from ovos_skill_emkay_out_loud.ahead import Ahead, sentences
from ovos_skill_emkay_out_loud.paper import FRESH, Paper, in_language


def msg(**data):
    return Message("x", data)


def test_reads_from_the_front_page_to_the_end(skill):
    skill.handle_read(msg())
    assert skill.said == ["Hi!", "headlines", "The old phone.", "The old phone try.", "Learn maths.", "Learn maths try.", "Try it yourself.", "Say: Teach me maths",
                          "Better Norwegian.", "Better Norwegian try.", "the_end"]
    assert skill.asked == ["ask_more", "ask_more", "ask_long"]        # nobody answered, so it went on; a short piece has no more to ask about
    assert not skill._reading


def test_yes_goes_deeper_and_the_long_article_is_asked_for(skill):
    skill.replies = ["yes", "yes", "no", "yes"]
    skill.handle_read(msg())
    assert skill.said[2:8] == ["The old phone.", "The old phone try.", "The old phone how.", "The old phone hood.", "Learn maths.", "Learn maths try."]
    assert skill.asked == ["ask_more", "ask_hood", "ask_more", "ask_long"] and skill.said[-3:] == ["Door one.", "Door two.", "the_end"]


def test_what_is_said_meanwhile(skill):
    skill.meanwhile = {"The old phone.": "next", "Learn maths try.": "go back"}
    skill.replies = ["number three", "no"]
    skill.handle_read(msg())
    assert skill.said[2:] == ["The old phone.", "Learn maths.", "Learn maths try.", "The old phone.", "The old phone try.", "Better Norwegian.", "Better Norwegian try.", "the_end"]


def test_more_and_hood_and_stop(skill):
    skill.meanwhile = {"The old phone.": "tell me more", "The old phone how.": "under the hood", "The old phone hood.": "stop"}
    skill.handle_read(msg())
    assert skill.said[2:] == ["The old phone.", "The old phone how.", "The old phone hood."] and not skill._reading and not skill.asked


def test_a_number_while_the_headlines_are_told(skill):
    skill.meanwhile = {"headlines": "number 2"}
    skill.handle_read(msg())
    assert skill.said[2] == "Learn maths."


def test_in_the_language_spoken_or_in_english(skill):
    skill.lang = "da-DK"
    skill.handle_read(msg())
    assert "Den gamle telefon." in skill.said and "english_only" not in skill.said
    skill.said.clear()
    skill.lang = "eu-ES"
    skill.handle_read(msg())
    assert skill.said[0] == "english_only" and "The old phone." in skill.said


def test_nothing_is_heard_when_it_is_not_reading(skill):
    assert not skill.can_converse(msg(utterances=["next"])) and not skill.converse(msg(utterances=["next"])) and not skill.can_stop() and not skill.stop()
    skill._reading = True
    assert skill.can_converse(msg(utterances=["next"])) and not skill.can_converse(msg(utterances=["what is the weather in the city of London"]))
    skill._reading = False


def test_no_issue_yet_and_offline(skill, web):
    web[A + "issues.json"] = {"issues": []}
    skill.handle_read(msg())
    skill.settings["proof"] = True
    skill.handle_headlines(msg())
    skill.settings["proof"] = False
    skill.paper = Paper(skill.paper.folder / "empty", lambda url: 1 / 0)
    skill.handle_headlines(msg())
    assert skill.said == ["none_yet", "headlines", "offline"]


def test_an_issue_by_its_number(skill):
    skill.handle_issue(msg(number="one"))
    assert "The old phone." in skill.said
    skill.said.clear()
    skill.handle_issue(msg(number="7"))
    assert skill.said == ["no_issue"] and number_in("3", "en-US") == 3 and number_in("", "en-US") == 0
    five = {"da-DK": "nummer fem", "de-DE": "nummer fünf", "nb-NO": "nummer fem", "fr-FR": "numéro cinq", "en-US": "number five", "eu-ES": "bost zenbakia"}
    assert {number_in(text, lang) for lang, text in five.items()} == {5} and number_in("the fifth", "en-US") == 5


def test_what_was_written_about_something(skill):
    skill.handle_find(msg(topic="maths"))
    assert skill.said[:2] == ["found", "Learn maths try."] and "The old phone." not in skill.said and "the_end" not in skill.said
    skill.said.clear()
    skill.handle_find(msg(topic="submarines"))
    assert skill.said == ["not_found"]


def test_the_picture_is_shown_and_taken_away(skill, monkeypatch):
    shown = []

    class Screen(dict):
        connected = True

        def show_page(self, page, **kwargs):
            shown.append((page, self.get("image"), self.get("caption")))

        def release(self):
            shown.append("released")
    monkeypatch.setattr(type(skill), "gui", Screen(), raising=False)
    skill.__dict__.pop("gui", None)
    skill.handle_read(msg())
    assert shown[0][0] == "SYSTEM_list" and shown[2] == ("SYSTEM_ImageFrame", A + "img/L.png", "“Teach me maths”") and shown[-1] == "released"


def test_what_was_fetched_is_kept(tmp_path, web):
    clock, asked = [0], []

    def get(url):
        asked.append(url)
        return web[url]
    paper = Paper(tmp_path, get, lambda: clock[0])
    assert paper.issues() and paper.issues() and len(asked) == 1
    clock[0] = FRESH + 1
    assert paper.issues() and len(asked) == 2
    web.clear()
    assert Paper(tmp_path, get, lambda: 0).issues()[0]["number"] == "Issue 1"        # another day, without a network


def test_the_language_that_fits():
    there = {"en": 1, "da": 1, "pt-br": 1, "pt-pt": 1}
    assert [in_language(there, lang) for lang in ("da-DK", "pt-BR", "pt-PT", "pt-AO", "de-DE", "")] == ["da", "pt-br", "pt-pt", "pt-br", "en", "en"]


def test_the_reading_pipeline_is_told_to_leave_it(skill):
    told = [m.data for m in skill.bus.sent if m.msg_type == VOCABULARY]
    assert told and "emkay out loud" in [w.lower() for w in told[0]["own"]]


def test_every_language_has_every_text():
    places = re.compile(r"\{(\w+)\}")
    english = ROOT / "locale/en-US"
    names = {p.name for p in english.iterdir()}
    for lang in LANGS:
        folder = ROOT / "locale" / lang
        assert {p.name for p in folder.iterdir()} >= names, lang
        for name in names:
            mine, theirs = (folder / name).read_text(encoding="utf-8"), (english / name).read_text(encoding="utf-8")
            assert mine.strip(), (lang, name)
            if name.endswith(".dialog"):
                assert sorted(places.findall(mine)) == sorted(places.findall(theirs)), (lang, name)
            if name in ("issue.intent", "find.intent"):
                assert all(len(places.findall(line)) == 1 for line in mine.splitlines()), (lang, name)
        assert len(json.loads((folder / "skill.json").read_text(encoding="utf-8"))["examples"]) == 4
        rows = [json.loads(line) for line in (ROOT / f"test/end2end/golden_utterances_{lang}.jsonl").read_text(encoding="utf-8").splitlines()]
        assert len(rows) >= 14 and {r["intent_label"] for r in rows} == {"read.intent", "headlines.intent", "issue.intent", "find.intent"}


def test_a_sentence_at_a_time():
    assert list(sentences("Say hello. Is it H. C. Andersen? “Yes!” he said, and left. The 1. of May.")) == ["Say hello.", "Is it H. C. Andersen?", "“Yes!” he said, and left.", "The 1. of May."]
    long = "This is a long one, " * 12
    assert all(len(s) <= 160 for s in sentences(long)) and " ".join(sentences(long)) == long.strip()


def test_a_few_are_sent_ahead():
    clock = [0]
    ahead = Ahead(clock=lambda: clock[0])
    for text in ("one", "two", "three"):
        ahead.sent(text)
    ahead.ended()
    ahead.wake()
    clock[0] = 1
    ahead.wait(lambda: False)               # the first is over, so there is room
    assert len(ahead.held) == 2
    ahead.started("three")                  # only its start was told: "two" is over
    clock[0] = 2
    ahead.wait(lambda: False)
    assert [h["text"] for h in ahead.held] == ["three"]
    clock[0] = 60                           # nothing is told about it, but it has had its time
    ahead.wait(lambda: False, until_empty=True)
    assert not ahead.held
    ahead.sent("four")
    ahead.wait(lambda: True, until_empty=True)      # somebody said something

