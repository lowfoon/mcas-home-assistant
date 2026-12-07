# Copyright (C) 2026 Jeremy Powell
# ARCADIA Integrate MCAS
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSE and NOTICE in this integration directory.

"""Constants for the MCAS integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "mcas"
# The upstream self-updater is not loaded in this fork: it would replace the fork
# with upstream releases and remove the messages feature. Update through HACS.
PLATFORMS = ["sensor", "binary_sensor", "calendar"]

INTEGRATION_VERSION = "2.3.4.1"
GITHUB_REPOSITORY = "lowfoon/mcas-home-assistant"
GITHUB_RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases/latest"
GITHUB_RELEASE_URL = f"https://github.com/{GITHUB_REPOSITORY}/releases"

API_BASE = "https://appsapi.bromcom.com/Nucleus/api"
DISCOVERY_BASE = "https://cloudmis.bromcom.com/Nucleus/api"
TOKEN_PATH = "/token"
SCHOOL_CONTACT_PATH = "/api/v1/mcas/user/schoolcontactinfoV2"
USER_LIST_PATH = "/api/v1/mcas/user/userList"
TIMETABLE_PATH = "/api/v1/timetable/mcas/studentTimetableByWeekStart"
TIMETABLE_YEARS_PATH = "/api/v1/timetable/mcas/years/{student_id}"
ACADEMIC_CALENDAR_PATH = "/api/v1/calendars/mcas/academiccalendar"
ATTENDANCE_PATH = "/api/v1/attendance/mcas/details/{student_id}/{year_id}/-1"
HOMEWORK_PATH = "/api/v1/mcas/homework/extendeddetails/{student_id}/{day}/{month}/{year}"
HOMEWORK_ASSIGNMENTS_PATH = "/api/v1/mcas/assignments"
HOMEWORK_BEHAVIOUR_PATH = "/api/v1/mcas/homework/behaviour"
PAYMENTS_OUTSTANDING_PATH = "/api/v1/mcas/payments/FindOutstandingPayments"
PAYMENTS_BALANCES_PATH = "/api/v1/mcas/payments/FindOutstandingBalances"
PAYMENTS_INSTALLMENTS_PATH = "/api/v1/mcas/payments/findProductsAndPaymentInstalments"
PAYMENTS_STUDENT_BALANCES_PATH = "/api/v1/mcas/payments/getBalancesForStudents"
SCHOOL_CONFIG_PATH = "/api/v1/school/config"
SCHOOL_CONFIG_KEYS = (
    "MCASHomeworkModuleHomeworkModeIsExtended",
    "MCASoffice365OrGoogleAssignmentsEnabled",
)
# Parent inbox and school announcements, as used by the MCAS parent web client.
MESSAGES_PATH = "/api/v1/mcas/user/findMessages/{user_id}/Received"
ANNOUNCEMENTS_PATH = "/api/v1/mcas/announcements/get/{user_id}"
ANNOUNCEMENT_FILE_PATH = "/api/v1/mcas/announcements/getFile/"
ANNOUNCEMENT_FILE_TYPE = "AnnouncementAttachments"
# Attachments are cached for the newest announcements only.
ATTACHMENT_ANNOUNCEMENT_LIMIT = 20
ATTACHMENT_MAX_BYTES = 20 * 1024 * 1024
ATTACHMENT_DIR = ".mcas_attachments"
ATTACHMENT_URL = "/api/mcas/attachment/{entry_id}/{attachment_id}/{filename}"
ATTACHMENT_LINK_LIFETIME_HOURS = 2
EVENT_NEW_MESSAGE = "mcas_new_message"
EVENT_NEW_ANNOUNCEMENT = "mcas_new_announcement"
MESSAGE_STORAGE_KEY = "mcas_messages_seen"
MESSAGE_STORAGE_VERSION = 1
BEHAVIOUR_PATH = "/api/v1/eventRecords/mcas/eventdetails/{student_id}/{year_id}"
BEHAVIOUR_CHRONOLOGICAL_PATH = "/api/v1/eventRecords/mcas/chronologicalEventDetails/{student_id}/{year_id}/-1/0"

# Public client metadata shipped by the official MCAS mobile client. These values
# identify the MCAS application, not the parent account. Parent credentials and
# bearer tokens are never committed to the repository.
APPLICATION_ID = "52C10C82-077F-4E5A-B8CF-4B91D9A71617"
APPLICATION_SECRET = "IFCCLB7AYyI)^0OMDLG#"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_CHILDREN = "children"
CONF_SELECTED_CHILDREN = "selected_children"
CONF_SCHOOL_ID = "school_id"
CONF_CONTACT_ID = "contact_id"
CONF_STUDENT_ID = "student_id"
CONF_NAME = "name"
CONF_SCHOOL_NAME = "school_name"
CONF_TIMETABLE_HISTORY_WEEKS = "timetable_weeks_history"
CONF_TIMETABLE_FUTURE_WEEKS = "timetable_weeks_future"

DEFAULT_TIMETABLE_HISTORY_WEEKS = 0
DEFAULT_TIMETABLE_FUTURE_WEEKS = 1

DEFAULT_UPDATE_INTERVAL = timedelta(minutes=30)
USER_AGENT = "HomeAssistant-MCAS/2.3.4.1"
