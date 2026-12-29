from handlers.logic.reminders import go, reset
from services import study_reminders as study


def receive_value(uid, draft, value):
    screen = draft["screen"]
    if screen in ("groups", "results") or (
        screen == "study" and not study.settings(uid)["group"]
    ):
        if not study.matches(value):
            return "group"
        draft.update(query=value, study_page=0)
        if screen in ("study", "groups"):
            go(draft, "results")
    elif screen == "pairs":
        if not (
            value.isascii()
            and value.isdigit()
            and len(value) <= 5
            and 1 <= int(value) <= 1440
        ):
            return "minutes"
        if study.settings(uid)["lead"] == int(value):
            return
        study.change(uid, lead=int(value))
    else:
        return "buttons"


def choose(uid, draft, action):
    screen = draft["screen"]
    if (
        not study.settings(uid)["group"]
        and action != "study"
        and not (
            action == "s_groups"
            and screen == "study"
            or screen in ("groups", "results")
            and (action in ("s_next", "s_prev", "s_fav") or action.startswith("s_item"))
        )
    ):
        reset(draft)
        go(draft, "study")
        return "group"
    if action == "study":
        go(draft, "study")
    elif action in ("s_groups", "s_pairs", "s_summary"):
        draft["study_page"] = 0
        go(draft, action[2:])
    elif action in ("s_toggle", "s_empty"):
        if screen not in ("pairs", "summary"):
            return "stale"
        key = "empty" if action == "s_empty" else screen
        p = study.settings(uid)
        study.change(uid, **{key: not p[key]})
        if action == "s_empty":
            return
        return "disabled" if p[key] else "enabled"
    elif action == "s_clock":
        draft["clock"] = study.settings(uid)["clock"]
        draft.pop("custom_clock", None)
        go(draft, "summary_time")
    elif action.startswith("s_lead"):
        return receive_value(uid, draft, action[6:])
    elif action in ("s_next", "s_prev"):
        draft["study_page"] += 1 if action == "s_next" else -1
    elif action.startswith("s_item") or action == "s_fav":
        value = (
            draft["favorite"]
            if action == "s_fav"
            else draft["choices"][int(action[6:])]
        )
        if value not in study.groups():
            return "group"
        changed = study.settings(uid)["group"] != value
        if changed:
            study.change(uid, group=value)
        reset(draft)
        go(draft, "study")
        return "group_selected" if changed else None
