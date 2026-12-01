"""
The consumers, the code of applications: the log in slices of a month, the
closed sessions of a week; another application, later, its log by the day.
"""

from auth_stub import (
    AuthActivitiesUnit,
    AuthActivitySlicesUnit,
    AuthDailySlicing,
    AuthMonthlySlicing,
    AuthProject,
    AuthSessionSlicesUnit,
    AuthSessionsUnit,
    AuthUnit,
    AuthWeeklySlicing,
)
from ingots_stub import Slot


class ActivitySlicesUnit(AuthActivitySlicesUnit):
    slicing = Slot(AuthMonthlySlicing)


class ActivitiesUnit(AuthActivitiesUnit):
    slices = Slot(ActivitySlicesUnit)


class SessionSlicesUnit(AuthSessionSlicesUnit):
    slicing = Slot(AuthWeeklySlicing)


class SessionsUnit(AuthSessionsUnit):
    slices = Slot(SessionSlicesUnit)


class Auth(AuthUnit):
    activities = Slot(ActivitiesUnit)
    sessions = Slot(SessionsUnit)


class AppProject(AuthProject):
    auth = Slot(Auth)


class DailySlicesUnit(AuthActivitySlicesUnit):
    slicing = Slot(AuthDailySlicing)


class DailyActivitiesUnit(AuthActivitiesUnit):
    slices = Slot(DailySlicesUnit)


class DailyAuth(AuthUnit):
    activities = Slot(DailyActivitiesUnit)
    sessions = Slot(SessionsUnit)


class DailyProject(AuthProject):
    auth = Slot(DailyAuth)
