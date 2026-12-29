from data.emoji import (
    ICON_FAVORITE,
    ICON_GROUPS,
    ICON_PREV,
    ICON_REMINDERS_DISABLE,
    ICON_REMINDERS_EMPTY_DAY,
    ICON_REMINDERS_ENABLE,
    ICON_REMINDERS_NEXT,
    ICON_REMINDERS_PAIRS,
    ICON_REMINDERS_SCHEDULE,
    ICON_REMINDERS_TIME,
)

KINDS = {
    "pairs": "О парах",
    "summary": "Личное расписание",
}
KIND_ICONS = {
    "pairs": ICON_REMINDERS_PAIRS,
    "summary": ICON_REMINDERS_SCHEDULE,
}
INTERVALS = {
    5: "5 минут",
    10: "10 минут",
    15: "15 минут",
    30: "30 минут",
    60: "1 час",
    120: "2 часа",
    180: "3 часа",
    240: "4 часа",
    300: "5 часов",
    360: "6 часов",
}


def study_rows(screen, options, row, grid, marker):
    prefs = options["prefs"]
    if screen == "study":
        row(("Выбрать группу", "s_groups", ICON_GROUPS))
        if prefs["group"]:
            row(*[(KINDS[k], "s_" + k, KIND_ICONS[k]) for k in ("pairs", "summary")])
    if screen == "groups" and "favorite" in options:
        row(("Избранная • " + options["favorite"], "s_fav", ICON_FAVORITE))
    if screen in KINDS:
        row(
            (
                "Выключить" if prefs[screen] else "Включить",
                "s_toggle",
                ICON_REMINDERS_DISABLE if prefs[screen] else ICON_REMINDERS_ENABLE,
            )
        )
    if screen == "pairs":
        grid(
            [
                (label, f"s_lead{n}", marker(prefs["lead"] == n))
                for n, label in INTERVALS.items()
            ],
            2,
        )
    if screen == "summary":
        row(
            ("Изменить время", "s_clock", ICON_REMINDERS_TIME),
            ("В дни без пар", "s_empty", ICON_REMINDERS_EMPTY_DAY),
        )
    if screen == "results":
        for i, label in enumerate(options["items"]):
            row((label, f"s_item{i}"))
        arrows = []
        if options["page"]:
            arrows.append(("Назад", "s_prev", ICON_PREV))
        if options["page"] + 1 < options["pages"]:
            arrows.append(("Далее", "s_next", ICON_REMINDERS_NEXT))
        if arrows:
            row(*arrows)
