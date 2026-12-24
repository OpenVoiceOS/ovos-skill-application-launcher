# Voice commands
<!-- agent-hint
covers: how the skill matches an utterance, the excluded application names and the supported languages
source: __init__.py, locale/
generated: no
verify: python3 docs/check_examples.py
see: bus-messages.md
-->

This page tells you which sentences the skill takes, and which it leaves to other skills.

## Sentences

The skill has two commands, `launch` and `close`.
Each language lists its sentence patterns in `launch.intent` and `close.intent`.
For English, see [`launch.intent`](../locale/en-US/launch.intent) and [`close.intent`](../locale/en-US/close.intent).
The `{application}` part of a pattern is free text.

| Command | Examples |
| :--- | :--- |
| `launch` | "open firefox", "launch spotify", "run gimp", "i want to start firefox" |
| `close` | "close firefox", "quit gimp", "kill spotify", "shut firefox down" |

## When the skill gets an utterance

The skill is a fallback skill with priority 4.
The stage `ovos-fallback-pipeline-plugin-high` of the intent pipeline calls it.
A pipeline stage before this one can take the utterance first.

The skill matches the two commands itself, with [padacioso](https://github.com/OpenVoiceOS/padacioso).
It reads every transcription of the utterance, not only the first one.
It uses the first transcription that gives a command and a name.

## Names that the skill ignores

A name that contains one of these words or phrases, as whole words, is not an application.
The skill then declines the utterance, even when another transcription of it has a good name.
Each language has its own list in `application.blacklist`.
This is the English list.

| Group | Excluded words |
| :--- | :--- |
| Pronouns | `it`, `this`, `that`, `them`, `these`, `those` |
| Home automation | `door`, `doors`, `garage`, `garage door`, `gate`, `blinds`, `curtains`, `shutters` |
| Other skills | `news`, `camera`, `weather` |
| System and power | `computer`, `system`, `pc` |

For example, the skill does not take "open the garage door" or "shut down the computer".
The rule also excludes an application whose name has one of these words, so the skill does not take "open system monitor".

## Languages

The language of the session selects the patterns.
When a language has no locale of its own, the skill uses a close one, such as a regional variant of the same language.

| Language | Launch | Close | Spoken error messages |
| :--- | :--- | :--- | :--- |
| pt-PT | "abre firefox" | "fecha firefox" | no |
| pt-BR | "abra firefox" | "feche firefox" | no |
| es-CO | "abrir firefox" | "cerrar firefox" | no |
| fr-FR | "ouvre firefox" | "ferme firefox" | no |
| it-IT | "apri firefox" | "chiudi firefox" | no |
| de-DE | "starte firefox" | "beende firefox" | no |
| nl-NL | "open firefox" | "sluit firefox" | no |
| da-DK | "start firefox" | "luk firefox" | yes |
| kab | "ldi firefox" | "mdel firefox" | no |
| hi-IN | not supported | not supported | - |
| bn-IN | not supported | not supported | - |
| mwr | not supported | not supported | - |
| ca-ES | "obre firefox" | "tanca el firefox" | no |
| en-US | "open firefox" | "close firefox" | yes |
| es-ES | "abrir firefox" | "cerrar firefox" | no |
| eu-ES | "abiarazi firefox" | "itxi firefox" | no |
| fa-IR | "firefox باز کن" | "firefox ببند" | no |
| gl-ES | "abrir firefox" | "pechar firefox" | no |
| oc-FR | "avia firefox" | "tampa firefox" | no |
| pl-PL | "otwórz firefox" | "zamknij firefox" | no |
| ru-RU | "запуск firefox" | "Закрыть firefox" | no |
| sv-SE | "starta firefox" | "stäng firefox" | no |

Every supported language has the question about a new window.
"no" in the last column means that the language has no `error_launch`, `error_close` and `error_no_phal` dialog files.
In such a language, the skill speaks the file name, for example `error_launch`, instead of a sentence ([issue #185](https://github.com/OpenVoiceOS/ovos-skill-application-launcher/issues/185)).

---
[Home](index.md) · [Next →](bus-messages.md)
