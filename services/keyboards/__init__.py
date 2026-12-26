from services.keyboards.main import get_main_menu
from services.keyboards.reminders import get_reminders_keyboard, get_notification_keyboard
from services.keyboards.leaders import (
    get_leaders_keyboard,
    get_consent_keyboard,
    get_rename_keyboard,
    get_rules_keyboard,
    get_nickname_error_keyboard,
    get_admin_result_keyboard,
)

from services.keyboards.student import get_student_menu, get_sport_keyboard

from services.keyboards.docs import (
    get_docs_menu,
    get_docs_item_keyboard,
    get_docs_sport_keyboard,
    get_docs_pass_keyboard,
    get_docs_pass_branch_keyboard,
)

from services.keyboards.resources import (
    get_resources_menu,
    get_resources_item_keyboard,
)

from services.keyboards.about import (
    get_about_keyboard,
    get_developers_about_keyboard,
    get_developers_anon_keyboard,
)

from services.keyboards.common import get_back_menu, get_back_keyboard
from services.keyboards.timetable import (
    PairsAction, get_pairs_menu, get_pairs_search, get_pairs_search_back_keyboard,
    get_pairs_no_match_keyboard, get_pairs_group_keyboard, get_pairs_day,
)
from services.keyboards.onboarding import get_onboarding_keyboard

from services.keyboards.navigation import (
    get_map_keyboard,
    get_floor_keyboard,
    get_auditoriums_keyboard,
    get_place_keyboard,
    get_navigation_menu,
)

from services.keyboards.site import get_site_keyboard, get_site_branch_keyboard

from services.keyboards.faq import (
    get_faq_menu,
    get_faq_back_button,
    get_faq_survive_keyboard,
    get_faq_expelled_keyboard,
    get_faq_slang_keyboard,
    get_faq_prog_slang_keyboard,
    get_faq_friends_keyboard,
    get_faq_academic_keyboard,
    get_faq_transfer_keyboard,
    get_faq_ask_admin_keyboard,
    get_faq_study_places_keyboard,
)

from services.keyboards.wifi import (
    get_faq_wifi_keyboard,
    get_wifi_os_keyboard,
    get_wifi_step_keyboard,
)

from services.keyboards.tools import (
    get_tools_menu,
    get_bell_keyboard,
    get_bell_status_keyboard,
    get_bell_command_keyboard,
    get_weather_keyboard,
    get_weather_result_keyboard,
    get_weather_command_keyboard,
    get_weather_error_keyboard,
    get_weather_error_command_keyboard,
    get_teacher_error_keyboard,
)

from services.keyboards.anon import (
    get_read_button,
    get_end_dialog_button,
    get_anon_welcome_keyboard,
)

__all__ = [
    "get_main_menu",
    "PairsAction",
    "get_pairs_menu",
    "get_pairs_search",
    "get_pairs_search_back_keyboard",
    "get_pairs_no_match_keyboard",
    "get_pairs_group_keyboard",
    "get_pairs_day",
    "get_leaders_keyboard",
    "get_consent_keyboard",
    "get_rename_keyboard",
    "get_rules_keyboard",
    "get_nickname_error_keyboard",
    "get_admin_result_keyboard",
    "get_student_menu",
    "get_sport_keyboard",
    "get_docs_menu",
    "get_docs_item_keyboard",
    "get_docs_sport_keyboard",
    "get_docs_pass_keyboard",
    "get_docs_pass_branch_keyboard",
    "get_resources_menu",
    "get_resources_item_keyboard",
    "get_about_keyboard",
    "get_developers_about_keyboard",
    "get_developers_anon_keyboard",
    "get_back_menu",
    "get_back_keyboard",
    "get_onboarding_keyboard",
    "get_map_keyboard",
    "get_floor_keyboard",
    "get_auditoriums_keyboard",
    "get_place_keyboard",
    "get_navigation_menu",
    "get_site_keyboard",
    "get_site_branch_keyboard",
    "get_faq_menu",
    "get_faq_back_button",
    "get_faq_survive_keyboard",
    "get_faq_expelled_keyboard",
    "get_faq_slang_keyboard",
    "get_faq_prog_slang_keyboard",
    "get_faq_friends_keyboard",
    "get_faq_academic_keyboard",
    "get_faq_transfer_keyboard",
    "get_faq_ask_admin_keyboard",
    "get_faq_study_places_keyboard",
    "get_faq_wifi_keyboard",
    "get_wifi_os_keyboard",
    "get_wifi_step_keyboard",
    "get_tools_menu",
    "get_reminders_keyboard",
    "get_notification_keyboard",
    "get_bell_keyboard",
    "get_bell_status_keyboard",
    "get_bell_command_keyboard",
    "get_weather_keyboard",
    "get_weather_result_keyboard",
    "get_weather_command_keyboard",
    "get_weather_error_keyboard",
    "get_weather_error_command_keyboard",
    "get_teacher_error_keyboard",
    "get_read_button",
    "get_end_dialog_button",
    "get_anon_welcome_keyboard",
]
