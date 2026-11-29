# NylaResourceUsage
This repo was created to track gas, water, and electricity usage for internal and personal use.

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

**What it does not do.** It does not touch the meter, the relays or the vendor's server beyond what the app itself does with your own login. It only calls `login` and `GetLiveUpdates`. It cannot see other flats.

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

The exact JSON field spellings and period codes are reconstructed from the APK
but not yet confirmed against a live server. Capture them once:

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
```

The report shows, per utility (Power EB/AC, Power DG/DC, Water, Gas) and period
(today, month, bill), the **units**, the **charge**, and an independent
**units × tariff** recompute. Rows are flagged when the charge doesn't match the
tariff (`CHARGE_MISMATCH`) or when the bill carries an unexplained `Others`
amount (`UNEXPLAINED_OTHERS`) — the two places a markup would hide.

If a column is empty or a row looks wrong, the field name or period code differs
on your server; send the `probe/` JSON (password redacted) and the parsers in
`nyla_audit/multi.py` can be adjusted.

## Tests

```bash
python -m pytest -q
```
