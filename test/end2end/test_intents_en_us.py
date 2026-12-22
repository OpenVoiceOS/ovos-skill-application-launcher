"""End-to-end intent-routing coverage for ovos-skill-application-launcher.

The skill does not register regular intents; it exposes a single fallback
handler (priority 4) that matches "open/launch/close <application>" utterances
through its own padacioso containers and then launches or closes the desktop
application.

These tests drive the real high-priority fallback pipeline with a table of
utterances and assert only the *discriminating* bus signal for each case,
rather than a full ordered message skeleton:

* a matched utterance is consumed by the skill's fallback handler
  (``ovos.skills.fallback.<skill_id>.response`` carries ``result: True``);
* a blacklisted / deictic utterance is declined so the fallback returns no
  result and the utterance is free to reach its rightful skill
  (OVOS-INTENT-2 §4.3 slot-value exclusion).

Asserting the presence/absence of that single signal keeps the tests immune to
message-sequence drift in ovos-core (extra ``ovos.intent.matched`` /
activation frames, reordering of the fallback ping/pong handshake, etc.).

The real launch/close code paths spawn OS processes and inspect the running
process table, which is not deterministic on a CI runner, so the instance's
launch/close side effects are neutralised while the intent-matching and
fallback routing under test run for real.
"""
import gc
from typing import List

import pytest
from ovos_bus_client.message import Message
from ovos_bus_client.session import Session
from ovos_utils.log import LOG

from ovoscope import End2EndTest, get_minicroft

SKILL_ID = "ovos-skill-application-launcher.openvoiceos"
LANG = "en-US"
HANDLER = "ApplicationLauncherSkill.handle_fallback"
FALLBACK_RESPONSE = f"ovos.skills.fallback.{SKILL_ID}.response"

# priority-4 handler lives in the high-priority fallback range
FALLBACK_PIPELINE = ["ovos-fallback-pipeline-plugin-high"]

# utterance -> intent the skill's padacioso matcher should resolve, paired
# with the application name the {application} slot must resolve to. Every
# verb alias from launch.intent / close.intent is represented so a change to
# the open-vocabulary phrasings is caught end-to-end. The expected app name
# is read off the utterance itself (the slot value the user actually said),
# never off a run of the handler, so it is independent of the code under
# test.
LAUNCH_UTTERANCES = [
    ("open firefox", "firefox"),
    ("launch spotify", "spotify"),
    ("start gimp", "gimp"),
    ("run blender", "blender"),
    ("fire up kcalc", "kcalc"),
    ("open the app spotify", "spotify"),
    # politeness / indirect phrasings a real user actually speaks
    ("please open firefox", "firefox"),
    ("can you open spotify", "spotify"),
    ("could you launch gimp for me", "gimp"),
    ("i want to open blender", "blender"),
    ("i need to open blender", "blender"),
    ("pull up spotify", "spotify"),
    ("bring up the calculator", "calculator"),
    ("boot up gimp", "gimp"),
    ("go ahead and start kcalc", "kcalc"),
]
CLOSE_UTTERANCES = [
    ("close chrome", "chrome"),
    ("quit gimp", "gimp"),
    ("kill firefox", "firefox"),
    ("exit spotify", "spotify"),
    ("terminate blender", "blender"),
    ("shut down kcalc", "kcalc"),
    ("close the window firefox", "firefox"),
    # politeness / indirect phrasings a real user actually speaks
    ("please close firefox", "firefox"),
    ("can you close spotify", "spotify"),
    ("could you quit gimp for me", "gimp"),
    ("shut off firefox", "firefox"),
    ("shut spotify down", "spotify"),
    ("i want to close blender", "blender"),
    ("please quit spotify", "spotify"),
]

