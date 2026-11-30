"""Deterministic scheduling for Android loading and retry regressions."""
from types import MethodType

from test_android_reporting import load_main_function


class Event:
    def __init__(self, callback, delay):
        self.callback, self.delay, self.cancelled = callback, delay, False

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.callback(0)


class ManualClock:
    def __init__(self):
        self.events = []

    def schedule_once(self, callback, delay=0):
        event = Event(callback, delay)
        self.events.append(event)
        return event


def bind_retry(ui, clock):
    ui._paused, ui._retry_event, ui._retry_attempt = False, None, 0
    for name in ('_cancel_retry', '_schedule_retry'):
        setattr(ui, name, MethodType(load_main_function(name, {'Clock': clock}), ui))
    return ui
