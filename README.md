# Application Launcher
<!-- agent-hint
covers: what the skill does, how to install it, what to say and its settings
source: __init__.py, locale/, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

This [OpenVoiceOS](https://github.com/OpenVoiceOS) skill launches and closes desktop applications by voice.
The skill does no work on the operating system.
It sends requests over the messagebus to the [ovos-PHAL-plugin-app-launcher](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-app-launcher) plugin.

## Install

```bash
uv pip install --prerelease=allow ovos-skill-application-launcher ovos-PHAL-plugin-app-launcher
```

The command allows prereleases because the plugin and the skill releases that use it are prereleases.

- Install the skill in the environment that runs OpenVoiceOS.
- Install the plugin on the device that has the applications, in the environment of the PHAL service.
- Connect that PHAL service to the same messagebus as the skill.
- Restart OpenVoiceOS.

The plugin finds applications through Linux `.desktop` files, so you need a Linux desktop.
The plugin uses `wmctrl`, when it is installed, to close windows.

## What to say

| You say | Result | It answers |
| :--- | :--- | :--- |
| "open firefox" | Launches the application. | A sound. |
| "open firefox", when it runs | Asks you, and launches a new instance only after "yes". | "firefox is already running", "Do you want to launch a new application window" |
| "can you launch firefox for me" | Launches the application. | A sound. |
| "close firefox" | Closes the application. | A sound. |
| "terminate gimp", when the plugin cannot close it | Nothing closes. | "Sorry, I couldn't close gimp." |
| "please open spotify", when no plugin answers | Nothing launches. | "Sorry, no application launcher service is running on this device." |

The skill picks one line of a dialog file at random, so the words of an answer can differ.

In other languages: "abre firefox" (pt-PT), "ouvre firefox" (fr-FR), "starte firefox" (de-DE).
[Voice commands](docs/voice-commands.md) lists the languages and the words that the skill ignores, such as "door".

## Settings

The skill has no settings of its own.
These keys change its behaviour.

| Key | Where | Default | Effect |
| :--- | :--- | :--- | :--- |
| `skills.fallbacks.fallback_priorities` | `mycroft.conf` | `4` | The fallback priority. The key inside it is `ovos-skill-application-launcher.openvoiceos`. |
| `intents.pipeline` | `mycroft.conf` | contains `ovos-fallback-pipeline-plugin-high` | The pipeline must contain the fallback stage that covers the priority. |
| `ask_yesno_plugin` | `settings.json` of the skill | `ovos-yes-no-plugin` | The plugin that reads your "yes" or "no". |

The plugin has its own settings, for example aliases and excluded applications.
See the [plugin README](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-app-launcher#configuration).

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Voice commands](docs/voice-commands.md) | How the skill matches a sentence, the excluded words and the languages. |
| [Bus messages](docs/bus-messages.md) | The messages between the skill and the plugin, and the failure cases. |
| [OVOS technical manual: installer](https://openvoiceos.github.io/beta-technical-manual/ovos-installer/) | How to install more packages on a device that the OVOS installer set up. |

## License

[Apache-2.0](LICENSE)
