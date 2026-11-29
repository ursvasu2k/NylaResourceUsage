# Nyla Meter for Android

A read-only app for residents to understand their electricity, gas and water use.
Everyone signs in with their own flat ID and password. No password is saved.

## What residents see

- **Usage & costs:** choose Today, This week or This month. Each utility shows
  how much was used, the listed price, the expected cost, the amount charged,
  and any difference that needs explaining.
- **Water by day:** shows the server's daily counts. The last nonzero reading
  before a possible gap is green; suspected missing readings are yellow.
- **Past bills:** separates regular electricity, generator electricity and
  other charges. The figures keep their paise; missing amounts stay unknown.
- **Prices:** shows the community's listed prices in one place.

Regular electricity means grid power (EB). Backup electricity means generator
power (DG); this is not physically DC electricity. One electricity unit is
1 kWh. Gas/water readings are meter counts, not a confirmed number of litres
or cubic metres. Estimates based on a price per pulse assume one count per
pulse; facilities must confirm that conversion.

**Expected cost** is usage multiplied by the listed price. **Amount charged**
comes from the server. A difference is a question to investigate, not proof of
an extra or dishonest charge. Check the approved prices, dates, taxes and
fixed charges. A past bill is compared against the currently listed price,
so confirm the price that applied during that month.

## Water readings that may be missing

After a positive water reading, three or more consecutive zero days are flagged
as a possible reporting gap. A gap is not proof of a broken meter: a vacant flat
can also have zero use. Missing/invalid values are not turned into zero.
Water use is shown as unknown or incomplete for affected periods and its
cost estimate is withheld. Ask facilities to compare the physical meter and
the server records. A new nonzero reading ends the suspected gap for later
days; earlier periods remain incomplete.

The app remembers the suspected start date on this device, separately for
each server/account using a hashed account key. Only these dates are saved,
not the password, balance, bills or login token. This keeps a warning visible
when a reporting gap continues into the next month.

## Get the APK

1. GitHub → Actions → **build-apk** → Run workflow. Changes under `androidapp/`
   also start a build automatically.
2. Open the completed run and download **nyla-apk** under Artifacts.
3. Unzip it and install the APK on your phone.

The APK is signed with a debug certificate; it is not a Play Store release.
An update needs the same signing certificate as the installed app. Do not
uninstall the old app just to bypass a signature mismatch; investigate it first.

## Build locally

Requires Linux, the Android build dependencies, JDK 17 and Python 3.11:

```bash
cd androidapp
pip install "buildozer==1.5.0" "cython<3"
buildozer android debug
```

The toolchain versions are pinned in `buildozer.spec` and the GitHub workflow.
The output is in `androidapp/bin/`.

## Data and connection limits

The cost-history endpoint is not supported on every ELNet server. If it fails,
the app does not invent gas/water charges or assign the bill's other charges
to them. It keeps the available readings visible and explains what is missing.
Power units come from `kWhRec/DelToday/Month`; `CurrentDay/Month_EB/DG` are
rupee amounts. The original ELNetPPS APK and live responses confirm this split.

The community server may use plain HTTP. The app's public AES constant does
not make that connection private; the server needs HTTPS for transport security.
