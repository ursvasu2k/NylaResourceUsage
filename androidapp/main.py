"""Nyla — one-screen Android app: log in, see your bills, 'Others' highlighted.

Read-only. Your password goes only to your community's ELNet server to log in.
Built with Kivy; no native dependencies (pure-Python AES).
"""
import threading
from datetime import date

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button

import elnet

DEFAULT_SERVER = "http://43.225.25.220:8091"
MONTHS = 12

# Light theme (Kivy's default window is black, which made dark text invisible).
BG_PAGE = (0.96, 0.97, 0.98, 1)
INK = (0.10, 0.15, 0.20, 1)
MUTED = (0.33, 0.40, 0.47, 1)
BROWN = (0.47, 0.25, 0.0, 1)
HEAD_BG = (0.85, 0.89, 0.93, 1)
HILITE = (1.0, 0.93, 0.70, 1)
ACCENT = (0.11, 0.42, 0.60, 1)


class Cell(Label):
    """A table cell: fixed height, readable, optional background colour."""
    def __init__(self, text, bg=None, bold=False, align="right", **kw):
        super().__init__(text=str(text), size_hint_y=None, height=dp(40),
                         color=INK, bold=bold, font_size=dp(13), **kw)
        self.halign, self.valign = align, "middle"
        self._bg = bg
        if bg:
            with self.canvas.before:
                self._color = Color(*bg)
                self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        self.text_size = (self.width - dp(8), self.height)
        if self._bg:
            self._rect.pos, self._rect.size = self.pos, self.size


def wrap_label(text, color=INK, font=14, bold=False):
    lbl = Label(text=text, color=color, markup=True, bold=bold, font_size=dp(font),
                size_hint_y=None, halign="left", valign="middle")
    lbl.bind(width=lambda w, *_: setattr(w, "text_size", (w.width, None)),
             texture_size=lambda w, s: setattr(w, "height", s[1] + dp(8)))
    return lbl


def fetch(server, username, password, months=MONTHS):
    c = elnet.Client(server, username, password)
    c.login()
    balance = mode = None
    try:
        home = elnet._get(c.home(), "Data") or {}
        balance = elnet._num(elnet._get(home, "MeterBal", "Balance"))
        status = elnet._get(home, "EBDGStatus")
        mode = {0: "Grid (AC/EB)", 1: "Generator (DG)"}.get(status if status is None else int(status), "-")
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


class Nyla(App):
    def build(self):
        self.title = "Nyla - my meter charges"
        Window.clearcolor = BG_PAGE
        self.root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        self._login_screen()
        return self.root

    def _login_screen(self):
        self.root.clear_widgets()
        self.root.add_widget(Label(text="[b]Check my ELNet charges[/b]", markup=True,
                                   font_size=dp(22), size_hint_y=None, height=dp(48), color=INK))
        self.server = TextInput(text=DEFAULT_SERVER, multiline=False, size_hint_y=None, height=dp(46))
        self.user = TextInput(hint_text="Flat / User ID (e.g. C2801)", multiline=False,
                              size_hint_y=None, height=dp(46))
        self.pw = TextInput(hint_text="Password", password=True, multiline=False,
                            size_hint_y=None, height=dp(46))
        for w in (Label(text="Server", size_hint_y=None, height=dp(20), color=MUTED, halign="left"),
                  self.server, self.user, self.pw):
            self.root.add_widget(w)
        self.btn = Button(text="Show my charges", size_hint_y=None, height=dp(52),
                          background_normal="", background_color=ACCENT, color=(1, 1, 1, 1))
        self.btn.bind(on_release=self._go)
        self.root.add_widget(self.btn)
        self.status = Label(text="", color=(0.7, 0, 0, 1), size_hint_y=None, height=dp(28))
        self.root.add_widget(self.status)
        self.root.add_widget(wrap_label(
            "Read-only. Your password is sent only to your server to log in. "
            "Everyone uses their own login.", color=MUTED, font=12))
        self.root.add_widget(Label())  # spacer pushes content up

    def _go(self, *_):
        s, u, p = self.server.text.strip(), self.user.text.strip(), self.pw.text
        if not u or not p:
            self.status.text = "Enter your flat id and password."
            return
        self.btn.disabled = True
        self.status.text = "Connecting..."
        threading.Thread(target=self._work, args=(s, u, p), daemon=True).start()

    def _work(self, s, u, p):
        try:
            result = fetch(s, u, p)
        except elnet.ELNetError as err:
            Clock.schedule_once(lambda *_: self._fail(str(err)))
        except Exception as err:  # noqa: BLE001
            Clock.schedule_once(lambda *_: self._fail(f"Error: {err}"))
        else:
            Clock.schedule_once(lambda *_: self._results(*result))

    def _fail(self, msg):
        self.btn.disabled = False
        self.status.text = f"Failed: {msg}"

    def _results(self, balance, mode, rows):
        self.root.clear_widgets()
        bal = "-" if balance is None else f"Rs {balance:,.2f}"
        total_others = sum(r["others"] for r in rows)
        total_eb = sum(r["eb"] for r in rows)
        pct = (100 * total_others / total_eb) if total_eb else 0

        self.root.add_widget(wrap_label(
            f"[b]Balance:[/b] {bal}    [b]Mode:[/b] {mode}", color=INK, font=15))
        self.root.add_widget(wrap_label(
            f"[b]Others[/b] over {len(rows)} months: [b]Rs {total_others:,.0f}[/b] "
            f"({pct:.0f}% of electricity). Ask the committee to itemise it.",
            color=BROWN, font=13))

        grid = GridLayout(cols=6, size_hint_y=None, spacing=dp(1))
        grid.bind(minimum_height=grid.setter("height"))
        for h in ("Month", "EB Rs", "DG Rs", "OTHERS", "Total", "Oth%"):
            grid.add_widget(Cell(h, bg=HEAD_BG, bold=True, align="center"))
        for r in rows:
            opct = (100 * r["others"] / r["total"]) if r["total"] else 0
            bg = HILITE if r["total"] and r["others"] > 0.25 * r["total"] else None
            grid.add_widget(Cell(r["month"] or "-", bg=bg, align="left"))
            grid.add_widget(Cell(f"{r['eb']:.0f}", bg=bg))
            grid.add_widget(Cell(f"{r['dg']:.0f}", bg=bg))
            grid.add_widget(Cell(f"{r['others']:.0f}", bold=True, bg=bg))
            grid.add_widget(Cell(f"{r['total']:.0f}", bg=bg))
            grid.add_widget(Cell(f"{opct:.0f}%", bg=bg))
        scroll = ScrollView()
        scroll.add_widget(grid)
        self.root.add_widget(scroll)

        self.root.add_widget(wrap_label(
            "'Others' has no server breakdown - that is the figure to question.",
            color=MUTED, font=12))
        back = Button(text="Back", size_hint_y=None, height=dp(48),
                      background_normal="", background_color=(0.80, 0.84, 0.88, 1), color=INK)
        back.bind(on_release=lambda *_: self._login_screen())
        self.root.add_widget(back)


if __name__ == "__main__":
    Nyla().run()
