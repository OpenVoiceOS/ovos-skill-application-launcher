# Bus messages
<!-- agent-hint
covers: the messages between the skill and the PHAL plugin, and the outcome of each response
source: __init__.py
generated: no
verify: python3 docs/check_examples.py
see: voice-commands.md
-->

This page is for a developer who connects the skill to a launcher service, or who looks for the cause of a failure.

## Requests to the plugin

The skill sends each request as a forward of the message that it handles.
It waits 5 seconds for the response.
The response type is the request type with `.response` at the end.

| Request | Request data | Response data that the skill reads |
| :--- | :--- | :--- |
| `ovos.phal.app_launcher.is_running` | `{name}` | `running` |
| `ovos.phal.app_launcher.launch` | `{name}` | `success`, `error` |
| `ovos.phal.app_launcher.close` | `{name}` | `success`, `error` |

`name` is the text that matched `{application}`.

## What happens

```mermaid
flowchart TD
    U["launch command"] --> R["is_running"]
    R -- "no response" --> E["error_no_phal"]
    R -- "running is true" --> Q["ask about a new window"]
    R -- "other response" --> L["launch"]
    Q -- "yes" --> L
    Q -- "no or unclear" --> N["nothing"]
```

A `close` command sends only the `close` request.

| Response to `launch` or `close` | The skill |
| :--- | :--- |
| `success` is true | Plays the acknowledge sound of `sounds.acknowledge` in `mycroft.conf`. |
| Any other response | Speaks `error_launch` or `error_close`, and logs `error`. |
| No response | Speaks `error_no_phal`. |

In each case, the skill keeps the utterance, so no later fallback answers it.

## The question about a new window

When the application runs, the skill sends `<skill_id>.async_prompt` with `{app}` to itself.
It then reports the utterance as handled.
The handler of this message speaks `already_running` and asks `confirm_launch`.
It asks up to five times for a "yes" or a "no".
Only "yes" sends the `launch` request.
The plugin has no request that switches to the window of a running application.

The messages of the fallback stage come from the `FallbackSkill` class of [ovos-workshop](https://github.com/OpenVoiceOS/ovos-workshop).

---
[← Prev](voice-commands.md) · [Home](index.md)
