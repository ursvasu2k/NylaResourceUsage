"""Read-only utility statements in language residents can understand."""
import json
import threading
from datetime import date, timedelta
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.effects.scroll import ScrollEffect
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner

import elnet
import reporting as report
import signin

DEFAULT_SERVER = "http://43.225.25.220:8091"
DEVELOPER_NAME = 'Vaasu Kolla'
__author__ = DEVELOPER_NAME
MONTHS = 12
BG_PAGE = (0.96, 0.97, 0.98, 1)
INK = (0.10, 0.15, 0.20, 1)
MUTED = (0.33, 0.40, 0.47, 1)
BROWN = (0.47, 0.25, 0.0, 1)
HEAD_BG = (0.85, 0.89, 0.93, 1)
HILITE = (1.0, 0.93, 0.70, 1)
GOOD = (0.89, 0.96, 0.91, 1)
ACCENT = (0.11, 0.42, 0.60, 1)


def wrap_label(text, color=INK, font=14, bold=False):
    # Server text is plain text, never executable Kivy markup.
    lbl = Label(text=str(text), color=color, bold=bold, font_size=dp(font),
                size_hint_y=None, halign="left", valign="middle")
    lbl.bind(width=lambda w, *_: setattr(w, "text_size", (max(dp(20), w.width), None)),
             texture_size=lambda w, size: setattr(w, "height", size[1] + dp(10)))
    return lbl


def credit_label():
    label = Label(text='Vaasu', color=(0.65, 0.67, 0.70, 1),
                  font_size=dp(7), size_hint_y=None, height=dp(18),
                  halign='right', valign='bottom')
    label.bind(size=lambda widget, size: setattr(widget, 'text_size', size))
    return label


class Table(BoxLayout):
    """Rows expand to show every word; values are never cut off or rounded away."""
    def __init__(self, headings, weights=None, **kwargs):
        super().__init__(orientation='vertical', size_hint_y=None, spacing=dp(1), **kwargs)
        self.weights = weights or [1] * len(headings)
        self.bind(minimum_height=self.setter('height'))
        self.add_row(headings, bg=HEAD_BG, bold=True)

    def add_row(self, values, bg=None, bold=False):
        row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(1))
        for text, weight in zip(values, self.weights):
            cell = Label(text=str(text), color=INK, bold=bold, font_size=dp(13),
                         size_hint_x=weight, halign='left', valign='middle', padding=(dp(6), dp(6)))
            if bg:
                with cell.canvas.before:
                    Color(*bg)
                    rect = Rectangle(pos=cell.pos, size=cell.size)
                cell.bind(pos=lambda w, *_args, r=rect: setattr(r, 'pos', w.pos),
                          size=lambda w, *_args, r=rect: setattr(r, 'size', w.size))
            cell.bind(width=lambda w, *_: setattr(w, 'text_size', (max(dp(10), w.width-dp(12)), None)))
            cell.bind(texture_size=lambda *_args, owner=row: setattr(owner, 'height',
                      max([dp(38)] + [c.texture_size[1]+dp(18) for c in owner.children])))
            row.add_widget(cell)
        self.add_widget(row)


class ReportShell(FloatLayout):
    """Fixed, opaque navigation painted after the scrolling report."""
    def __init__(self, header, content, footer, **kwargs):
        super().__init__(**kwargs)
        self.header, self.content, self.footer = header, content, footer
        for widget in (header, content, footer):
            widget.size_hint = (None, None)
        # Draw the controls last, with their own background as a second guard.
        self.add_widget(content)
        for widget in (header, footer):
            with widget.canvas.before:
                Color(*BG_PAGE)
                rect = Rectangle(pos=widget.pos, size=widget.size)
            widget.bind(pos=lambda w, *_args, r=rect: setattr(r, 'pos', w.pos),
                        size=lambda w, *_args, r=rect: setattr(r, 'size', w.size))
            self.add_widget(widget)
        self.bind(pos=self._arrange, size=self._arrange)
        header.bind(minimum_height=self._arrange)
        self._arrange()

    def _arrange(self, *_):
        pad, gap = dp(14), dp(8)
        width = max(0, self.width-2*pad)
        self.header.width = self.footer.width = self.content.width = width
        self.header.height = self.header.minimum_height
        self.header.pos = (self.x+pad, self.top-pad-self.header.height)
        self.footer.pos = (self.x+pad, self.y+pad)
        self.content.pos = (self.x+pad, self.footer.top+gap)
        self.content.height = max(0, self.header.y-gap-self.content.y)


