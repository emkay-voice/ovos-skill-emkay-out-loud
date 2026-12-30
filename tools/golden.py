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

"""Write the ovoscope golden utterances: test/end2end/golden_utterances_<lang>.jsonl.

    python tools/golden.py

One line per sentence in every .intent file, with the intent it should hit. (a|b) becomes its first choice, {number} is 1, and {topic} the
language's own word for teachers. Read the result through.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_ID = "ovos-skill-emkay-out-loud.emkay-voice"
TOPIC = {"ca": "els professors", "da": "lærerne", "de": "die Lehrer", "en": "the teachers", "es": "los profesores", "eu": "irakasleei", "fr": "les professeurs", "gl": "os profesores",
         "it": "gli insegnanti", "nb": "lærerne", "nl": "de leraren", "pt": "os professores", "sv": "lärarna"}


def first(line, lang):
    line = re.sub(r"\(([^()]*)\)", lambda m: m[1].split("|")[0], line)
    return " ".join(line.format(number="1", topic=TOPIC[lang.split("-")[0]]).split())


def main():
    for folder in sorted((ROOT / "locale").iterdir()):
        rows = {first(line, folder.name): intent.name for intent in sorted(folder.glob("*.intent")) for line in intent.read_text(encoding="utf-8").splitlines() if line.strip()}
        (ROOT / f"test/end2end/golden_utterances_{folder.name}.jsonl").write_text("".join(json.dumps(
            {"utterance": u, "lang": folder.name, "skill_id": SKILL_ID, "intent_label": i, "machine_generated": True}, ensure_ascii=False) + "\n" for u, i in rows.items()), encoding="utf-8")


if __name__ == "__main__":
    main()
