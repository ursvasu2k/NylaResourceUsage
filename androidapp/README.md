# Nyla Meter for Android

A read-only app for residents to understand their electricity, gas and water use.
Everyone signs in with their own flat ID and password. After a successful
sign-in, the Android app remembers that account securely on that phone.

The app uses the supplied full-size gas, water and power icon with its existing
rounded gold border in `assets/icon.png`.
Its author, publisher and developer are **Vaasu Kolla**. These details are
embedded in the APK's application metadata and shown under **About this app**
at the bottom of **Prices**. The small bottom-right credit reads **Vaasu**.

## Staying signed in

The power mode and balance appear as soon as the latest reading arrives.
Prices, gas/water readings and past bills load afterward, without holding up
the first screen. Older bills show a loading message until they are ready.
If the first reading stalls, a 25-second watchdog starts an automatic retry and
keeps the sign-in. Connection failures retry after 1, 2, 4, 8 and 16 seconds,
then every 30 seconds while Nyla stays open. **Retry now** is optional; no
button press is required to recover when the server becomes reachable.
Retries stop in the background or after Sign out, and resume with a fresh
check when the app is reopened. Rejected credentials ask for sign-in instead
of retrying the same password. At most two requests can run at once, including
an earlier request still unwinding after a timeout.
Individual requests use at most 8 seconds of socket wait, and
the loader stops starting extra requests after its 45-second budget. Delayed
results from a previous refresh or signed-out account are ignored.

- Open the app again to load fresh reports without entering credentials again.
- Returning from the home screen or another app automatically refreshes the
  balance, power mode and consumption without asking for credentials. Earlier
  requests are discarded so an old response cannot replace the fresh reading.
  The **Electricity and balance checked** time includes seconds. **Refresh**
  also loads the latest server data whenever you need it.
- **Sign out** removes the saved sign-in and opens a blank form for another
  account. A network failure keeps the saved sign-in and retries automatically.
- If the server rejects the credentials, the app asks for the password again
  and keeps the server address and flat ID filled in.

The server address, username and password are encrypted together with
AES-GCM using an app-only Android Keystore key. The encrypted file is in
Android's private no-backup directory; no plaintext credential file or
exported key is written. This does not use the ELNet server's public AES key.
Reinstalling, clearing app data or losing the Keystore key requires signing
in again. Desktop previews keep credentials in memory only.

Sign out cancels pending login results, so an earlier request cannot sign the
user back in or save credentials after they have signed out. If secure storage
is unavailable, sign-in still works for the current session and the report
explains that it could not remember the account.

## What residents see

- **Usage & costs:** choose Today, This week or This month. Each utility shows
  how much was used, the listed price, the expected cost, the amount charged,
  and any difference that needs explaining.
- **Gas & Water by day:** shows both utilities side by side for every day of
  the current month, with meter counts, estimated costs and separate daily
  charges when shared by the server. Missing charges stay **Not shared**.
  These readings help explain the combined bill amount without assuming it
  contains only gas and water. The last nonzero water reading before a possible gap is
  green; suspected missing water readings are yellow and have no cost estimate.
- **Past bills:** separates regular electricity, generator electricity and
  gas/water and other charges. Under **Gas & Water (estimated)**, the app loads that
  bill month's daily readings, multiplies by the current listed prices and
  compares their total with the combined bill amount. These are estimates,
  not confirmed separate gas/water deductions. Incomplete readings or a water
  gap prevent a full estimate. The figures keep their paise.
- **Prices:** shows the community's listed prices in one place.

At the end of the usage, daily-history and bill views, a note explains that
separate gas/water billing details have not been shared as they have for power.
Costs marked **estimated** use available counts and current listed prices;
they are not confirmed deductions. The bill-history column **Gas & Water /
other charges** keeps the server's combined amount and may include other fees.

The report header shows **Logged in flat** so residents can confirm whose
account they are viewing. A tiny, light-gray **Vaasu** label appears
in the bottom-right corner of the app.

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

**Where did my balance go?** shows server-reported grid and generator charges
for the selected period. Today's and this month's electricity units and charges
come from the same HomeData response, rather than mixing separately fetched
trend readings with those amounts. HomeData rounds its units; small paise
differences may result. The check shows when that response was retrieved.

For a confirmed same-period total, remaining deduction is total deducted minus
grid, generator, solar and fixed charges. For example, Rs 120 minus Rs 30 grid
and Rs 80 generator leaves Rs 10 when the other known charges are zero. That
Rs 10 is **not automatically a gas/water charge**: it may include other fees.
Compare it with the gas/water estimates and request an itemized ledger.

This community's verified HomeData, live-balance and deduction-option responses
do not share an all-utilities daily deduction total. The app therefore leaves
the total and remainder unknown. A current balance, estimated costs or a
balance drop are not substituted for that total. Balance changes can also
include top-ups, refunds and adjustments. Fixed navigation uses its own opaque
pane above a standard clipped report view. The larger navigation buttons stay
in two rows while the report scrolls.

## Water readings that may be missing

After a positive water reading, three or more consecutive zero days are flagged
as a possible reporting gap. A gap is not proof of a broken meter: a vacant flat
can also have zero use. Missing/invalid values are not turned into zero.
Water use is shown as unknown or incomplete for affected periods and its
cost estimate is withheld. Ask facilities to compare the physical meter and
the server records. A new nonzero reading ends the suspected gap for later
days; earlier periods remain incomplete.

The app remembers the suspected start date on this device, separately for
each server/account using a hashed account key. The reading-notes file holds
only these dates; saved sign-in is encrypted separately as described above.
Balance, bills and login tokens are not saved. This keeps a warning visible
when a reporting gap continues into the next month.

## Get the APK

1. GitHub → Actions → **build-apk** → Run workflow. Changes under `androidapp/`
   also start a build automatically.
2. Open the completed run and download **nyla-apk** under Artifacts.
3. Unzip it and install the APK on your phone.

The APK is signed with a debug certificate; it is not a Play Store release.
An update needs the same signing certificate as the installed app. Do not
uninstall the old app just to bypass a signature mismatch; investigate it first.
The workflow creates/caches a dedicated test key and explicitly signs and
verifies the finished APK with it, independently of the build tools' default
debug key location. Cache removal can still change that key; a release needs a
separately managed release key. No signing key is committed or uploaded as an
APK artifact.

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
