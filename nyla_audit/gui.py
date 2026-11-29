"""One-window desktop app: log in, then see your bills with 'Others' highlighted.

Two screens in one window:
  1. Login  -> server + flat id + password (AES key/IV are prefilled constants).
  2. Result -> balance, current mode, and a month-by-month table with the
     undocumented 'Others' charge called out.

Pure-stdlib (Tkinter). Run with:  nyla-audit-gui   (or: python -m nyla_audit.gui)
Read-only; it only logs in and reads. Your password stays on this machine.
"""
from __future__ import annotations

import threading
from datetime import date

from .client import ELNetError
from .elnet_api import ReadOnlyELNet, prev_month
from . import multi

DEFAULT_SERVER = "http://43.225.25.220:8091"
AES_KEY = b"A29C4A3EA99E7DE9F2AE3C7D21050D26"   # app constant, same for all users
AES_IV = b"D9A3DEFBD3B38144"
MONTHS = 12


def fetch(server: str, username: str, password: str, months: int = MONTHS):
    """Log in and return (balance, mode, rows). Raises ELNetError on failure."""
    client = ReadOnlyELNet(server, username, password, AES_KEY, AES_IV)
    client.login()
    # balance + mode from HomeData (best effort)
    balance, mode = None, "unknown"
    try:
        home = multi.parse_home(client.home())
        balance, mode = home.balance, home.mode
    except ELNetError:
        pass
    # last `months` bills
    bills = {}
    y, m = prev_month(date.today().year, date.today().month)
    for _ in range(months):
        try:
            bills[f"{y}-{m:02d}"] = client.bill(y, m)
        except ELNetError:
            pass
        y, m = prev_month(y, m)
    return balance, mode, multi.monthly_rows(bills)


def main() -> int:
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
    except Exception:  # pragma: no cover - headless
        print("Tkinter is not available. Use the command line: nyla-audit bill --months 12")
        return 1

    root = tk.Tk()
    root.title("Nyla — my meter charges")
    root.geometry("760x520")
    container = ttk.Frame(root, padding=16)
    container.pack(fill="both", expand=True)

    # --- login screen ---
    login = ttk.Frame(container)
    result = ttk.Frame(container)

    ttk.Label(login, text="Check my ELNet charges", font=("Segoe UI", 15, "bold")).grid(
        column=0, row=0, columnspan=2, pady=(0, 12), sticky="w")
    ttk.Label(login, text="Server").grid(column=0, row=1, sticky="w")
    server_var = tk.StringVar(value=DEFAULT_SERVER)
    ttk.Entry(login, textvariable=server_var, width=40).grid(column=1, row=1, pady=4)
    ttk.Label(login, text="Flat / User ID").grid(column=0, row=2, sticky="w")
    user_var = tk.StringVar()
    user_entry = ttk.Entry(login, textvariable=user_var, width=40)
    user_entry.grid(column=1, row=2, pady=4)
    ttk.Label(login, text="Password").grid(column=0, row=3, sticky="w")
    pass_var = tk.StringVar()
    ttk.Entry(login, textvariable=pass_var, width=40, show="*").grid(column=1, row=3, pady=4)
    status = ttk.Label(login, text="", foreground="#b00")
    status.grid(column=0, row=5, columnspan=2, sticky="w", pady=(8, 0))
    login.pack(fill="both", expand=True)

    # --- result screen ---
    summary = ttk.Label(result, text="", font=("Segoe UI", 11), justify="left")
    summary.pack(anchor="w", pady=(0, 8))
    cols = ("month", "eb", "dg", "others", "total", "pct")
    tree = ttk.Treeview(result, columns=cols, show="headings", height=13)
    for c, t, w in [("month", "Month", 90), ("eb", "EB Rs", 100), ("dg", "DG Rs", 90),
                    ("others", "OTHERS Rs", 110), ("total", "Total Rs", 100), ("pct", "Others %", 80)]:
        tree.heading(c, text=t)
        tree.column(c, width=w, anchor="e" if c != "month" else "w")
    tree.tag_configure("hi", background="#fff3cd")
    tree.pack(fill="both", expand=True)
    note = ttk.Label(result, wraplength=720, foreground="#444", justify="left",
                     text="'Others' is a single lumped charge; the server gives no break-up. "
                          "That is the figure to ask the committee to itemise.")
    note.pack(anchor="w", pady=(8, 0))

    def show_results(balance, mode, rows):
        login.pack_forget()
        bal = f"Balance: Rs {balance:.2f}    " if balance is not None else ""
        tot_others = sum(r["others"] for r in rows)
        tot_eb = sum(r["eb"] for r in rows)
        pct = (100 * tot_others / tot_eb) if tot_eb else 0
        summary.config(text=f"{bal}Current mode: {mode}\n"
                            f"Last {len(rows)} months: 'Others' = Rs {tot_others:.0f} "
                            f"({pct:.0f}% of your electricity cost of Rs {tot_eb:.0f})")
        for r in rows:
            hi = ("hi",) if r["total"] and r["others"] > 0.25 * r["total"] else ()
            tree.insert("", "end", values=(
                r["month"], f"{r['eb']:.2f}", f"{r['dg']:.2f}", f"{r['others']:.2f}",
                f"{r['total']:.2f}", f"{r['others_pct']:.0f}%"), tags=hi)
        result.pack(fill="both", expand=True)

    def do_login():
        server, user, pw = server_var.get().strip(), user_var.get().strip(), pass_var.get()
        if not user or not pw:
            status.config(text="Enter your flat id and password.")
            return
        status.config(text="Connecting...")
        btn.config(state="disabled")

        def work():
            try:
                res = fetch(server, user, pw)
            except ELNetError as err:
                root.after(0, lambda: (status.config(text=f"Failed: {err}"), btn.config(state="normal")))
                return
            except Exception as err:  # noqa: BLE001
                root.after(0, lambda: (status.config(text=f"Error: {err}"), btn.config(state="normal")))
                return
            root.after(0, lambda: show_results(*res))

        threading.Thread(target=work, daemon=True).start()

    btn = ttk.Button(login, text="Show my charges", command=do_login)
    btn.grid(column=1, row=4, sticky="e", pady=8)
    root.bind("<Return>", lambda _e: do_login())
    user_entry.focus()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