# utterances whose slot value is excluded by application.blacklist and MUST NOT
# be consumed by the launcher fallback (OVOS-INTENT-2 §4.3). Each cites the
# skill that rightfully owns the phrasing.
BLACKLIST_UTTERANCES = [
    "open it",                 # anaphoric pronoun
    "close that",              # deictic
    "open the door",           # home automation
    "open the garage door",    # home automation
    "close the blinds",        # home automation
    "open the news",           # ovos-skill-news
    "open the weather",        # weather skill
    "shut down the computer",  # power / system skill
    # same slot-exclusions, phrased the way real users combine politeness
    # with the excluded value, to prove the exclusion also holds once the
    # new indirect-verb templates are in play
    "please open the news",           # ovos-skill-news
    "can you open the door",          # home automation
    "shut off the computer",          # power / system skill
    "pull up the weather",            # weather skill
    "bring up the garage door",       # home automation
    "i want to open the blinds",      # home automation
    "could you close the curtains for me",  # home automation
    "can you open it",                # anaphoric pronoun
    "could you close that for me",    # deictic
]

# sibling-confusion negatives: overloaded verbs that other skills legitimately
# own and that MUST NOT be hijacked, even though they share vocabulary with
# "open"/"close" style phrasings. These verbs are intentionally absent from
# launch.intent / close.intent.
VERB_CONFUSION_NEGATIVES = [
    "turn off firefox",   # smart-home "turn off <device>" phrasing
    "turn on firefox",    # smart-home "turn on <device>" phrasing
    "stop firefox",       # OCP/media/timer "stop" phrasing
    "pause spotify",      # OCP media-control phrasing
]


@pytest.fixture(scope="module")
def minicroft(fake_phal):
    """Boot one MiniCroft with a stand-in PHAL plugin (see conftest.py)."""
    LOG.set_level("CRITICAL")
    mc = get_minicroft([SKILL_ID])
    skill = mc.plugin_skills[SKILL_ID].instance
    # keep intent matching real; a stand-in PHAL plugin (conftest.py)
    # records which application the skill asks it to launch or close, so the
    # outcome does not depend on the applications of the runner
    skill.calls = fake_phal(mc.bus)
    yield mc
    # mc.stop() calls bus.ee.remove_all_listeners(), which holds pyee's
    # (non-reentrant) internal lock while it drops `self._events`. If
    # dropping that reference is what frees the last owner of some
    # bound-method listener, CPython runs that owner's __del__ synchronously,
    # right there, still inside the `with self._lock:` block. Any such
    # owner whose __del__ itself calls bus.remove()/remove_listener() (every
    # ovoscope capture/test session does, as a defensive net) then tries to
    # re-acquire the very same lock from the same thread and deadlocks
    # forever -- observed as a 30-minute CI hang on this module's teardown.
    # Clearing the listeners ourselves first, *outside* of pyee's lock,
    # lets any such __del__ run (and re-acquire the lock) normally; by the
    # time mc.stop() takes the lock the dict is already empty, so it has
    # nothing left to free and the reentrancy can't happen.
    ee = getattr(mc.bus, "ee", None)
    if ee is not None:
        events = getattr(ee, "_events", None)
        if events is not None:
            for event in list(events.keys()):
                events.pop(event, None)
        gc.collect()
    mc.stop()


def _capture(minicroft, utterance: str) -> List[Message]:
    """Drive *utterance* through the fallback pipeline, return the bus messages."""
    session = Session(f"e2e-{abs(hash(utterance))}")
    session.lang = LANG
    session.pipeline = list(FALLBACK_PIPELINE)

    message = Message(
        "recognizer_loop:utterance",
        {"utterances": [utterance], "lang": LANG},
        {"session": session.serialize()},
    )

    test = End2EndTest(
        minicroft=minicroft,
        skill_ids=[],
        eof_msgs=["ovos.utterance.handled", "complete_intent_failure"],
        flip_points=["recognizer_loop:utterance"],
        ignore_messages=["speak", "ovos.utterance.speak",
                         "mycroft.audio.play_sound"],
        source_message=message,
        # subset assertion only: we inspect the returned messages ourselves
        # instead of matching a brittle full ordered skeleton
        expected_messages=[],
        test_message_number=False,
        test_boot_sequence=False,
        test_routing=False,
        test_final_session=False,
        verbose=False,
    )
    return test.execute()


