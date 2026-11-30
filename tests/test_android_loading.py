"""A slow history request must not hide the latest Grid/DG reading."""
from datetime import date, timedelta
from types import SimpleNamespace
import time

import pytest

from test_android_reporting import HOME, RATES, TODAY, load_main_function
import elnet
import reporting
import signin


def client_class():
    class Client:
        calls = []

        def __init__(self, *args): pass
        def login(self): self.calls.append('login')
        def home(self):
            self.calls.append('home')
            return {'Data': {**HOME, 'EBDGStatus': 1, 'MeterBal': 100}}
        def tariff(self):
            self.calls.append('prices')
            return {'Data': [{'TariffType': k, 'TariffCost': p, 'TariffUnit': u}
                             for k, (p, u) in RATES.items()]}
        def slabs(self): return {'Data': {'IsSlabAvailable': False}}
        def resources(self, **kw):
            self.calls.append('resources')
            if kw.get('in_cost'):
                raise elnet.ELNetError('Cost history not supplied')
            first, last = date.fromisoformat(kw['start']), date.fromisoformat(kw['end'])
            names = ['Gas', 'Water'] if kw['resource_type'] == 2 else ['GRID', 'DG']
            return {'_nyla_query': {'Input': 1, 'StartDate': kw['start'], 'EndDate': kw['end']},
                    'Data': {'DigitalInputs': [{'Name': n} for n in names], 'Resources': [
                        {'Axis': (first+timedelta(days=i)).isoformat(), 'Value': [
                            {'DIName': 'DI1', 'DIValue': 2}, {'DIName': 'DI2', 'DIValue': 10}]}
                        for i in range((last-first).days+1)]}}
        def bill(self, year, month):
            self.calls.append('bill')
            return {'Data': {'BillingMonth': f'{year}-{month:02d}',
                             'Cost': {'EB': 85, 'DG': 40, 'Others': 10}, 'TotalAmount': 135}}
    return Client


def fetch_function(client):
    module = SimpleNamespace(**{name: getattr(elnet, name) for name in
                             ('ELNetError', '_get', '_num', 'home_usage', 'tariff_rates',
                              'prev_month', 'parse_bill')}, Client=client)
    return load_main_function('fetch', {'MONTHS': 12, 'date': date, 'timedelta': timedelta,
                                        'elnet': module, 'report': reporting})


@pytest.mark.parametrize('mode,label', [(0, 'Regular electricity (Grid)'), (1, 'Backup generator (DG)')])
def test_power_mode_and_balance_are_published_before_prices_and_bill_history(mode, label):
    client, updates = client_class(), []
    original_home = client.home
    def home(self):
        raw = original_home(self)
        raw['Data']['EBDGStatus'] = mode
        return raw
    client.home = home
    def update(snapshot):
        if not updates:
            assert client.calls == ['login', 'home']
            assert snapshot['mode'] == label and snapshot['balance'] == 100
            assert snapshot['usage']['day_dg_charge'] == 0
        else:
            assert 'bill' not in client.calls
            assert snapshot['rates'] and snapshot['resource_points']['water']
        updates.append(snapshot)
    final = fetch_function(client)('http://example.test', 'flat', 'test', today=TODAY,
                                   months=1, on_update=update)
    assert updates[0]['details_loading'] and not updates[1]['details_loading']
    assert updates[1]['history_loading'] and not final['history_loading']
    assert len(final['rows']) == 1 and updates[0]['rows'] == updates[1]['rows'] == []
    assert updates[0]['rates'] == {}  # Later results did not mutate the first snapshot.


def test_slow_old_bill_does_not_trigger_a_year_of_repeated_timeouts(monkeypatch):
    client, updates, clock = client_class(), [], [0]
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    def slow_bill(self, year, month):
        self.calls.append('slow bill')
        clock[0] = 46
        raise elnet.ELNetError('Timeout')
    client.bill = slow_bill
    final = fetch_function(client)('http://example.test', 'flat', 'test', today=TODAY,
                                   on_update=updates.append)
    assert updates[0]['mode'] == final['mode'] == 'Backup generator (DG)'
    assert client.calls.count('slow bill') == 1
    assert not final['history_loading'] and final['rows'] == []
    assert any('took too long' in message for message in final['messages'])


def test_signout_cancels_further_network_requests_after_the_current_reading():
    client, stop = client_class(), [False]
    def update(data): stop[0] = True
    with pytest.raises(Exception, match='Load cancelled'):
        fetch_function(client)('http://example.test', 'flat', 'test', today=TODAY,
                               on_update=update, cancelled=lambda: stop[0])
    assert client.calls == ['login', 'home']


def session():
    s = signin.Session(signin.MemoryStore())
    credentials = signin.Credentials('http://example.test', 'flat', 'test')
    generation = s.begin(credentials)
    s.remember(generation)
    return s, generation, credentials


def test_first_screen_timeout_keeps_saved_signin_and_invalidates_late_result():
    s, generation, credentials = session()
    shown = []
    ui = SimpleNamespace(session=s, _loading=True,
                         _loading_screen=lambda message, retry: shown.append((message, retry)))
    load_main_function('_load_timeout', {})(ui, generation, credentials)
    assert not ui._loading and not s.current(generation)
    assert s.saved and s.store.load() == credentials and shown[0][1]
    # A result already queued by the old worker cannot replace the retry screen.
    load_main_function('_load_progress', {})(ui, generation, {'mode': 'stale'})
    assert len(shown) == 1


def test_timeout_does_not_interrupt_an_already_visible_reading():
    s, generation, credentials = session()
    ui = SimpleNamespace(session=s, _loading=False)
    load_main_function('_load_timeout', {})(ui, generation, credentials)
    assert s.current(generation)


def test_details_keep_the_selected_page_scroll_and_persistent_water_gap():
    s, generation, _ = session()
    pending, notes = [], []
    clock = SimpleNamespace(schedule_once=lambda callback, delay=0: pending.append(callback))
    content = SimpleNamespace(scroll_y=.35)
    ui = SimpleNamespace(session=s, _loading=False, data={'messages': ['Remembered warning']},
                         _page='resources', content=content,
                         _save_reading_notes=lambda data: notes.append(data['water_gaps']))
    ui._show = lambda page: setattr(content, 'scroll_y', 1)
    update = {'messages': [], 'water_gaps': [(date(2026, 11, 8), None)]}
    load_main_function('_load_progress', {'Clock': clock})(ui, generation, update)
    for callback in pending: callback(0)
    assert ui._page == 'resources' and content.scroll_y == .35
    assert notes == [update['water_gaps']] and 'Remembered warning' in ui.data['messages']


def test_failed_background_details_keep_the_already_published_reading():
    s, generation, credentials = session()
    pending, seen = [], []
    clock = SimpleNamespace(schedule_once=lambda callback, delay=0: pending.append(callback))
    def fetch(*args, on_update, **kwargs):
        on_update({'mode': 'Backup generator'})
        raise RuntimeError('Bad optional report')
    ui = SimpleNamespace(session=s, _known_since=lambda *args: None,
                         _load_progress=lambda g, data: seen.append(data['mode']),
                         _details_failed=lambda g: seen.append('details unavailable'))
    work = load_main_function('_work', {'Clock': clock, 'fetch': fetch, 'report': reporting,
                                       'elnet': elnet})
    work(ui, credentials, generation, True)
    for callback in pending: callback(0)
    assert seen == ['Backup generator', 'details unavailable']
    assert s.store.load() == credentials
