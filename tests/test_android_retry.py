"""Automatic recovery without retrying rejected passwords or stale accounts."""
from types import MethodType, SimpleNamespace
import threading

import pytest

from android_loading_support import ManualClock, bind_retry
from test_android_loading import client_class, fetch_function, session
from test_android_reporting import TODAY, load_main_function
import elnet
import reporting
import signin


def retry_ui():
    s, generation, credentials = session()
    clock, started, screens, results = ManualClock(), [], [], []
    ui = SimpleNamespace(session=s, _loading=True, data={}, _remember_unavailable=False,
                         _loading_screen=lambda message, retry=False: screens.append((message, retry)),
                         _results=results.append,
                         _login_screen=lambda *args, **kwargs: screens.append('login'))
    bind_retry(ui, clock)
    def begin(credentials, automatic=False, retry_attempt=0):
        ui._cancel_retry()
        ui.session.begin(credentials)
        ui._loading, ui._retry_attempt = True, retry_attempt
        started.append((credentials, automatic, retry_attempt))
    ui._begin_load = begin
    for name in ('_refresh', '_load_timeout', '_load_failed', '_load_complete',
                 '_logout', 'on_pause', 'on_resume'):
        setattr(ui, name, MethodType(load_main_function(name, {'signin': signin}), ui))
    return ui, clock, started, screens, results, generation, credentials


def test_connection_failures_retry_automatically_with_a_capped_delay():
    ui, clock, started, screens, _, generation, credentials = retry_ui()
    for attempt in range(7):
        generation = ui.session.generation
        ui._load_failed(generation, credentials, False, True)
        assert not ui.session.current(generation)  # A late response cannot undo the retry.
        assert 'Retrying automatically' in screens[-1][0]
        clock.events[-1].fire()  # No button press.
    assert [event.delay for event in clock.events] == [1, 2, 4, 8, 16, 30, 30]
    assert [call[2] for call in started] == list(range(1, 8))
    assert all(call[1] for call in started)
    assert ui.session.saved and ui.session.store.load() == credentials


def test_watchdog_and_network_failure_cannot_schedule_duplicate_retries():
    ui, clock, started, _, _, generation, credentials = retry_ui()
    ui._load_timeout(generation, credentials)
    ui._load_failed(generation, credentials, False, True)
    ui._load_timeout(generation, credentials)
    assert len(clock.events) == 1
    clock.events[0].fire()
    assert len(started) == 1


@pytest.mark.parametrize('action', ['pause', 'signout'])
def test_background_or_signout_cancels_pending_retry_even_if_callback_was_queued(action):
    ui, clock, started, _, _, generation, credentials = retry_ui()
    ui._schedule_retry(generation, credentials)
    event = clock.events[-1]
    if action == 'pause':
        assert ui.on_pause() is True
    else:
        ui._logout()
    assert event.cancelled
    event.fire()  # Model an event already queued when cancellation happened.
    assert started == []
    if action == 'pause':
        ui.on_resume()
        assert started == [(credentials, True, 0)]
    else:
        assert ui.session.credentials is None and ui.session.store.load() is None


def test_rejected_saved_password_stops_automatic_retry_and_requests_credentials():
    ui, clock, started, screens, _, generation, credentials = retry_ui()
    ui._schedule_retry(generation, credentials)
    event = clock.events[-1]
    ui._load_failed(ui.session.generation, credentials, True, True)
    assert event.cancelled and screens[-1] == 'login'
    event.fire()
    assert started == [] and ui.session.store.load() is None


def test_unexpected_program_error_does_not_become_an_endless_network_retry():
    ui, clock, _, screens, _, generation, credentials = retry_ui()
    ui._load_failed(generation, credentials, False, True, retryable=False)
    assert clock.events == []
    assert 'report could not be opened' in screens[-1][0]
    assert ui.session.saved


def test_success_after_retry_shows_fresh_values_and_resets_the_backoff():
    ui, clock, _, _, results, generation, credentials = retry_ui()
    ui._schedule_retry(generation, credentials)
    clock.events[-1].fire()
    fresh = {'balance': 87.65, 'usage': {'day_dg': 2, 'day_dg_charge': 80}, 'messages': []}
    ui._load_complete(ui.session.generation, fresh)
    assert results == [fresh] and not ui._loading and ui._retry_attempt == 0
    assert ui.session.saved and ui.session.store.load() == credentials


@pytest.mark.parametrize('response', ['timeout', 'empty', 'missing_balance', 'missing_consumption'])
def test_failed_latest_reading_is_not_published_as_success(response):
    client, updates = client_class(), []
    def home(self):
        if response == 'timeout':
            raise elnet.ELNetError('HomeData timed out')
        if response == 'missing_balance':
            return {'Data': {'kWhRecToday': 2}}
        if response == 'missing_consumption':
            return {'Data': {'MeterBal': 100}}
        return {'Data': None}
    client.home = home
    with pytest.raises(elnet.ELNetError):
        fetch_function(client)('http://example.test', 'flat', 'test', today=TODAY,
                               on_update=updates.append)
    assert updates == [] and 'bill' not in client.calls


def test_exhausted_request_slots_wait_for_retry_without_starting_another_request():
    calls, clock = [], ManualClock()
    slots = threading.BoundedSemaphore(2)
    slots.acquire(); slots.acquire()
    ui = SimpleNamespace(_request_slots=slots,
                         _schedule_retry=lambda *args: calls.append(args))
    work = load_main_function('_work', {'Clock': clock,
                                      'fetch': lambda *args, **kwargs: pytest.fail('Extra request started')})
    work(ui, 'test-credentials', 9, True)
    assert len(clock.events) == 1
    clock.events[0].fire()
    assert calls == [(9, 'test-credentials')]


def test_transient_login_error_reaches_the_automatic_retry_after_worker_returns():
    ui, _, started, screens, _, generation, credentials = retry_ui()
    ui._request_slots = threading.BoundedSemaphore(2)
    ui._known_since = lambda *args: None
    callbacks = ManualClock()
    def offline(*args, **kwargs): raise elnet.ELNetError('Connection timed out')
    work = load_main_function('_work', {'Clock': callbacks, 'fetch': offline,
                                       'report': reporting, 'elnet': elnet})
    work(ui, credentials, generation, True)
    callbacks.events[0].fire()
    assert 'Retrying automatically' in screens[-1][0]
    assert ui._retry_event is not None and started == []
    ui._retry_event.fire()
    assert started == [(credentials, True, 1)]
