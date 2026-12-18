"""The Feature Set: what a situation contains, described without naming brain regions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Feature name -> (plain-English phrase used in explanations, instruction for the AI).
FEATURES: dict[str, tuple[str, str]] = {
    "visual_input": ("seeing", "how much the person is looking at something with open eyes"),
    "visual_motion": ("visible movement", "things seen moving"),
    "objects_seen": ("seeing objects", "recognisable objects, animals, food or tools in view"),
    "written_words": ("written words", "text being read"),
    "faces": ("faces", "faces in view"),
    "places": ("places and scenes", "scenes, rooms, streets or landmarks in view"),
    "sound": ("sound", "any sound heard"),
    "speech_heard": ("hearing speech", "speech heard"),
    "music": ("music", "music heard"),
    "touch": ("touch", "skin contact, including fingers pressing on things"),
    "taste": ("taste", "food or drink in the mouth"),
    "smell": ("smell", "an odour"),
    "pain": ("pain", "physical pain"),
    "body_awareness": ("body sensations", "noticing the body: heartbeat, breath, posture, effort"),
    "hunger": ("hunger", "being hungry"),
    "arousal": ("alertness", "being stirred up, excited or tense, beyond calm wakefulness"),
    "movement": ("moving", "actual voluntary movement (not speech, not imagined)"),
    "movement_imagined": ("imagining movement", "movement only imagined, not carried out"),
    "coordination": ("coordination", "need for precise timing or balance"),
    "practised_skill": ("a practised skill", "a well-learned motor skill or habit being used"),
    "speaking": ("speaking", "speaking or singing aloud"),
    "stopping": ("stopping an action", "cancelling or holding back an action"),
    "language_meaning": ("working out meaning", "understanding the meaning of words or ideas"),
    "focused_attention": ("focused attention", "deliberate concentration"),
    "surprise": ("surprise", "something sudden or unexpected"),
    "working_memory": ("holding things in mind", "keeping information in mind for seconds"),
    "numbers": ("numbers", "counting, quantity or arithmetic"),
    "planning": ("planning", "working out steps or making a decision"),
    "memory_forming": ("forming a memory", "taking in something new that will be remembered"),
    "memory_recall": ("recalling a memory", "remembering a past event"),
    "navigation": ("finding the way", "working out or following a route"),
    "self_reflection": ("thinking about oneself", "thinking about one's own life or feelings"),
    "imagination": ("imagining scenes", "picturing scenes or events that are not present"),
    "thinking_about_others": ("thinking about others", "working out what others think or feel"),
    "external_threat": ("outside danger", "danger or social threat from outside the body"),
    "internal_threat": ("danger inside the body", "alarm from inside the body, e.g. suffocation"),
    "reward_expected": ("expecting a reward", "anticipating something good"),
    "reward_received": ("enjoying a reward", "pleasure or reward happening now"),
    "emotion_regulation": ("calming an emotion", "deliberately calming or reframing a feeling"),
}

FEATURE_NAMES = tuple(FEATURES)

BodySide = Literal["left", "right", "both", "none"]
State = Literal["awake", "deep_sleep", "rem_sleep"]
Status = Literal["ok", "unclear", "self_harm"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    body_side: BodySide = "none"
    state: State = "awake"
    status: Status = "ok"


# One validated 0-1 number per feature, so the table above is the only list to maintain.
Features = type(
    "Features",
    (_Base,),
    {
        "__doc__": "A validated description of one situation.",
        "__module__": __name__,
        "__annotations__": {name: float for name in FEATURE_NAMES},
        **{name: Field(default=0.0, ge=0, le=1) for name in FEATURE_NAMES},
    },
)


def ai_schema() -> dict:
    """JSON Schema sent to the AI. Every field is required; ranges are checked by Features."""
    props: dict = {
        name: {"type": "number", "description": f"0 (absent) to 1 (strong): {hint}"}
        for name, (_, hint) in FEATURES.items()
    }
    props["body_side"] = {
        "type": "string",
        "enum": ["left", "right", "both", "none"],
        "description": "Side of the body that moves or is touched; none if neither applies",
    }
    props["state"] = {"type": "string", "enum": ["awake", "deep_sleep", "rem_sleep"]}
    props["status"] = {"type": "string", "enum": ["ok", "unclear", "self_harm"]}
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }
