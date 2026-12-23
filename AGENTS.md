# AGENTS.md

OpenVoiceOS fallback skill that launches and closes desktop applications by voice.
It sends bus requests to `ovos-PHAL-plugin-app-launcher`, which does the work on the operating system.

## Map

| Path | Content |
| :--- | :--- |
| `__init__.py` | The whole skill, class `ApplicationLauncherSkill` |
| `locale/<lang>/` | `launch.intent`, `close.intent`, `application.blacklist`, dialogs, `skill.json` |
| `pyproject.toml` | Package metadata, extras, entry point `ovos-skill-application-launcher.openvoiceos` |
| `version.py` | Version, written by the release workflows |
| `test/` | Unit tests |
| `test/end2end/` | ovoscope tests, golden and negative utterances for each locale |
| `docs/` | User and developer pages, and `check_examples.py` |

## Commands

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e '.[test]'
.venv/bin/python -m pytest test        # .github/workflows/build-tests.yml
.venv/bin/python -m pytest test/end2end  # .github/workflows/ovoscope.yml
ruff check .                           # .github/workflows/lint.yml
python3 docs/check_examples.py         # the pages against the source
```

## Rules that tests and workflows enforce

- Each locale has every `.intent` file of `en-US`, with at least one pattern (`test_every_locale_ships_every_en_us_intent_file`).
- Each locale with intent files has a `golden_utterances_<lang>.jsonl` file (`test_every_shipping_locale_has_a_golden_file`).
- The skill module does not import `subprocess` (`test_no_subprocess_in_skill`).
- The share of routed golden and negative rows is at least `ovoscope_min_routing_rate` in `pyproject.toml`.
- A blacklisted name in any transcription declines the utterance (`test/test_every_utterance_is_matched.py`).
- An answer other than "yes" never launches a running application (`test/test_confirmation_flow.py`).
- A spoken error keeps the utterance (`test_a_spoken_error_ends_the_utterance`).
- The `en-US` locale must exist (`.github/workflows/skill-check.yml`).

## Notes

- The skill has one fallback handler, with priority 4.
- The skill matches with its own `padacioso` containers. It registers no intent with the intent service.
- A change to a documented name, sentence or message needs the same change in `README.md` and `docs/`.
