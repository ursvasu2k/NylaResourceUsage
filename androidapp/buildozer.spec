[app]
title = Nyla Meter
author = Vaasu Kolla
package.name = nyla
package.domain = org.nyla.meter
source.dir = .
source.include_exts = py,png
icon.filename = %(source.dir)s/assets/icon.png
version = 0.4.1
android.numeric_version = 10250
# App-owned developer details embedded in AndroidManifest.xml.
android.meta_data = author=Vaasu Kolla,publisher=Vaasu Kolla,developer=Vaasu Kolla
# The toolchain is pinned in the GitHub workflow (buildozer 1.5.0 +
# python-for-android 2024.1.21, whose default Python 3.11.5 + NDK 25b compiles
# Kivy 2.3.0). Newer p4a defaults to Python 3.14 / NDK r28, which Kivy 2.3 can't
# build against.
requirements = python3,kivy==2.3.0,pyjnius
orientation = portrait
fullscreen = 0

# Pin python-for-android to the Jan-2024 release, whose default Python is 3.11.5
# (compiles Kivy 2.3.0). The current p4a default (Python 3.14) does not. buildozer
# clones this exact tag and uses it, overriding any pip-installed p4a.
p4a.fork = kivy
p4a.branch = v2024.01.21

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
