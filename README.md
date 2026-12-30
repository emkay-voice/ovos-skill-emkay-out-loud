# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-emkay-out-loud/main/icon.png' card_color='#05070A' width='50' height='50' style='vertical-align:bottom'/> Emkay Out Loud

Reads [Emkay Out Loud](https://emkay.ai/news/), the magazine about Emkay, aloud and shows its pictures. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

> **Alpha** – built and being tried out, not yet used day to day. It may still change a lot.

## Examples

- "Read Emkay Out Loud"
- "What is in Emkay Out Loud?"
- "Read issue 1 of Emkay Out Loud"
- "What did Emkay Out Loud write about the teachers?"

*The Emkay magazine* works too.

## How it reads

First come the hello and the headlines. Then it reads one story at a time: what you can do, and what to say to try it. On a screen you see the story's picture.

Every story in the magazine has three layers, and so has the reading. After the first one it asks whether you want to know **how it works**, and after that whether you want to look **under the hood**. Say yes, or say nothing and it goes on with the next story. In the end it offers the long article.

While it reads you can say:

| | |
|---|---|
| "next", "skip" | the next story |
| "back" | the story before |
| "again" | this story once more |
| "tell me more" | how it works, and then under the hood |
| "under the hood" | straight to the last layer |
| "number three" | that story |
| "stop" | enough |

It fetches the newest issue from emkay.ai and keeps it, so it can be read again without a network. Nothing is sent anywhere.

## Without the control panel

There is one setting, and it is for those who make the magazine. It is in `~/.config/mycroft/skills/ovos-skill-emkay-out-loud.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `proof` | `false` | Reads the issue that is being made, before it is printed |

```json
{
  "proof": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your line inside its `{ }` and keep the rest. It works at once. The skill keeps `heard_how` here too; leave it be.

## Languages

ca-ES, da-DK, de-DE, en-US, es-ES, eu-ES, fr-FR, gl-ES, it-IT, nb-NO, nl-NL, pt-BR, pt-PT and sv-SE. The magazine is written in English and machine translated to the others. An issue that isn't translated to your language is read in English, and the skill says so first.

All but the English and Danish sentences of the skill are machine translated too. Corrections are very welcome, via [OVOS Localize](https://openvoiceos.github.io/ovos-localize/) or a pull request.

## With the reading pipeline

"Read …" is how one asks [ovos-common-reading-pipeline-plugin](https://github.com/andlo/ovos-common-reading-pipeline-plugin) for a story. This skill tells it the names of the magazine, so from version 0.4.0 it leaves them alone.

## Category

**Information**

## Tags

#emkay #magazine #news #reading

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-emkay-out-loud/issues). What is wrong in the magazine itself goes in [its own](https://github.com/emkay-voice/news/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
