import os

# Google Calendar configuration
TIMEZONE = os.getenv(
    "GOOGLE_CALENDAR_TIMEZONE",
    "Asia/Kolkata",
)

CALENDAR_ID = os.getenv(
    "GOOGLE_CALENDAR_ID",
    "primary",
)

# Event defaults
DEFAULT_EVENT_DURATION_MINUTES = 60
DEFAULT_REMINDER_MINUTES = 10

# Event retrieval limits
MAX_RESULTS_LIMIT = 2500
DEFAULT_MAX_RESULTS = MAX_RESULTS_LIMIT

# Recurrence limits
MAX_RECURRENCE_OCCURRENCES = 500
INDEFINITE_RECURRENCE_CHECK_DAYS = 90

# Search configuration
SIMILARITY_THRESHOLD = 0.55

# Week configuration
WEEK_START_DAY = 0