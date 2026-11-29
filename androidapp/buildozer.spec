[app]
title = Nyla Meter
package.name = nyla
package.domain = org.nyla.meter
source.dir = .
source.include_exts = py
version = 0.1
# Pin a known-good toolchain: Kivy 2.3.0 does not compile against Python 3.14
# (removed _PyList_Extend) or NDK r28 (changed GL signatures), which p4a now
# defaults to. Python 3.11 + NDK 25b is the battle-tested combination.
requirements = python3==3.11.9,kivy==2.3.0
orientation = portrait
fullscreen = 0

# Plain-HTTP server access: Python's urllib uses raw sockets and is not subject
# to Android's cleartext policy, but set the flag too so nothing else blocks it.
android.permissions = INTERNET
android.api = 34
android.minapi = 24
android.ndk = 25b
# Single arch (arm64, used by essentially all current phones) to halve build time.
android.archs = arm64-v8a
android.allow_backup = 1
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
