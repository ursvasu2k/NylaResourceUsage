[app]
title = Nyla Meter
package.name = nyla
package.domain = org.nyla.meter
source.dir = .
source.include_exts = py
version = 0.1
requirements = python3,kivy==2.3.0
orientation = portrait
fullscreen = 0

# Plain-HTTP server access: Python's urllib uses raw sockets and is not subject
# to Android's cleartext policy, but set the flag too so nothing else blocks it.
android.permissions = INTERNET
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = 1

[buildozer]
log_level = 2
warn_on_root = 0
