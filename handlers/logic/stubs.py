"""Реестр текстов карточек разделов.

Сами тексты лежат в data/<домен>/texts.py, здесь только сборка —
обработчику достаточно одного словаря STUB_TEXTS.
"""

from data.docs.texts import (
    DOCS_MILITARY_TEXT,
    DOCS_PASS_APP_TEXT,
    DOCS_PASS_ATM_TEXT,
    DOCS_PASS_TEXT,
    DOCS_SPORT_TEXT,
    DOCS_STUDENT_CARD_TEXT,
)
from data.leaders.texts import LEADERS_TEXT
from data.resources.texts import COS_TEXT, SOFTWARE_TEXT
from data.site.texts import SITE_LABS_TEXT, SITE_SCHEDULE_TEXT, SITE_TEXT
from data.student.texts import SCHOLARSHIP_TEXT, SPORT_TEXT

STUB_TEXTS = {
    "menu_leaders": LEADERS_TEXT,
    "student_site": SITE_TEXT,
    "site_schedule": SITE_SCHEDULE_TEXT,
    "site_labs": SITE_LABS_TEXT,
    "student_scholarship": SCHOLARSHIP_TEXT,
    "student_sport": SPORT_TEXT,
    "student_software": SOFTWARE_TEXT,
    "student_center": COS_TEXT,
    "docs_military": DOCS_MILITARY_TEXT,
    "docs_sport": DOCS_SPORT_TEXT,
    "docs_pass": DOCS_PASS_TEXT,
    "docs_pass_app": DOCS_PASS_APP_TEXT,
    "docs_pass_atm": DOCS_PASS_ATM_TEXT,
    "docs_student_id": DOCS_STUDENT_CARD_TEXT,
}
