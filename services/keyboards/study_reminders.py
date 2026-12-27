from data.emoji import ICON_FAVORITE, ICON_GROUPS, ICON_PREV, ICON_NEXT
from data.reminders.study import KINDS, INTERVALS, duration


def study_rows(screen, options, row, grid, marker):
    prefs = options["prefs"]
    if screen == "study":
        row(("Выбрать группу", "s_groups", ICON_GROUPS))
        if prefs["group"]:
            row(*[(KINDS[k], "s_" + k, marker(prefs[k])) for k in ("pairs", "summary")])
    if screen == "groups" and "favorite" in options:
        row(("Избранная • " + options["favorite"], "s_fav", ICON_FAVORITE))
    if screen in KINDS:
        row(("Выключить" if prefs[screen] else "Включить", "s_toggle"))
    if screen == "pairs":
        grid(
            [
                (duration(n), f"s_lead{n}", marker(prefs["lead"] == n))
                for n in INTERVALS
            ],
            2,
        )
        if prefs["lead"] not in INTERVALS:
            row((duration(prefs["lead"]), f"s_lead{prefs['lead']}", marker(True)))
    if screen == "summary":
        row(("Изменить время", "s_clock"))
        row(("В дни без пар", "s_empty", marker(prefs["empty"])))
    if screen == "results":
        for i, label in enumerate(options["items"]):
            row((label, f"s_item{i}"))
        arrows = []
        if options["page"]:
            arrows.append(("Назад", "s_prev", ICON_PREV))
        if options["page"] + 1 < options["pages"]:
            arrows.append(("Далее", "s_next", ICON_NEXT))
        if arrows:
            row(*arrows)
