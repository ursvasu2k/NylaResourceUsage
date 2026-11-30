"""Resident utility statements in Tkinter; no passwords are saved to disk.

Run with nyla-audit-gui or python -m nyla_audit.gui.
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


def fetch_report(server, username, password, selected):
    from datetime import datetime
    from . import transparency
    from .config import reporting_issues_for
    client = ReadOnlyELNet(server, username, password, AES_KEY, AES_IV)
    data, errors = transparency.collect(client, selected)
    return transparency.build(
        data, selected, date.today(),
        "Retrieved " + datetime.now().strftime("%d %b %Y %H:%M") + " (meter update time unverified)", errors,
        issues=reporting_issues_for(server, username),
    )


def show_period_grid(parent, period, notes):
    """A readable comparison table with wrapping, auto-height cells."""
    import tkinter as tk
    from tkinter import ttk
    from . import transparency

    parent.columnconfigure(0, weight=1)
    parent.rowconfigure(0, weight=1)
    canvas = tk.Canvas(parent, highlightthickness=0, background="#ffffff")
    vertical = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    horizontal = ttk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
    canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    canvas.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    body = ttk.Frame(canvas, padding=12)
    window = canvas.create_window((0, 0), window=body, anchor="nw")
    tk.Label(body, text=f"{period.start:%d %b %Y} — {period.end:%d %b %Y}",
             anchor="w", font=("Segoe UI", 12, "bold")).pack(fill="x", pady=(0, 10))
    warning_labels = []
    for item in period.items:
        if item.reporting_issue_since:
            warning = tk.Label(body, text=item.check + ". Zero reported does not mean no water was used.",
                               bg="#fff0c2", fg="#794000", font=("Segoe UI", 12, "bold"),
                               anchor="w", justify="left", padx=12, pady=10, wraplength=900)
            warning.pack(fill="x", pady=(0, 10))
            warning_labels.append(warning)
    grid = tk.Frame(body, background="#d8e2eb")
    grid.pack(fill="x")
    headings = ("Utility", "Consumption", "Rate per unit", "Expected cost (estimate)", "Amount charged", "Difference / breakdown", "Explanation")
    weights = (13, 15, 11, 12, 12, 17, 20)
    for col, weight in enumerate(weights):
        grid.columnconfigure(col, weight=weight, uniform="table")
    cells = []
    for col, heading in enumerate(headings):
        widget = tk.Label(grid, text=heading, bg="#173c50", fg="white", anchor="w", justify="left",
                          font=("Segoe UI", 11, "bold"), padx=10, pady=12, width=1, wraplength=120)
        widget.grid(row=0, column=col, sticky="nsew", padx=1, pady=1)
        cells.append(widget)
    for row, item in enumerate(period.items, start=1):
        explanation = item.check + "\n" + item.detail
        if item.difference is not None:
            explanation += "\nActual minus estimate: " + transparency.money(item.difference)
        values = (item.display_name, item.usage, item.rate_text, item.estimated_cost,
                  transparency.money(item.charged), item.extra_text, explanation)
        background = "#fff4d6" if item.reporting_issue_since else "#ffffff" if row % 2 else "#f0f5f8"
        for col, content in enumerate(values):
            widget = tk.Label(grid, text=content, bg=background, fg="#173c50" if col != 6 else "#475569",
                              anchor="nw", justify="left", width=1, wraplength=120, padx=10, pady=10,
                              font=("Segoe UI", 11, "bold" if col in (0, 4, 5) else "normal"))
            widget.grid(row=row, column=col, sticky="nsew", padx=1, pady=1)
            cells.append(widget)
    if period.bill_total is not None:
        ttk.Label(body, text="Server bill total: " + transparency.money(period.bill_total),
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=12)
    else:
        ttk.Label(body, text="A complete actual total cannot be calculated while charges are missing.").pack(anchor="w", pady=12)
    if period.bill_residual is not None and abs(period.bill_residual) > 1:
        warning = tk.Label(body, text="Unreconciled bill difference (total minus itemised charges): " + transparency.money(period.bill_residual) + ". Ask for an explanation.",
                           bg="#fff0c2", fg="#794000", anchor="w", justify="left", wraplength=900, padx=12, pady=10)
        warning.pack(fill="x", pady=8)
        warning_labels.append(warning)
    advice = ttk.Frame(body)
    advice.pack(fill="x")
    note_label = ttk.Label(advice, text="\n\n".join(notes), justify="left", wraplength=900)
    def toggle_notes():
        if note_label.winfo_manager():
            note_label.pack_forget()
            note_button.configure(text="Show report notes")
        else:
            note_label.pack(fill="x", pady=10)
            note_button.configure(text="Hide report notes")
    note_button = ttk.Button(advice, text="Show report notes", command=toggle_notes)
    note_button.pack(anchor="w")

    def resize(event):
        canvas.itemconfigure(window, width=max(1000, event.width))
    def wrap(event):
        for widget in cells:
            col = int(widget.grid_info()['column'])
            width = event.width * weights[col] / sum(weights)
            widget.configure(wraplength=max(60, int(width) - 24))
        note_label.configure(wraplength=max(400, event.width))
        for label in warning_labels:
            label.configure(wraplength=max(400, event.width - 24))
    grid.bind("<Configure>", wrap)
    canvas.bind("<Configure>", resize)
    body.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
    def wheel(event):
        if body.winfo_reqheight() > canvas.winfo_height() and event.delta:
            canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"
    def bind_wheel(widget):
        widget.bind("<MouseWheel>", wheel, add="+")
        for child in widget.winfo_children():
            bind_wheel(child)
    bind_wheel(canvas)


def show_water_history(parent, report):
    from tkinter import font
    from tkinter import ttk
    ttk.Label(parent, text="Day-wise water history — raw server readings", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=10)
    notice = ttk.Label(parent, text="A zero during the highlighted reporting gap does not mean no water was used. Physical volume and full-period cost remain unknown.",
                       wraplength=1000, justify="left")
    notice.pack(anchor="w", padx=12, pady=(0, 10))
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    columns = ("date", "reading", "meaning")
    style = ttk.Style(parent)
    style.configure('WaterHistory.Treeview', font=('Segoe UI', 11), rowheight=font.Font(family='Segoe UI', size=11).metrics('linespace') + 12)
    style.configure('WaterHistory.Treeview.Heading', font=('Segoe UI', 11, 'bold'))
    tree = ttk.Treeview(frame, columns=columns, show="headings", height=18, style='WaterHistory.Treeview')
    for col, label, width in zip(columns, ("Date", "Water reading reported by server", "What this means"), (150, 290, 600)):
        tree.heading(col, text=label)
        tree.column(col, width=width, minwidth=width, stretch=col == 'meaning')
    tree.tag_configure("gap", background="#fff0c2", foreground="#794000")
    tree.tag_configure("last", background="#e6f4ea")
    for day in report.water_history:
        tag = 'gap' if day.gap else 'last' if 'Last nonzero' in day.status else ''
        tree.insert('', 'end', values=(day.day.strftime('%d %b %Y'), day.reading, day.status), tags=(tag,) if tag else ())
    vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky='nsew')
    vertical.grid(row=0, column=1, sticky='ns')
    horizontal.grid(row=1, column=0, sticky='ew')
    parent.bind('<Configure>', lambda event: notice.configure(wraplength=max(400, event.width-30)))


def main() -> int:
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    except ImportError:
        print("Tkinter is not available. Use: nyla-audit report --html my-usage.html")
        return 1
    from queue import Queue, Empty
    from . import transparency

    try:
        root = tk.Tk()
    except tk.TclError:
        print("The desktop window could not start because Tcl/Tk is unavailable. "
              "Repair Python's Tcl/Tk installation, or use: nyla-audit report --html my-usage.html")
        return 1
    root.title("Nyla — my utility usage and charges")
    root.geometry("1220x850")
    root.minsize(720, 540)
    frame = ttk.Frame(root, padding=18)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Where is my money going?", font=("Segoe UI", 20, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Gas, water, grid power and generator power — usage and charges in one place.").pack(anchor="w", pady=(0, 12))
    form = ttk.Frame(frame)
    form.pack(fill="x")
    variables = [tk.StringVar(value=DEFAULT_SERVER), tk.StringVar(), tk.StringVar(), tk.StringVar(value=date.today().isoformat())]
    for i, (label, variable) in enumerate(zip(("Server", "Flat / User ID", "Password", "Date (YYYY-MM-DD)"), variables)):
        ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=3)
        ttk.Entry(form, textvariable=variable, width=44, show="*" if i == 2 else "").grid(row=i, column=1, sticky="ew", padx=10, pady=3)
    form.columnconfigure(1, weight=1)
    status = ttk.Label(frame, text="Choose a date and read your utility statement.", wraplength=960)
    status.pack(anchor="w", pady=10)
    ttk.Label(frame, text="Actual charged = server amount. Estimated cost = usage × current server rate. Missing data says Not available.", wraplength=960).pack(anchor="w")
    summary = ttk.Label(frame, font=("Segoe UI", 11, "bold"), wraplength=960)
    summary.pack(anchor="w", pady=10)
    rates = ttk.Label(frame, wraplength=1100, font=("Segoe UI", 10, "bold"))
    rates.pack(anchor="w", pady=(0, 10))
    tabs = ttk.Notebook(frame)
    tabs.pack(fill="both", expand=True)
    current = [None]
    queue = Queue()
    busy = [False]

    def show_report(report):
        current[0] = report
        summary.config(text=f"Power mode at latest reading: {report.mode}    |    Prepaid balance: {transparency.money(report.balance)}")
        rates.config(text="Listed prices: " + "   |   ".join(f"{name}: {rate}" for name, rate in report.rates))
        for tab_id in tabs.tabs():
            tabs.nametowidget(tab_id).destroy()
        for period in report.periods:
            panel = ttk.Frame(tabs)
            tabs.add(panel, text=period.title)
            show_period_grid(panel, period, report.notes)
        history = ttk.Frame(tabs)
        tabs.add(history, text="Water history (daily)")
        show_water_history(history, report)
        status.config(text=report.source + ". Select Day, Week or Month; change the date to view another period.")
        export.config(state="normal")
        diagnostic.config(state="normal")
        form.pack_forget()
        settings.config(text="Show login settings")

    def finish():
        try:
            ok, result = queue.get_nowait()
        except Empty:
            root.after(100, finish)
            return
        busy[0] = False
        button.config(state="normal")
        if ok:
            show_report(result)
        else:
            status.config(text="Could not read the report: " + result)

    def refresh():
        if busy[0]:
            return
        server, user, password = [v.get().strip() if i != 2 else v.get() for i, v in enumerate(variables[:3])]
        try:
            selected = date.fromisoformat(variables[3].get().strip())
            if selected > date.today():
                raise ValueError("Choose today or a past date.")
        except ValueError:
            status.config(text="Enter today's date or a past date as YYYY-MM-DD.")
            return
        if not server or not user or not password:
            status.config(text="Enter your server, flat ID and password.")
            return
        busy[0] = True
        button.config(state="disabled")
        status.config(text="Reading your utility data. Some server requests may take time...")

        def work():
            try:
                queue.put((True, fetch_report(server, user, password, selected)))
            except Exception as err:
                queue.put((False, str(err)))
        threading.Thread(target=work, daemon=True).start()
        root.after(100, finish)

    def save():
        if current[0] is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", initialfile="my-utility-statement.html", filetypes=[("HTML report", "*.html")])
        if path:
            try:
                from pathlib import Path
                Path(path).write_text(transparency.render_html(current[0]), encoding="utf-8")
            except OSError as err:
                messagebox.showerror("Could not save", str(err))
            else:
                status.config(text="Saved report: " + path)

    def save_diagnostics():
        if current[0] is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="nyla-diagnostics.json", filetypes=[("Diagnostic data", "*.json")])
        if path:
            try:
                transparency.save_diagnostics(current[0], path)
                status.config(text="Saved diagnostic readings (contains private usage data): " + path)
            except OSError as err:
                messagebox.showerror("Could not save", str(err))

    def toggle_settings():
        if form.winfo_manager():
            form.pack_forget()
            settings.config(text="Show login settings")
        else:
            form.pack(fill="x", before=controls)
            settings.config(text="Hide login settings")

    controls = ttk.Frame(frame)
    controls.pack(fill="x", before=status)
    actions = controls
    button = ttk.Button(actions, text="Show / refresh my report", command=refresh)
    button.pack(side="left")
    export = ttk.Button(actions, text="Save report", command=save, state="disabled")
    export.pack(side="left", padx=8)
    diagnostic = ttk.Button(actions, text="Save diagnostic data", command=save_diagnostics, state="disabled")
    diagnostic.pack(side="left", padx=8)
    settings = ttk.Button(actions, text="Hide login settings", command=toggle_settings)
    settings.pack(side="right")
    root.bind("<Return>", lambda _event: refresh())
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
