# NylaResourceUsage
This repo was created to track gas, water, and electricity usage for internal and personal use.

The Android **Usage & costs** screen shows Grid power, DG power, Gas and Water
in a table. Each utility has usage, unit price, actual charged amount, estimated
cost and a reading status. Unavailable actual charges stay unknown; an estimate
is never presented as a deduction. Gas/water counts are not labelled as litres
or gas volume without a verified conversion. Suspected water reporting gaps
suppress the estimate instead of displaying a misleading zero cost.

**Gas & Water by day** includes a month selector, unit prices and the last
positive water reading before a detected gap. The app also requests the previous
month's readings independently of bill availability, so a fresh installation
can detect a gap continuing into a new month. Past bill breakdowns use current
listed prices for estimates and explicitly qualify the historical-rate assumption.

- `reports/` – research report on transparent prepaid utility metering (ELNet PPS / Elmeasure, alternatives, Indian regulation, build vs buy).
- `research_notes/` – the source notes behind the report.
- `nyla_audit/` – a read-only tool that audits your own flat's prepaid meter deductions.

## nyla-audit

It checks whether the money taken from your prepaid balance matches the units your meter recorded and the published tariff:

```
actual deduction   = balance yesterday + recharges − balance today
tariff explains    = ΔEB kWh × EB rate + ΔDG kWh × DG rate + fixed charges per day
unexplained        = actual − tariff explains
```

It also runs the reverse check (`infer-rates`). It fits your actual deductions to your units, which estimates the EB rate, DG rate and daily fixed charge the server really applies. You don't have to trust any published tariff for this part.

**What it does not do.** It does not change meter settings, relays, payments or passwords. It uses your own login to read your flat's dashboard data. `poll` reads live readings; the reporting commands also read usage, tariffs and bills.

### Setup

```bash
pip install -e '.[test]'
cp config.example.toml config.toml        # then edit: server, login ID, tariff
export NYLA_PASSWORD='...'                # your app password (the only real secret)
export NYLA_AES_KEY='A29C4A3EA99E7DE9F2AE3C7D21050D26'
export NYLA_AES_IV='D9A3DEFBD3B38144'
```

The key and IV are a fixed constant compiled into the ELNet PPS app (`CryptoHandler`), identical for every user and verified by decompiling the APK (AES-256-CBC/PKCS7, key as 32 raw ASCII bytes, IV as the first 16). They are not a secret and protect nothing, since the key is public and the server speaks plain `http`.

### Collect readings

You can collect readings in two ways:

