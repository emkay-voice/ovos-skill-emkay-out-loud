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

"""Reading a sentence at a time, a few of them ahead.

It takes a voice some seconds to make a sentence into sound. When the next ones are sent while the first is said, there is no silence between
them, and what somebody says meanwhile is heard at the next sentence. The same way as ovos-common-reading-pipeline-plugin does it, where the
reasons are written down.
"""
import math
import re
import threading
import time

CLOSERS = "\"'”’»«“‘)]"
END = re.compile(rf"[.!?…]+[{re.escape(CLOSERS)}]*(?=\s+[^\sa-zæøåäöüßéèàçñ])")
CLAUSE = re.compile(r"[,;:](?=\s)|\s–(?=\s)")
LONGEST, SHORTEST = 160, 40
#: how many sentences are sent before the first of them is over
AHEAD = 3


def sentences(text):
    """A paragraph as pieces to say one at a time. A long sentence is cut at a comma."""
    text, start, out = " ".join(str(text).split()), 0, []
    for m in END.finditer(text):
        word = text[start:m.start()].split()[-1:] or [""]
        if text[m.start()] == "." and (len(word[0]) == 1 or (word[0].isdigit() and len(word[0]) < 3)):      # H. C. Andersen, the 1. of May
            continue
        out.append(text[start:m.end()].strip())
        start = m.end()
    out.append(text[start:].strip())
    for piece in filter(None, out):
        while len(piece) > LONGEST:
            cut = max((m.end() for m in CLAUSE.finditer(piece, 0, LONGEST) if m.end() >= SHORTEST), default=piece.rfind(" ", SHORTEST, LONGEST))
            if cut <= 0:
                break
            yield piece[:cut].strip()
            piece = piece[cut:].strip()
        yield piece


def plain(text):
    return "".join(c for c in str(text or "").lower() if c.isalnum())


class Ahead:
    """Which sentences were sent and are not over yet. One is over when its end is told, or when it has had the time it can take."""

    def __init__(self, size=AHEAD, clock=time.monotonic):
        self.size, self.clock, self.held, self.changed = size, clock, [], threading.Condition()

    def sent(self, text):
        with self.changed:
            self.held.append({"text": plain(text), "takes": math.ceil(len(text) / 12 + 8), "least": len(text) / 30, "from": self.clock() if not self.held else None, "over": False})

    def _next(self):
        self.held.pop(0)
        if self.held:
            self.held[0]["from"] = self.clock()

    def started(self, text):
        """One is being said, so those before it are over. Some audio services tell no other end than the last one's."""
        with self.changed:
            said = plain(text)
            for n, h in enumerate(self.held):
                if said and h["text"] and (h["text"] in said or said in h["text"]):
                    for before in self.held[:n]:
                        before["over"] = True
                    break
            self.changed.notify_all()

    def ended(self):
        with self.changed:
            if first := next((h for h in self.held if not h["over"]), None):
                first["over"] = True
            self.changed.notify_all()

    def wake(self):
        with self.changed:
            self.changed.notify_all()

    def wait(self, stopped, until_empty=False):
        """Until one more can be sent, or all are over, or stopped() is true."""
        room = 0 if until_empty else self.size - 1
        with self.changed:
            while not stopped():
                while self.held:
                    h, gone = self.held[0], self.clock() - self.held[0]["from"]
                    if gone < (h["least"] if h["over"] else h["takes"]):
                        break
                    self._next()
                if len(self.held) <= room:
                    return
                self.changed.wait(0.5)
