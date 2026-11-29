# Nyla Meter — Android app

One screen: log in with your flat ID and password, see your last 12 monthly
bills with the **Others** charge highlighted. Read-only; your password goes
only to your community's ELNet server to log in. Each person uses their own
login — do not collect anyone else's.

No native dependencies: a pure-Python AES (`aes.py`, verified byte-for-byte
against the app's cipher) plus `urllib`. `elnet.py` is the read-only client;
`main.py` is the Kivy UI.

## Get the APK (no toolchain needed)

1. On GitHub: **Actions** tab → **build-apk** → **Run workflow** (or it runs
   automatically when `androidapp/**` changes).
2. When it finishes, open the run and download the **nyla-apk** artifact (a zip
   containing the `.apk`).
3. On your phone, allow "install unknown apps" for your browser/file manager,
   then open the `.apk` to install.

It's a **debug** build (unsigned) — fine for your own use and sharing with
neighbours; not for the Play Store.

## Plain HTTP note

The ELNet server uses `http://`. Python's `urllib` talks over raw sockets, so
Android's cleartext-traffic restriction does not block it. The real fix is for
the committee to put the server on HTTPS.

## Build locally instead (optional)

Needs Linux + buildozer:

```bash
cd androidapp
pip install buildozer cython
buildozer android debug      # first run downloads the Android SDK/NDK (slow)
# APK appears in androidapp/bin/
```
