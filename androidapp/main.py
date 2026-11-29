"""Nyla — one-screen Android app: log in, see your bills, 'Others' highlighted.

Read-only. Your password goes only to your community's ELNet server to log in.
Built with Kivy; no native dependencies (pure-Python AES).
"""
import threading
from datetime import date

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button

import elnet

DEFAULT_SERVER = "http://43.225.25.220:8091"
MONTHS = 12
BG = (0.96, 0.97, 0.98, 1)
HI = (1, 0.95, 0.80, 1)      # highlight for heavy "Others"
HEAD = (0.86, 0.90, 0.94, 1)


def fetch(server, username, password, months=MONTHS):
    c = elnet.Client(server, username, password)
    c.login()
    balance = mode = None
    try:
        home = elnet._get(c.home(), "Data") or {}
        balance = elnet._num(elnet._get(home, "MeterBal", "Balance"))
        status = elnet._get(home, "EBDGStatus")
        mode = {0: "Grid (AC/EB)", 1: "Generator (DG)"}.get(status if status is None else int(status), "—")
    except elnet.ELNetError:
        pass
    rows, y, m = [], *elnet.prev_month(date.today().year, date.today().month)
    for _ in range(months):
        try:
            b = elnet.parse_bill(c.bill(y, m))
            if b:
                rows.append(b)
        except elnet.ELNetError:
            pass
        y, m = elnet.prev_month(y, m)
    rows.reverse()
    return balance, mode, rows


def cell(text, bold=False, bg=None, color=(0.1, 0.15, 0.2, 1)):
    lbl = Label(text=str(text), color=color, bold=bold, font_size=dp(13),
                halign="right", valign="middle", padding=(dp(6), dp(6)))
    lbl.bind(size=lambda w, *_: setattr(w, "text_size", w.size))
    if bg:
        from kivy.graphics import Color, Rectangle
        with lbl.canvas.before:
            Color(*bg)
            rect = Rectangle(pos=lbl.pos, size=lbl.size)
        lbl.bind(pos=lambda w, *_: setattr(rect, "pos", w.pos),
                 size=lambda w, *_: setattr(rect, "size", w.size))
    return lbl


class Nyla(App):
    def build(self):
        self.title = "Nyla — my meter charges"
        self.root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        self._login_screen()
        return self.root

    def _login_screen(self):
        self.root.clear_widgets()
        self.root.add_widget(Label(text="[b]Check my ELNet charges[/b]", markup=True,
                                   font_size=dp(22), size_hint_y=None, height=dp(44),
                                   color=(0.1, 0.15, 0.2, 1)))
        self.server = TextInput(text=DEFAULT_SERVER, multiline=False, size_hint_y=None,
                                height=dp(44), hint_text="Server")
        self.user = TextInput(hint_text="Flat / User ID (e.g. C2801)", multiline=False,
                              size_hint_y=None, height=dp(44))
        self.pw = TextInput(hint_text="Password", password=True, multiline=False,
                            size_hint_y=None, height=dp(44))
        for w in (self.server, self.user, self.pw):
            self.root.add_widget(w)
        self.btn = Button(text="Show my charges", size_hint_y=None, height=dp(52),
                          background_color=(0.11, 0.42, 0.60, 1))
        self.btn.bind(on_release=self._go)
        self.root.add_widget(self.btn)
        self.status = Label(text="", color=(0.7, 0, 0, 1), size_hint_y=None, height=dp(30))
        self.root.add_widget(self.status)
        self.root.add_widget(Label(
            text="Read-only. Your password is sent only to your server to log in.\n"
                 "Everyone uses their own login.", font_size=dp(12),
            color=(0.4, 0.45, 0.5, 1)))

    def _go(self, *_):
        s, u, p = self.server.text.strip(), self.user.text.strip(), self.pw.text
        if not u or not p:
            self.status.text = "Enter your flat id and password."
            return
        self.btn.disabled = True
        self.status.text = "Connecting…"
        threading.Thread(target=self._work, args=(s, u, p), daemon=True).start()

    def _work(self, s, u, p):
        try:
            result = fetch(s, u, p)
        except elnet.ELNetError as err:
            Clock.schedule_once(lambda *_: self._fail(str(err)))
            return
        except Exception as err:  # noqa: BLE001
            Clock.schedule_once(lambda *_: self._fail(f"Error: {err}"))
            return
        Clock.schedule_once(lambda *_: self._results(*result))

    def _fail(self, msg):
        self.btn.disabled = False
        self.status.text = f"Failed: {msg}"

    def _results(self, balance, mode, rows):
        self.root.clear_widgets()
        bal = "—" if balance is None else f"Rs {balance:,.2f}"
        total_others = sum(r["others"] for r in rows)
        total_eb = sum(r["eb"] for r in rows)
        pct = (100 * total_others / total_eb) if total_eb else 0
        head = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(96))
        head.add_widget(Label(text=f"[b]Balance:[/b] {bal}    [b]Mode:[/b] {mode}", markup=True,
                              color=(0.1, 0.15, 0.2, 1), font_size=dp(15)))
        head.add_widget(Label(
            text=f"[b]Others[/b] over {len(rows)} months: [b]Rs {total_others:,.0f}[/b] "
                 f"({pct:.0f}% of electricity). Ask the committee to itemise it.",
            markup=True, color=(0.47, 0.25, 0, 1), font_size=dp(13)))
        self.root.add_widget(head)

        grid = GridLayout(cols=6, size_hint_y=None, spacing=dp(1), padding=dp(1))
        grid.bind(minimum_height=grid.setter("height"))
        for h in ("Month", "EB Rs", "DG Rs", "OTHERS", "Total", "Oth%"):
            grid.add_widget(cell(h, bold=True, bg=HEAD))
        for r in rows:
            opct = (100 * r["others"] / r["total"]) if r["total"] else 0
            bg = HI if r["total"] and r["others"] > 0.25 * r["total"] else None
            grid.add_widget(cell(r["month"] or "—", bg=bg))
            grid.add_widget(cell(f"{r['eb']:.0f}", bg=bg))
            grid.add_widget(cell(f"{r['dg']:.0f}", bg=bg))
            grid.add_widget(cell(f"{r['others']:.0f}", bold=True, bg=bg))
            grid.add_widget(cell(f"{r['total']:.0f}", bg=bg))
            grid.add_widget(cell(f"{opct:.0f}%", bg=bg))
        scroll = ScrollView()
        scroll.add_widget(grid)
        self.root.add_widget(scroll)

        note = Label(text="'Others' has no server breakdown — that is the figure to question.",
                     size_hint_y=None, height=dp(30), font_size=dp(12), color=(0.4, 0.45, 0.5, 1))
        self.root.add_widget(note)
        back = Button(text="Back", size_hint_y=None, height=dp(46))
        back.bind(on_release=lambda *_: self._login_screen())
        self.root.add_widget(back)


if __name__ == "__main__":
    Nyla().run()
