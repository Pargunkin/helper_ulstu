from secrets import token_hex

from handlers.logic.reminders import go, back, reset
from services import study_reminders as study, reputation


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
    elif screen in ("pairs", "deadline_lead"):
        task = screen == "deadline_lead"
        if not (
            value.isascii()
            and value.isdigit()
            and len(value) <= 5
            and (0 if task else 1) <= int(value) <= (43200 if task else 1440)
        ):
            return "minutes"
        if task:
            if draft["due"] - int(value) * 60 <= reputation.now().timestamp():
                return "early"
            draft["lead"] = int(value)
            go(draft, "deadline_preview")
        else:
            study.change(uid, lead=int(value))
    elif screen == "deadline_title":
        if not 0 < len(value) <= 100:
            return "title"
        draft.update(title=value, study_page=0)
        go(draft, "subject")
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
    elif action in ("s_groups", "s_pairs", "s_summary", "s_deadlines"):
        draft["study_page"] = 0
        go(draft, action[2:])
    elif action in ("s_toggle", "s_empty"):
        if screen not in ("pairs", "summary", "deadlines"):
            return "stale"
        key = "empty" if action == "s_empty" else screen
        p = study.settings(uid)
        study.change(uid, **{key: not p[key]})
    elif action == "s_clock":
        draft["clock"] = study.settings(uid)["clock"]
        go(draft, "summary_time")
    elif action.startswith("s_lead"):
        return receive_value(uid, draft, action[6:])
    elif action in ("s_next", "s_prev"):
        draft["study_page"] += 1 if action == "s_next" else -1
    elif action.startswith("s_item") or action in ("s_fav", "s_none"):
        if action == "s_none":
            value = ""
        elif action == "s_fav":
            value = draft["favorite"]
        else:
            value = draft["choices"][int(action[6:])]
        if screen == "subject":
            draft["subject"] = value
            go(draft, "date")
        elif screen == "deadlines":
            item = next(
                (dict(r) for r in study.deadlines(uid) if r["id"] == value), None
            )
            if not item:
                return "stale"
            draft["task"] = item
            go(draft, "task")
        else:
            if value not in study.groups():
                return "group"
            study.change(uid, group=value)
            reset(draft)
            go(draft, "study")
    elif action == "s_new":
        draft.update(key=token_hex(12), version=0, deadline=True)
        go(draft, "deadline_title")
    elif action.startswith("s_before"):
        return receive_value(uid, draft, action[8:])
    elif action == "s_save":
        result = study.save_task(uid, draft)
        if result == "early":
            back(uid, draft)
        else:
            reset(draft)
            go(draft, "study")
            go(draft, "deadlines")
        return result
    elif action == "s_remove":
        go(draft, "remove_task")
    elif action == "s_confirm":
        result = study.delete_task(uid, draft["task"]["id"])
        back(uid, draft)
        back(uid, draft)
        return result