- **Automatic.** This uses the unofficial API, as documented by the [dreadedlama/elmeasure](https://github.com/dreadedlama/elmeasure) Home Assistant integration. Poll hourly from cron. Don't go faster: the server is your community's.
  ```cron
  5 * * * *  cd /path/to/NylaResourceUsage && nyla-audit poll >> poll.log 2>&1
  55 23 * * * cd /path/to/NylaResourceUsage && nyla-audit poll >> poll.log 2>&1
  ```
  The 23:55 run matters. Each day is closed by its last reading, so a reading close to midnight keeps days aligned with the server's daily fixed-charge deduction.
- **Manual.** No API is needed. Copy the numbers from the app once a day:
  ```bash
  nyla-audit add-snapshot --eb 130.75 --dg 3.09 --balance 994.11 --at 2026-11-29T23:50
  ```

Record every recharge. Otherwise it shows up as an unexplained balance rise:

```bash
nyla-audit add-recharge --amount 1000 --at 2026-11-29T10:15 --note "UPI ref ..."
```

### Audit

```bash
nyla-audit audit --html audit.html --csv audit.csv
nyla-audit infer-rates          # needs ~a week of daily readings with varying usage
```

| Flag | Meaning |
|---|---|
| `OVER_CHARGED` / `UNDER_CHARGED` | Deduction differs from the tariff by more than the tolerance |
| `CHARGED_WITHOUT_USAGE` | No units were used, but more than the fixed charges was deducted |
| `BALANCE_ROSE` | Balance went up with no recorded recharge (a missed recharge entry, or a refund) |
| `REGISTER_BACKWARDS` | A kWh register decreased, which points to a meter reset or replacement, or a bad reading |
| `TARIFF_CHANGED` | The tariff changed inside the interval |
| `DG_UNOBSERVED` | DG units were recorded but no poll saw DG supply (informational) |
| `GAP` | Readings are more than a day apart |

### Caveats

- **The API is unofficial.** It can break whenever Elmeasure changes its backend, and using it may be outside the app's terms. Manual entry always works.
- **Plain `http://` servers send your password unencrypted.** The tool warns you if the server URL starts with `http://`. Raise this with your facility manager.
- **A flag is evidence to ask about, not proof of overcharging.** The meter, the server and the app can each lag. Take a run of consistent gaps to the facility manager or the RWA, along with the CSV.

## Consolidated gas / water / power report

The ELNet server exposes far more than the app shows. Decompiling the app
revealed read-only endpoints for per-utility consumption and charges:

- `HomeData` – today's and this month's EB/DG units, fixed charges, balance, current mode.
- `BillingDetails` – monthly `Consumption{EB,DG,Solar}`, `Cost{EB,DG,Solar,Others}`, meter readings, total, PDF URL.
- `TariffMaster` / `SlabDetails` – the rate card, so every charge can be recomputed.
- `GetEnergyDashboard(InCost)` – EB/DG time series in units and rupees.
- `GetResourcesDetails(InCost)` – water and gas (carried as "digital inputs"), units and rupees.
- `DeductionOption` – the per-deduction ledger.

### First run: discover the real responses

The request fields were checked against the supplied ELNetPPS v3.0 APK and a
community server. Other backend versions may differ. Capture responses once:

```bash
nyla-audit probe --out probe/      # read-only; writes raw JSON per endpoint
```

`probe` only calls read endpoints. State-changing ones (relays, power on/off,
orders, password) are refused by the tool. Review the files under `probe/`
before sharing them (they contain your flat's data).

### Build the report

```bash
nyla-audit report --probe-dir probe/ --html usage.html   # from saved JSON
nyla-audit report --html usage.html                      # or fetch live
nyla-audit-gui                                          # desktop report
```

The desktop app and HTML report separate **Gas, Water, Grid power (AC/EB),
Generator power (DG), and Others**. Fixed charges are shown separately when
reported. The views are **Current bill so far, Day, Week, Month**, plus available
completed monthly bills. Current means calendar month to the selected date;
confirm your community's actual billing-cycle start date. A week starts Monday.
The desktop window needs a working Python Tcl/Tk installation; if it cannot
start, the HTML report works independently in your browser.

Each utility shows usage, the server rate, **Actual charged**, **Estimated cost**,
and a plain-language explanation. Estimates are not actual deductions. Missing
information says **Not available**, rather than zero. Other charges are not
automatically assigned to gas or water, and are not added to those charges.

Choose a different date in the desktop app, or use:

```powershell
nyla-audit report --date 2026-11-29 --period week --html my-week.html
# Saved data: only supply --as-of if you know when the home reading was captured.
nyla-audit report --probe-dir probe --as-of 2026-11-29 --date 2026-11-29 --bill-file bill-last-month.json --html my-statement.html
```

The supplied ELNetPPS v3.0 APK was inspected to verify the trending protocol:
`UserId` comes from the login response's `UserID`; `Type=2` selects gas/water and
`Type=1` selects power. Both use `GetResourcesDetails` and
`GetResourcesDetailsInCost`. `Input=1` plus `StartDate`/`EndDate` requests custom
dates; 24, 7 and 30 select the app's preset ranges. Resource values are named
`DIValue`, not `DI`. Reporting now requests the dates covering the selected
month and week and aggregates explicit daily readings. APK inspection confirms
the client protocol; endpoint availability depends on the community server.

Live verification on 2026-11-29 confirmed custom-date resource readings in
`DIValue`, with `Axis` containing day-of-month labels. These labels are resolved
only within the recorded request range, and ambiguous labels are rejected.
`DIName` values such as DI1/DI2 are displayed as meter counts. When a tariff is
per pulse, the estimate explicitly assumes one count per pulse; the conversion
to physical gas/water volume is not yet verified. The cost-history POST endpoint
returned HTTP 405 on this server; a GET returned a non-billing response and is
not used. Gas/water actual charges therefore remain unavailable. Water's zero
reported daily/weekly counts should be checked for missing meter feeds.

The APK also confirms that HomeData `kWhRecToday/Month` and `kWhDelToday/Month`
are power consumption, whereas `CurrentDay_EB/DG` and `CurrentMonth_EB/DG` are
currency amounts. The report uses these separate fields for daily/monthly
power consumption and actual server-reported charges.

Your local `config.toml` can record investigated reporting gaps with
`[[reporting_issue]]`, `utility = "Water"`, and `since = 2026-11-08` (TOML date).
The desktop app applies these annotations only to the matching configured
server/login; CLI reports use the selected config. Affected periods show an
amber warning, label zero readings as unreliable and positive partial totals as
incomplete, and withhold cost estimates. Original readings and actual charges
remain intact. Periods before the gap are unaffected. Positive dated readings
end the suspected gap for later periods; periods overlapping earlier missing
reporting remain incomplete. An optional `through` date can record a confirmed
last affected date.

The **Water history (daily)** tab lists every date in the selected month through
the selected date, preserving raw server readings. The last nonzero date before
an investigated gap is highlighted, while suspected gap dates are amber. Missing
readings stay missing; they are never filled with zero. HTML and text exports
include the same history.

Unit rates for grid power, DG, gas and water are displayed above the report.
Each utility has columns for expected cost (estimate), actual charged, and
**Extra / Others to explain**. Positive and negative differences use the amounts
rounded to paise as displayed; small differences are marked within the Rs 1
tolerance. Historical-rate or pulse-conversion assumptions remain qualified.
The bill's `Others` amount remains an unitemised charge, separate from arithmetic
differences; do not add the two together. When a complete bill split is present,
any residual between the bill total and its itemised costs is shown separately.

Daily and weekly history requires explicit dates. Labels such as Mon/Tue do not
establish which week the values belong to, so they are not guessed. Incomplete
daily series do not become full-period totals. The server currently may return
no gas/water readings or reject cost endpoints; those fields remain unavailable.
The interface cannot recover data the backend has not supplied. Collecting
dated history and checking the vendor's response format may still be required
for complete historical reports on other servers. In the desktop app, **Save
diagnostic data** exports dashboard responses and request outcomes for this
investigation, excluding password/token fields. The file still contains private
usage data. Successful refreshes collapse the login form to give the report
more space; **Show login settings** restores the form and date selector.

Gas/water estimates require matching meter and tariff units. A rate per pulse
cannot be applied to litres or cubic metres without a verified conversion.
Power estimates are withheld if slab pricing is enabled or its status is
unknown. Historical bill estimates use the current server tariff only as a
reference; the report asks you to confirm the tariff for that billing period.
Differences above Rs 1 are shown for review; a difference alone does not establish
overcharging. Live endpoint failures are reported individually so other utility
data can still be displayed. Live requests record retrieval time, not a verified
meter update time. Exported reports contain private usage and balance data.

## Tests

```bash
python -m pytest -q
```