def _fallback_consumed(messages: List[Message]) -> bool:
    """True if the launcher fallback handled the utterance (result: True)."""
    for m in messages:
        if m.msg_type == FALLBACK_RESPONSE and m.data.get("result") is True:
            return True
    return False


@pytest.mark.parametrize("utterance,expected_app", LAUNCH_UTTERANCES)
def test_launch_utterance_resolves_the_named_app(minicroft, utterance, expected_app):
    """The fallback must not just fire -- it must resolve {application} to
    the app the user actually named, and ask the PHAL plugin to launch it. A
    "was it consumed" check alone is satisfied by a handler that resolves
    the wrong app, or ignores the slot and launches whatever it likes; the
    stand-in PHAL plugin never touches a real process, so this inspects the
    request the skill sent instead of a process appearing.
    """
    skill = minicroft.plugin_skills[SKILL_ID].instance
    skill.calls.clear()
    messages = _capture(minicroft, utterance)
    assert _fallback_consumed(messages), (
        f"expected {utterance!r} to be handled by the launcher fallback, "
        f"got {[m.msg_type for m in messages]}")
    assert skill.calls == [("launch", expected_app)], (
        f"{utterance!r}: expected a PHAL launch of {expected_app!r}, "
        f"got requests {skill.calls!r}")


@pytest.mark.parametrize("utterance,expected_app", CLOSE_UTTERANCES)
def test_close_utterance_resolves_the_named_app(minicroft, utterance, expected_app):
    """Mirror of the launch case: assert the PHAL plugin is asked to close the
    app the user actually named, not merely that the fallback fired."""
    skill = minicroft.plugin_skills[SKILL_ID].instance
    skill.calls.clear()
    messages = _capture(minicroft, utterance)
    assert _fallback_consumed(messages), (
        f"expected {utterance!r} to be handled by the launcher fallback, "
        f"got {[m.msg_type for m in messages]}")
    assert skill.calls == [("close", expected_app)], (
        f"{utterance!r}: expected a PHAL close of {expected_app!r}, "
        f"got requests {skill.calls!r}")


@pytest.mark.parametrize("utterance", BLACKLIST_UTTERANCES)
def test_blacklisted_utterance_is_declined(minicroft, utterance):
    """Blacklisted / deictic phrasings must fall through, not be hijacked."""
    messages = _capture(minicroft, utterance)
    assert not _fallback_consumed(messages), (
        f"{utterance!r} was unexpectedly hijacked by the launcher fallback; "
        f"its {{application}} slot value should be blacklisted "
        f"(OVOS-INTENT-2 §4.3)")


@pytest.mark.parametrize("utterance", VERB_CONFUSION_NEGATIVES)
def test_confusable_verb_is_declined(minicroft, utterance):
    """Overloaded verbs owned by other skills must never be hijacked."""
    messages = _capture(minicroft, utterance)
    assert not _fallback_consumed(messages), (
        f"{utterance!r} was unexpectedly hijacked by the launcher fallback; "
        f"this verb belongs to another skill's phrasing and must stay out of "
        f"launch.intent / close.intent")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="ovos-skill-application-launcher#177")
@pytest.mark.parametrize("answer", [None, Message("response", {"error": "not running"})],
                         ids=["no PHAL plugin", "close failed"])
def test_a_spoken_error_ends_the_utterance(minicroft, monkeypatch, answer):
    """The user hears the error of the skill and no second answer."""
    skill = minicroft.plugin_skills[SKILL_ID].instance
    spoken = []
    monkeypatch.setattr(skill, "_ask_phal", lambda msg_type, app, message: answer)
    monkeypatch.setattr(skill, "speak_dialog", lambda key, data=None: spoken.append(key))
    messages = _capture(minicroft, "close firefox")
    assert spoken == ["error_no_phal" if answer is None else "error_close"]
    assert _fallback_consumed(messages)
    assert not {"complete_intent_failure", "ovos.intent.unmatched"} & {m.msg_type for m in messages}