def fetch(server, username, password, months=MONTHS, today=None, known_since=None,
          on_update=None, cancelled=None, time_budget=45):
    from copy import deepcopy
    from time import monotonic

    class Cancelled(Exception):
        pass

    today = today or report.community_now().date()
    client = elnet.Client(server, username, password)
    deadline = monotonic() + time_budget

    def read(method, *args, **kwargs):
        if cancelled and cancelled():
            raise Cancelled('Load cancelled')
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise elnet.ELNetError('Server took too long')
        client.timeout = min(8, remaining)
        return method(*args, **kwargs)

    def publish():
        if on_update:
            on_update(deepcopy(result))

    read(client.login)
    result = {'today': today, 'flat_id': username, 'balance': None, 'mode': 'Not shared', 'usage': {},
              'rows': [], 'rates': {}, 'power_points': {}, 'power_cost_points': {},
              'resource_points': {}, 'resource_cost_points': {}, 'water_gaps': [],
              'flat_rate_confirmed': False, 'messages': [], 'deduction_totals': {},
              'details_loading': True, 'history_loading': months > 0}
    home = elnet._get(read(client.home), 'Data')
    if not isinstance(home, dict) or not home:
        raise elnet.ELNetError('The latest electricity reading was not supplied')
    result['balance'] = elnet._num(elnet._get(home, 'MeterBal', 'Balance'))
    mode = elnet._num(elnet._get(home, 'EBDGStatus'))
    result['mode'] = {0: 'Regular electricity (Grid)', 1: 'Backup generator (DG)'}.get(mode, 'Not shared')
    result['usage'] = elnet.home_usage(home)
    if result['balance'] is None or not any(result['usage'].get(key) is not None
                                           for key in ('day_eb', 'day_dg', 'month_eb', 'month_dg')):
        raise elnet.ELNetError('The latest balance or consumption was not supplied')
    result['home_checked'] = report.community_now().strftime('%d %b %Y, %I:%M:%S %p IST')
    # Show the live power mode and balance before optional reports can delay them.
    publish()
    try:
        result['rates'] = elnet.tariff_rates(read(client.tariff))
    except elnet.ELNetError:
        result['messages'].append('Prices could not be loaded. Ask the facilities team for the rate card.')
    try:
        rules = elnet._get(read(client.slabs), 'Data') or {}
        flag = elnet._get(rules, 'IsSlabAvailable')
        result['flat_rate_confirmed'] = flag in (False, 0, 'false', 'False')
    except elnet.ELNetError:
        pass
    start = min(today.replace(day=1), today-timedelta(days=today.weekday()))
    for key, kind, cost in [('power_points', 1, False), ('resource_points', 2, False),
                            ('power_cost_points', 1, True), ('resource_cost_points', 2, True)]:
        try:
            raw = read(client.resources, period_code=1, start=start.isoformat(), end=today.isoformat(),
                       in_cost=cost, resource_type=kind)
            points = report.dated_resources(raw)
            result[key] = {('eb' if k == 'grid' else k): v for k, v in points.items()}
        except elnet.ELNetError:
            if cost and kind == 2:
                result['messages'].append('The server has not shared separate gas and water charges. Estimates are not actual deductions.')
        if key == 'resource_points':
            # Read history even when last month's bill is not yet available.
            # This also detects a reporting gap after a fresh install in a new month.
            y, m = elnet.prev_month(today.year, today.month)
            first, last = report.month_bounds(y, m)
            try:
                history = report.dated_resources(read(client.resources, period_code=1,
                    start=first.isoformat(), end=last.isoformat(), resource_type=2, in_cost=False))
                for name, points in history.items():
                    result[key][name] = {**points, **result[key].get(name, {})}
            except elnet.ELNetError:
                result['messages'].append('Last month’s gas and water readings could not be loaded. Earlier reporting gaps cannot be checked.')
    water = result['resource_points'].get('water', {})
    result['water_gaps'] = report.water_gaps(water, known_since)
    result['details_loading'] = False
    publish()
    y, m = elnet.prev_month(today.year, today.month)
    for _ in range(months):
        try:
            bill = elnet.parse_bill(read(client.bill, y, m))
            if bill:
                bill['month'] = bill['month'] or f'{y}-{m:02d}'
                bill['resource_points'] = {}
                if report.bill_month_matches(bill['month'], y, m):
                    bill['start'], bill['end'] = report.month_bounds(y, m)
                    try:
                        history = read(client.resources, period_code=1, start=bill['start'].isoformat(),
                                       end=bill['end'].isoformat(), resource_type=2)
                        bill['resource_points'] = report.dated_resources(history)
                    except elnet.ELNetError:
                        pass
                bill['water_gaps'] = report.water_gaps(bill['resource_points'].get('water', {}), known_since)
                result['rows'].append(bill)
        except elnet.ELNetError:
            pass
        y, m = elnet.prev_month(y, m)
    result['rows'].reverse()
    result['history_loading'] = False
    if monotonic() >= deadline:
        result['messages'].append('Some details took too long to load. Missing amounts are not zero. Tap Refresh to try again.')
    return result


