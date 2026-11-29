# nyla-audit — quick command sheet

A read-only tool to check your own ELNet PPS prepaid-meter charges.
Runs on a **PC (Windows/Mac/Linux)** with Python 3.11+. Not an app; no APK.

## Simplest: the one-window app

After setup, just run:

```powershell
nyla-audit-gui
```

A window opens: enter your **Flat/User ID** and **password** (server is prefilled),
click **Show my charges**, and you get one screen with your balance, current
mode, and a 12-month table with the **OTHERS** charge highlighted. Nothing else
to learn. (Needs Python with Tkinter, which the standard Windows/macOS installer
includes.)

## One-time setup

```powershell
git clone -b claude/elnetpps-metering-billing-hmvviq https://github.com/ursvasu2k/NylaResourceUsage.git
cd NylaResourceUsage
pip install -e .
Copy-Item config.example.toml config.toml
notepad config.toml          # set base_url and username (your flat id)
```

In `config.toml`:
```
base_url = "http://43.225.25.220:8091"   # your community's ELNet server
username = "C2801"                        # YOUR flat / login id
```

## Set your secrets each session (PowerShell)

```powershell
$env:NYLA_AES_KEY='A29C4A3EA99E7DE9F2AE3C7D21050D26'   # app constant, same for everyone
$env:NYLA_AES_IV='D9A3DEFBD3B38144'                     # app constant
$env:NYLA_PASSWORD='your-password'                      # YOUR password (change the default!)
```
(macOS/Linux: use `export NAME='value'` instead of `$env:NAME='value'`.)

## Commands

| Goal | Command |
|------|---------|
| One-off: pull every endpoint's raw data | `nyla-audit probe --out probe\` |
| Last month's bill, itemised | `nyla-audit bill` |
| A specific month | `nyla-audit bill --year 2026 --month 9` |
| **12-month trend (EB / DG / Others)** | `nyla-audit bill --months 12` |
| Consolidated gas/water/power view | `nyla-audit report --probe-dir probe\ --html usage.html` |
| Record a live balance+reading (for the audit) | `nyla-audit poll` |
| Reconcile deductions vs tariff | `nyla-audit audit --html audit.html` |
| Infer the rates actually applied | `nyla-audit infer-rates` |

`poll` is worth running once or twice a day (one reading near midnight) for a
week; then `audit` and `infer-rates` tell you the real EB/DG/fixed rates the
server applies, independent of any published tariff.

## What to look at

- **EB / DG implied rate** (charge ÷ units) should equal your TariffMaster rate.
- **"Others"** — any large or growing amount here is the thing to question; it
  has no breakdown. See `reports/committee-letter-others-charge.md`.

## For neighbours

Send them this repo link. Each person runs it on their **own** PC with their
**own** `username` and `NYLA_PASSWORD`. Never collect other residents'
passwords or run it for them — their login and data stay on their machine.
The AES key/IV above are a public app constant, not a secret; the only secret
is each person's own password.

## Safety

- Read-only: it never changes anything, never touches relays or payments.
- The server uses plain `http://`, so your password is not encrypted in transit
  — a reason to ask the committee for HTTPS. Change the shared default password.
