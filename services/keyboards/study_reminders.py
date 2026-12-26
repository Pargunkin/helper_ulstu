from data.emoji import ICON_DELETE, ICON_FAVORITE, ICON_GROUPS, ICON_PREV, ICON_NEXT
from data.reminders.study import KINDS


def study_rows(screen, options, row, grid, marker):
    prefs = options["prefs"]
    if screen == "study":
        row(("Выбрать группу", "s_groups", ICON_GROUPS))
        for key, label in KINDS.items():
            row((label, "s_" + key, marker(prefs[key])))
        row(
            (
                "Выключить подписку" if prefs["enabled"] else "Включить подписку",
                "s_toggle",
            )
        )
    if screen == "groups" and "favorite" in options:
        row(("Избранная • " + options["favorite"], "s_fav", ICON_FAVORITE))
    if screen in KINDS:
        row(("Выключить" if prefs[screen] else "Включить", "s_toggle"))
    if screen == "pairs":
        values = sorted({5, 10, 15, 30, 60, prefs["lead"]})
        grid(
            [(f"{n} мин.", f"s_lead{n}", marker(prefs["lead"] == n)) for n in values], 3
        )
    if screen == "summary":
        row(("Изменить время", "s_clock"))
        row(("В дни без пар", "s_empty", marker(prefs["empty"])))
    if screen in ("results", "subject", "deadlines"):
        for i, label in enumerate(options["items"]):
            row((label, f"s_item{i}"))
        arrows = []
        if options["page"]:
            arrows.append(("Назад", "s_prev", ICON_PREV))
        if options["page"] + 1 < options["pages"]:
            arrows.append(("Далее", "s_next", ICON_NEXT))
        if arrows:
            row(*arrows)
    if screen == "deadlines":
        row(("Добавить", "s_new"))
    if screen == "subject":
        row(("Без предмета", "s_none"))
    if screen == "deadline_lead":
        grid(
            [
                ("В срок", "s_before0"),
                ("За час", "s_before60"),
                ("За день", "s_before1440"),
                ("За неделю", "s_before10080"),
            ],
            2,
        )
    if screen == "deadline_preview":
        row(("Сохранить", "s_save"))
    if screen in ("deadline_title", "deadline_lead", "deadline_preview", "subject"):
        row(("Отмена", "cancel"))
    if screen == "task":
        row(("Удалить", "s_remove", ICON_DELETE))
    if screen == "remove_task":
        row(("Да, удалить", "s_confirm", ICON_DELETE), ("Отмена", "back"))
