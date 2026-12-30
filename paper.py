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

"""The magazine as data: which issues there are, one of them in a language, and which story is about something.

emkay.ai/news publishes it beside the pages (emkay-voice/news, scripts/spoken.py): issues.json lists the issues, newest first, and each
has a file of its own in every language it is translated to. What was fetched is kept, so an issue can be read again without a network.
No bus and no skill in here, so it can be tested alone.
"""
import json
import re
import time
from pathlib import Path

import requests

ADDRESS = "https://emkay.ai/news/"
#: the one that is being made, for those who read it before it is printed (the setting `proof`)
PROOF = ADDRESS + "this-issue.json"
#: what was fetched is asked for again after this many seconds
FRESH = 600
#: the sections that are read one by one, in this order
EGG = "News from the egg"
READ = ("lead", "New this month", EGG)
LONG = "Thinking out loud"
#: how many issues back a question about something looks
SEARCHED = 12


def fetch(url):
    answer = requests.get(url, timeout=15)
    answer.raise_for_status()
    return answer.json()


def words(text):
    return [w for w in re.findall(r"\w+", str(text).lower()) if len(w) > 2 or w.isdigit()]


def in_language(languages, lang):
    """The code in {code: address} that fits "da-DK", "pt-BR" ...: the language itself, another of its kind, or "en"."""
    lang = (lang or "en").lower().replace("_", "-")
    base = lang.split("-")[0]
    for code in (lang, base):
        if code in languages:
            return code
    return next((c for c in sorted(languages) if c.split("-")[0] == base), "en")


def stories(issue):
    """The stories that are read one by one."""
    return [s for section in READ for s in issue.get("stories", []) if s.get("section") == section]


def long_one(issue):
    return [s for s in issue.get("stories", []) if s.get("section") == LONG]


class Paper:
    """folder: where to keep what was fetched."""

    def __init__(self, folder, get=fetch, now=time.time):
        self.folder, self.get, self.now, self.read = Path(folder), get, now, {}

    def load(self, url):
        """The file at `url`, as it was fetched a moment ago, now, or some day before. None when there is none."""
        if url in self.read and self.now() - self.read[url][0] < FRESH:
            return self.read[url][1]
        kept = self.folder / re.sub(r"[^A-Za-z0-9.-]", "_", url.rsplit("/", 1)[-1])
        try:
            data = self.get(url)
        except Exception:       # offline, or the page is down: the one from before will do
            try:
                return json.loads(kept.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
        self.read[url] = (self.now(), data)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        return data

    def issues(self):
        """[{id, title, number, data, ...}], newest first; None when they can't be read."""
        data = self.load(ADDRESS + "issues.json")
        return None if data is None else data.get("issues", [])

    def issue(self, url, lang):
        """The issue in `lang`, or in English when it isn't translated: its "language" says which. None when it can't be read."""
        data = self.load(url)
        if data is None:
            return None
        code = in_language(data.get("languages") or {}, lang)
        return (self.load(data["languages"][code]) if code != data.get("language", "en") else None) or data

    def numbered(self, number):
        """The issue with that number."""
        return next((i for i in self.issues() or [] if re.search(rf"\b{int(number)}\b", i.get("number", ""))), None)

    def about(self, topic, lang, first=()):
        """(the issue, the place of the story among those that are read, the long one last) that says most about `topic`, or None.
        first: addresses to look in before the printed ones."""
        want, best = set(words(topic)), (0, None)
        for url in [*first, *(i["data"] for i in (self.issues() or [])[:SEARCHED])] if want else []:
            issue = self.issue(url, lang)
            for place, story in enumerate(stories(issue) + long_one(issue) if issue else []):
                head = words(f"{story['title']} {story.get('tag', '')}")
                text = " ".join(story["try"] + story.get("how", [])).lower()
                score = sum(3 * any(h.startswith(w) or (len(h) > 3 and w.startswith(h)) for h in head)
                            + min(2, len(re.findall(rf"\b{re.escape(w)}", text))) for w in want)
                if score > best[0]:
                    best = (score, (issue, place))
        return best[1] if best[0] >= 2 else None