class Nyla(App):
    def build(self):
        self.title = 'Nyla - my utility charges'
        Window.clearcolor = BG_PAGE
        self.root = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(8))
        self.data, self._loading = {}, False
        self._resume_refresh_pending = False
        self._paused = False
        self._retry_event = None
        self._retry_attempt = 0
        self._request_slots = threading.BoundedSemaphore(2)
        self._remember_unavailable = False
        try:
            self.session = signin.Session(signin.create_store())
        except signin.StorageError:
            self.session = signin.Session(signin.MemoryStore())
            self._remember_unavailable = True
        try:
            credentials = self.session.restore()
        except signin.StorageError:
            credentials = None
            self._login_screen(message='Saved sign-in could not be opened. Please sign in again.')
        else:
            if credentials:
                generation = self.session.generation
                Clock.schedule_once(lambda _dt: self._begin_load(credentials, automatic=True)
                                    if self.session.current(generation) else None, 0)
                self._loading_screen('Opening your saved account...')
            else:
                self._login_screen()
        return self.root

    def _login_screen(self, credentials=None, message=''):
        self.root.clear_widgets()
        self.root.add_widget(wrap_label('My home’s utility charges', font=22, bold=True))
        self.server = TextInput(text=credentials.server if credentials else DEFAULT_SERVER, multiline=False, size_hint_y=None, height=dp(46))
        self.user = TextInput(text=credentials.username if credentials else '', hint_text='Your flat / user ID', multiline=False, size_hint_y=None, height=dp(46))
        self.pw = TextInput(text=credentials.password if credentials else '', hint_text='Your password', password=True, multiline=False, size_hint_y=None, height=dp(46))
        self.root.add_widget(wrap_label('Community server address', color=MUTED, font=12))
        for field in (self.server, self.user, self.pw):
            self.root.add_widget(field)
        self.btn = self.button('Show my usage and charges', self._go)
        self.root.add_widget(self.btn)
        self.status = wrap_label(message, color=BROWN)
        self.root.add_widget(self.status)
        self.root.add_widget(wrap_label('We only read your utility records. Your sign-in is kept securely on this phone. Use Sign out to remove it or use a different account.', color=MUTED, font=12))
        self.root.add_widget(Label())
        self.root.add_widget(credit_label())

    def _loading_screen(self, message, retry=False):
        self.root.clear_widgets()
        self.root.add_widget(wrap_label('My home’s utility charges', font=22, bold=True))
        credentials = self.session.credentials
        if credentials:
            self.root.add_widget(wrap_label('Flat / user ID: '+credentials.username, bold=True))
        self.root.add_widget(wrap_label(message, color=BROWN))
        if retry:
            self.root.add_widget(self.button('Retry now', self._refresh))
        self.root.add_widget(self.button('Sign out / use another account', self._logout))
        self.root.add_widget(Label())
        self.root.add_widget(credit_label())

    def button(self, text, callback):
        button = Button(text=text, size_hint_y=None, height=dp(46), background_normal='',
                        background_color=ACCENT, color=(1, 1, 1, 1), font_size=dp(13))
        button.bind(on_release=callback)
        return button

    def _go(self, *_):
        server, user, password = self.server.text.strip(), self.user.text.strip(), self.pw.text
        if not server or not user or not password:
            self.status.text = 'Enter the server address, your flat ID and password.'
            return
        self._begin_load(signin.Credentials(server, user, password), automatic=False)

    def _begin_load(self, credentials, automatic=False, retry_attempt=0):
        self._cancel_retry()
        try:
            generation = self.session.begin(credentials)
        except ValueError:
            self._login_screen(credentials, 'Enter a valid server address, flat ID and password.')
            return
        self._loading = True
        self._retry_attempt = retry_attempt
        self._loading_screen('Checking your power mode and balance...')
        Clock.schedule_once(lambda _dt: self._load_timeout(generation, credentials), 25)
        threading.Thread(target=self._work, args=(credentials, generation, automatic), daemon=True).start()

    def _load_timeout(self, generation, credentials):
        if self.session.current(generation) and self._loading:
            self._schedule_retry(generation, credentials)

    def _cancel_retry(self):
        event = getattr(self, '_retry_event', None)
        if event is not None:
            event.cancel()
        self._retry_event = None

    def _schedule_retry(self, generation, credentials):
        if not self.session.current(generation) or self._paused:
            return
        self._cancel_retry()
        waiting_generation = self.session.begin(credentials)
        attempt = self._retry_attempt + 1
        delay = min(30, 2 ** min(attempt - 1, 5))
        wait_unit = 'second' if delay == 1 else 'seconds'
        self._loading = False
        self._loading_screen(
            f'Could not get the latest reading yet. Retrying automatically in {delay} '
            f'{wait_unit} while Nyla is open. Your sign-in details are kept.', retry=True)
        def retry(_dt):
            if self.session.current(waiting_generation) and not self._paused:
                self._retry_event = None
                self._begin_load(credentials, automatic=True, retry_attempt=attempt)
        self._retry_event = Clock.schedule_once(retry, delay)

    def _refresh(self, *_):
        if not self._loading and self.session.credentials:
            self._begin_load(self.session.credentials, automatic=True)

    def _known_since(self, server, user):
        try:
            state = json.loads((Path(self.user_data_dir) / 'reading-notes.json').read_text())
            return report.parse_date(state.get(report.account_key(server, user)))
        except (OSError, ValueError):
            return None

    def _work(self, credentials, generation, automatic):
        if not self._request_slots.acquire(blocking=False):
            Clock.schedule_once(lambda _dt: self._schedule_retry(generation, credentials))
            return
        published = False
        def update(data):
            nonlocal published
            published = True
            data['account_key'] = report.account_key(credentials.server, credentials.username)
            Clock.schedule_once(lambda _dt, result=data: self._load_progress(generation, result))
        try:
            server, user = credentials.server, credentials.username
            data = fetch(server, user, credentials.password, known_since=self._known_since(server, user),
                         on_update=update, cancelled=lambda: not self.session.current(generation))
            data['account_key'] = report.account_key(server, user)
        except Exception as err:
            # A login timeout is a connection failure, not rejected credentials.
            rejected = isinstance(err, elnet.AuthenticationError)
            retryable = isinstance(err, elnet.ELNetError)
            if published:
                Clock.schedule_once(lambda _dt: self._details_failed(generation))
            else:
                Clock.schedule_once(lambda _dt, auth=rejected, again=retryable: self._load_failed(
                    generation, credentials, auth, automatic, retryable=again))
        else:
            Clock.schedule_once(lambda _dt, result=data: self._load_progress(generation, result))
        finally:
            self._request_slots.release()

    def _load_progress(self, generation, data):
        if not self.session.current(generation):
            return
        if self._loading:
            self._load_complete(generation, data)
            return
        # Preserve the selected page and scroll position as details arrive.
        for message in self.data.get('messages', []):
            if message not in data['messages']:
                data['messages'].append(message)
        self.data = data
        self._save_reading_notes(data)
        page, position = self._page, self.content.scroll_y
        self._show(page)
        Clock.schedule_once(lambda _dt: setattr(self.content, 'scroll_y', position)
                            if self.session.current(generation) and self._page == page else None, 0)

    def _details_failed(self, generation):
        if not self.session.current(generation):
            return
        self.data['details_loading'] = self.data['history_loading'] = False
        self.data['messages'].append('Some details could not load. Available readings are still shown. Tap Refresh to try again.')
        self._show(self._page)

    def _load_failed(self, generation, credentials, rejected, automatic, retryable=True):
        if not self.session.current(generation):
            return
        self._loading = False
        if rejected:
            self._cancel_retry()
            self.data = {}
            try:
                self.session.sign_out()
                message = 'Sign-in was rejected. Please check your flat ID and enter your password again.'
            except signin.StorageError:
                message = 'Sign-in was rejected. The old saved sign-in could not be removed; try Sign out again.'
            self._login_screen(signin.Credentials(credentials.server, credentials.username, ''), message)
        elif retryable:
            self._schedule_retry(generation, credentials)
        else:
            self._loading_screen('The report could not be opened. Your sign-in details are kept. Please reopen Nyla or use Retry now.', retry=True)

    def _load_complete(self, generation, data):
        if not self.session.current(generation):
            return
        self._loading = False
        self._retry_attempt = 0
        self._cancel_retry()
        try:
            if self._remember_unavailable:
                raise signin.StorageError('Secure storage unavailable')
            self.session.remember(generation)
        except signin.StorageError:
            data['messages'].append('Signed in for now, but this phone could not save your sign-in securely. You may need to sign in again next time.')
        if hasattr(self, 'pw'):
            self.pw.text = ''
        self._results(data)

    def _save_reading_notes(self, data):
        if data['water_gaps']:
            path = Path(self.user_data_dir) / 'reading-notes.json'
            try:
                state = json.loads(path.read_text()) if path.exists() else {}
                state[data['account_key']] = max(first for first, _ in data['water_gaps']).isoformat()
                path.write_text(json.dumps(state))
            except (OSError, ValueError):
                pass

    def _results(self, data):
        self.data = data
        self._save_reading_notes(data)
        self.root.clear_widgets()
        header = self._col()
        credentials = self.session.credentials
        flat_id = data.get('flat_id') or (credentials.username if credentials else 'Not shared')
        header.add_widget(wrap_label('Logged in flat: '+str(flat_id), font=13, bold=True))
        header.add_widget(wrap_label(f"Prepaid balance: {report.money(data['balance'])}\nPower now: {data['mode']}", font=15, bold=True))
        nav = GridLayout(cols=2, size_hint_y=None, height=dp(96), spacing=dp(4))
        for key, label in [('overview', 'Usage & costs'), ('resources', 'Gas & Water by day'), ('bills', 'Past bills'), ('rates', 'Prices')]:
            nav.add_widget(self.button(label, lambda _w, k=key: self._show(k)))
        header.add_widget(nav)
        self.content = ScrollView(do_scroll_x=False, effect_cls=ScrollEffect,
                                  always_overscroll=False, bar_width=dp(2))
        footer = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(66), spacing=dp(2))
        actions = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(4))
        actions.add_widget(self.button('Refresh', self._refresh))
        actions.add_widget(self.button('Sign out', self._logout))
        footer.add_widget(actions)
        footer.add_widget(credit_label())
        # The login root remains stable; this child owns the fixed report panes.
        self.shell = ReportShell(header, self.content, footer)
        self.root.add_widget(self.shell)
        self.period = 'month'
        self._show('overview')

    def _logout(self, *_):
        self._cancel_retry()
        try:
            self.session.sign_out()
        except signin.StorageError:
            self._loading_screen('Could not remove the saved sign-in. Please try Sign out again.')
            return
        if hasattr(self, 'pw'):
            self.pw.text = ''
        self._loading = False
        self.data = {}
        self._login_screen()

    def on_pause(self):
        self._paused = True
        self._cancel_retry()
        credentials = self.session.credentials
        self._resume_refresh_pending = credentials is not None
        if credentials:
            # Invalidate pre-pause responses without clearing the saved account.
            self.session.begin(credentials)
            self._loading = False
        return True

    def on_resume(self):
        self._paused = False
        # Android may also send on_resume at startup, without a preceding pause.
        if not self._resume_refresh_pending:
            return
        self._resume_refresh_pending = False
        self._refresh()

    def _col(self):
        box = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(8))
        box.bind(minimum_height=box.setter('height'))
        return box

    def _show(self, key):
        self._page = key
        if self.content.effect_y:
            self.content.effect_y.cancel()
            self.content.effect_y.velocity = 0
        self.content.clear_widgets()
        box = self._col()
        {'overview': self._overview, 'resources': self._resources, 'bills': self._bills, 'rates': self._rates}[key](box)
        self.content.add_widget(box)
        self.content.scroll_y = 1
        Clock.schedule_once(lambda _dt: setattr(self.content, 'scroll_y', 1), 0)

    def _card(self, box, title, values, warning=False):
        box.add_widget(wrap_label(title, bold=True, font=17, color=BROWN if warning else INK))
        table = Table(['Item', 'Your reading / amount'], weights=[0.4, 0.6])
        for label, value in values:
            table.add_row([label, value], bg=HILITE if warning else None)
        box.add_widget(table)

    def _warning(self, box, start, end):
        gap = report.gap_for(self.data['water_gaps'], start, end)
        if gap:
            box.add_widget(wrap_label(f'Water readings may be missing since {gap:%d %B %Y}. A zero on the server does not mean you used no water. Ask the facilities team to check the meter and its connection.', color=BROWN, bold=True))
        return gap

    def _breakdown(self, box, data, period):
        table = Table(['Utility', 'Usage, price and charges'], weights=[0.22, 0.78])
        for row in report.utility_breakdown(data, period):
            lines = [f"Used: {row['used']}", f"Unit price: {row['price']}",
                     f"Actual charged: {row['actual']}", f"Estimated cost: {row['estimate']}",
                     f"Readings: {row['reading']}"]
            if row['actual'] != report.UNKNOWN:
                lines.append('Difference: '+row['difference'])
            table.add_row([row['name'], '\n'.join(lines)], bg=HILITE if row['warning'] else None)
        box.add_widget(table)

    def _overview(self, box):
        controls = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
        for key, label in [('day', 'Today'), ('week', 'This week'), ('month', 'This month')]:
            controls.add_widget(self.button(label, lambda _w, k=key: self._period(k)))
        box.add_widget(controls)
        today = self.data['today']
        start = report.period_start(today, self.period)
        box.add_widget(wrap_label(f'{start:%d %b %Y} to {today:%d %b %Y}', color=MUTED))
        if self.data.get('details_loading'):
            box.add_widget(wrap_label('Loading prices, gas and water readings...', color=MUTED, font=12))
        if self.data.get('home_checked'):
            box.add_widget(wrap_label('Electricity and balance checked: '+self.data['home_checked'], color=MUTED, font=12))
        self._warning(box, start, today)
        box.add_widget(wrap_label('Your utility breakdown', font=18, bold=True))
        box.add_widget(wrap_label('Actual charged = amount shared by the server. Estimated cost = recorded usage × current listed price. Missing readings mean the full cost is unknown.', color=MUTED, font=12))
        self._breakdown(box, self.data, self.period)
        box.add_widget(wrap_label('One electricity unit = 1 kWh. Gas and water are reported as meter counts (pulses). Litres of water or gas volume per count have not been shared.', color=MUTED, font=12))
        deductions, remainder = report.deduction_check(self.data, self.period)
        self._card(box, 'Where did my balance go?', deductions)
        box.add_widget(wrap_label('Remaining deduction = total deducted minus grid, generator and other known charges. It may include gas, water or other fees. A balance by itself is not the total deducted. The server has not shared an all-utilities total for this period.', color=MUTED, font=12))
        self._card(box, 'Gas & Water (estimated)', report.others_rows(
            self.data['resource_points'], self.data['rates'], start, today,
            self.data['water_gaps'], remainder, amount_label='Remaining deduction (not itemized)'))
        box.add_widget(wrap_label('Expected cost means usage × the listed price. Electricity units and charges come from the same server response for Today/This month. The server rounds those units, so small paise differences can occur. Weekly amounts need separate cost history. A difference does not prove overcharging. Gas/water estimates assume one meter count per price-list pulse. Confirm this with the facilities team. Water estimates are not shown for a possible reporting gap.', color=MUTED, font=12))
        for message in self.data['messages']:
            box.add_widget(wrap_label(message, color=MUTED, font=12))
        box.add_widget(wrap_label(report.GAS_WATER_NOTE, color=MUTED, font=12))

    def _period(self, key):
        self.period = key
        self._show('overview')

    def _resources(self, box):
        box.add_widget(wrap_label('Gas & Water by day', font=18, bold=True))
        if self.data.get('details_loading'):
            box.add_widget(wrap_label('Loading gas and water readings. Power is ready under Usage & costs.', color=MUTED))
            return
        today = self.data['today']
        months = sorted({today.replace(day=1)} | {day.replace(day=1)
            for points in self.data['resource_points'].values() for day in points if day <= today}, reverse=True)
        labels = {month.strftime('%B %Y'): month for month in months}
        selected = getattr(self, '_resource_month', today.replace(day=1))
        if selected not in months:
            selected = months[0]
        selector = Spinner(text=selected.strftime('%B %Y'), values=list(labels), size_hint_y=None, height=dp(44))
        def select(_widget, label):
            self._resource_month = labels[label]
            self._show('resources')
        selector.bind(text=select)
        box.add_widget(selector)
        first, end = report.month_bounds(selected.year, selected.month)
        end = min(end, today)
        box.add_widget(wrap_label('Daily gas and water readings, with estimated costs.', color=MUTED, font=12))
        self._warning(box, first, end)
        prices = [name.title()+' price: '+elnet.rate_line(self.data['rates'], (name,)) for name in ('gas', 'water')]
        box.add_widget(wrap_label('\n'.join(prices), color=MUTED, font=12))
        box.add_widget(wrap_label('Counts are not litres. Estimated costs use the current prices; they are not confirmed deductions.', color=MUTED, font=12))
        table = Table(['Date', 'Gas', 'Water'], weights=[0.18, 0.41, 0.41])
        for day, gas, water, gap, last in report.gas_water_history(self.data, first, end):
            table.add_row([day.strftime('%d %b'), gas, water], bg=HILITE if gap else GOOD if last else None)
        box.add_widget(table)
        box.add_widget(wrap_label('Estimates assume one meter count per price-list pulse; ask the manager to confirm this. Charged means the separate daily amount shared by the server. Yellow marks a possible water reporting gap; green marks the last nonzero water reading before it.', color=MUTED, font=12))
        box.add_widget(wrap_label(report.GAS_WATER_NOTE, color=MUTED, font=12))

    def _rates(self, box):
        box.add_widget(wrap_label('Prices listed by your community', font=18, bold=True))
        if self.data.get('details_loading'):
            box.add_widget(wrap_label('Loading your community prices...', color=MUTED))
        for label, keys in [('Regular electricity (Grid)', ('grid', 'eb', 'mains')),
                            ('Backup electricity (Generator)', ('dg', 'generator', 'diesel')),
                            ('Gas', ('gas',)), ('Water', ('water',))]:
            self._card(box, label, [('Listed price', elnet.rate_line(self.data['rates'], keys))])
        box.add_widget(wrap_label('One electricity unit means 1 kWh. A gas/water pulse is one meter count; it does not by itself tell us litres or cubic metres. Ask the facilities team for the conversion, approved rate card, taxes and fixed charges.', color=MUTED, font=12))
        self._card(box, 'About this app', [('Author', DEVELOPER_NAME),
                   ('Publisher', DEVELOPER_NAME), ('Developer', DEVELOPER_NAME)])

    def _bills(self, box):
        rows = self.data['rows']
        box.add_widget(wrap_label('Your past monthly bills', font=18, bold=True))
        if not rows:
            message = 'Loading older bills. You can use the other report tabs while they load.' if self.data.get('history_loading') else 'No monthly bills could be loaded. Tap Refresh to try again.'
            box.add_widget(wrap_label(message))
            return
        selector = Spinner(text=rows[-1]['month'], values=[r['month'] for r in reversed(rows)], size_hint_y=None, height=dp(46))
        detail = self._col()
        def fill(_widget, month):
            detail.clear_widgets()
            bill = next(r for r in rows if r['month'] == month)
            detail.add_widget(wrap_label(f"Bill total: {report.money(bill['total'])}", bold=True))
            billing_data = {**self.data, 'today': bill.get('end', self.data['today']),
                'usage': {f'month_{code}{suffix}': bill.get(code if suffix else code+'_units')
                          for code in ('eb', 'dg') for suffix in ('', '_charge')},
                'resource_points': bill.get('resource_points', {}), 'resource_cost_points': {},
                'water_gaps': bill.get('water_gaps', [])}
            self._breakdown(detail, billing_data, 'month')
            if bill.get('start') and bill.get('end'):
                self._card(detail, 'Gas & Water (estimated)', report.others_rows(
                    bill.get('resource_points', {}), self.data['rates'], bill['start'], bill['end'],
                    bill.get('water_gaps', []), bill['others']), warning=bool(bill['others']))
            else:
                self._card(detail, 'Gas & Water (estimated)', [('Combined amount on bill', report.money(bill['others'])),
                    ('Gas and water estimate', 'Monthly readings could not be loaded')])
            detail.add_widget(wrap_label('A close match between the combined bill amount and our estimate may help explain the charge. It does not confirm the gas and water split. Estimates assume one reported count per price-list pulse; ask the manager to confirm this.', color=MUTED, font=12))
            detail.add_widget(wrap_label('The expected amounts use the current listed prices. Confirm the prices for that bill month before deciding there is an extra charge. Other charges and calculated differences are separate; do not add them together.', color=MUTED, font=12))
        selector.bind(text=fill)
        box.add_widget(selector);box.add_widget(detail);fill(selector, selector.text)
        box.add_widget(wrap_label('Bill history — amounts in rupees', bold=True))
        table = Table(['Month', 'Power', 'Gas & Water / other charges', 'Total'])
        for bill in rows:
            power = bill['eb']+bill['dg'] if bill['eb'] is not None and bill['dg'] is not None else None
            fmt = lambda n: 'Not shared' if n is None else f'{n:,.2f}'
            table.add_row([bill['month'], fmt(power), fmt(bill['others']), fmt(bill['total'])])
        box.add_widget(table)
        box.add_widget(wrap_label('Gas & Water / other charges shows the combined amount from the bill. The gas and water estimates above are separate calculations; do not add them to the bill total.', color=MUTED, font=12))
        box.add_widget(wrap_label(report.GAS_WATER_NOTE, color=MUTED, font=12))


if __name__ == '__main__':
    Nyla().run()
