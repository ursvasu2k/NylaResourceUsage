"""Persistent login, clear-on-sign-out and stale-worker regressions."""
import json
import os
from pathlib import Path
import sys
import urllib.error

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'androidapp'))
import elnet
import signin
from test_android_reporting import load_main_function
from android_loading_support import ManualClock, bind_retry

CREDENTIALS = signin.Credentials('http://example.test', 'TEST-FLAT', 'test-only-π-password')


def test_java_byte_buffer_preserves_all_iv_and_ciphertext_bytes():
    all_bytes = bytes(range(256))
    assert bytes(signin.AndroidCipher._java_bytes(all_bytes)) == all_bytes


def test_keystore_builder_uses_flat_java_varargs():
    class Builder:
        def __init__(self, alias, purposes): self.values = {}
        def setKeySize(self, size): pass
        def setRandomizedEncryptionRequired(self, required): pass
        def setBlockModes(self, *modes):
            assert modes and all(isinstance(x, str) for x in modes), 'Java String... must not receive a nested list'
            self.values['modes'] = modes
        def setEncryptionPaddings(self, *paddings):
            assert paddings and all(isinstance(x, str) for x in paddings)
            self.values['paddings'] = paddings
        def build(self): return self.values
    specs = []
    class Generator:
        @staticmethod
        def getInstance(*args): return Generator()
        def init(self, spec): specs.append(spec)
        def generateKey(self): pass
    class Keys:
        def containsAlias(self, alias): return False
        def getKey(self, alias, password): return 'native-key-placeholder'
    cipher = signin.AndroidCipher.__new__(signin.AndroidCipher)
    cipher.Builder, cipher.Generator, cipher.keys = Builder, Generator, Keys()
    cipher.cast = lambda name, value: value
    assert cipher._key(create=True) == 'native-key-placeholder'
    assert specs == [{'modes': ('GCM',), 'paddings': ('NoPadding',)}]


class TestCipher:
    __test__ = False

    def __init__(self):
        self.key = AESGCM.generate_key(bit_length=256)
        self.cleared = False

    def seal(self, plain):
        iv = os.urandom(12)
        return iv, AESGCM(self.key).encrypt(iv, plain, signin.AndroidCipher.AAD)

    def open(self, iv, data):
        return AESGCM(self.key).decrypt(iv, data, signin.AndroidCipher.AAD)

    def clear(self):
        self.cleared = True


def test_encrypted_file_roundtrip_contains_no_plaintext_and_uses_new_nonce(tmp_path):
    store = signin.EncryptedStore(tmp_path/'saved-signin.json', TestCipher())
    store.save(CREDENTIALS)
    first = store.path.read_bytes()
    assert CREDENTIALS.password.encode() not in first
    assert CREDENTIALS.username.encode() not in first
    assert CREDENTIALS.server.encode() not in first
    assert 'password' not in repr(CREDENTIALS)
    restarted = signin.Session(signin.EncryptedStore(store.path, store.cipher))
    assert restarted.restore() == CREDENTIALS and restarted.saved
    store.save(CREDENTIALS)
    assert first != store.path.read_bytes()
    assert store.load() == CREDENTIALS


@pytest.mark.parametrize('damage', ['ciphertext', 'version', 'json'])
def test_corrupt_saved_signin_never_loads_as_plaintext(tmp_path, damage):
    store = signin.EncryptedStore(tmp_path/'saved-signin.json', TestCipher())
    store.save(CREDENTIALS)
    blob = json.loads(store.path.read_text())
    if damage == 'ciphertext':
        blob['data'] = 'AAAA'
    elif damage == 'version':
        blob['version'] = 999
    store.path.write_text('broken' if damage == 'json' else json.dumps(blob))
    with pytest.raises(signin.StorageError) as error:
        store.load()
    assert CREDENTIALS.password not in str(error.value)


def test_signout_removes_saved_file_temporary_file_and_key(tmp_path):
    cipher = TestCipher()
    store = signin.EncryptedStore(tmp_path/'saved-signin.json', cipher)
    session = signin.Session(store)
    pending = session.begin(CREDENTIALS)
    session.remember(pending)
    store.path.with_suffix('.tmp').write_text('encrypted-placeholder')
    session.sign_out()
    session.remember(pending)  # Late network completion cannot save it again.
    assert session.credentials is None and not session.saved
    assert not store.path.exists() and not store.path.with_suffix('.tmp').exists()
    assert store.load() is None and cipher.cleared


def test_late_worker_cannot_replace_a_different_account():
    store = signin.MemoryStore()
    session = signin.Session(store)
    old = session.begin(CREDENTIALS)
    other = signin.Credentials('http://example.test', 'OTHER-FLAT', 'another-test-password')
    new = session.begin(other)
    session.remember(new)
    session.remember(old)
    assert store.load() == other


def test_save_failure_does_not_claim_signin_was_saved():
    class BrokenStore(signin.MemoryStore):
        def save(self, credentials): raise signin.StorageError('unavailable')
    session = signin.Session(BrokenStore())
    request = session.begin(CREDENTIALS)
    with pytest.raises(signin.StorageError):
        session.remember(request)
    assert not session.saved


def test_offline_restore_keeps_saved_account_and_schedules_retry():
    session = signin.Session(signin.MemoryStore())
    request = session.begin(CREDENTIALS)
    session.remember(request)
    shown = []
    method = load_main_function('_load_failed', {'signin': signin})
    class UI:
        def _loading_screen(self, message, retry=False): shown.append((message, retry))
    ui = UI();ui.session = session
    clock = ManualClock()
    bind_retry(ui, clock)
    method(ui, request, CREDENTIALS, False, True)
    assert session.credentials == CREDENTIALS and session.saved
    assert shown[0][1] and 'Retrying automatically' in shown[0][0]
    assert len(clock.events) == 1 and clock.events[0].delay == 1


def test_rejected_password_is_cleared_but_username_is_prefilled():
    session = signin.Session(signin.MemoryStore())
    request = session.begin(CREDENTIALS)
    session.remember(request)
    shown = []
    method = load_main_function('_load_failed', {'signin': signin})
    class UI:
        def _cancel_retry(self): pass
        def _login_screen(self, credentials, message): shown.append((credentials, message))
    ui = UI();ui.session = session
    method(ui, request, CREDENTIALS, True, True)
    assert session.credentials is None and session.store.load() is None
    assert shown[0][0].username == CREDENTIALS.username and shown[0][0].password == ''


def test_late_success_after_signout_cannot_display_report():
    session = signin.Session(signin.MemoryStore())
    request = session.begin(CREDENTIALS)
    session.sign_out()
    method = load_main_function('_load_complete', {'signin': signin})
    class UI:
        def _results(self, data): pytest.fail('Stale report displayed after sign-out')
    ui = UI();ui.session = session
    method(ui, request, {'messages': []})
    assert session.store.load() is None


@pytest.mark.parametrize('response,is_auth', [('offline', False), ('http401', True), ('rejected', True)])
def test_only_rejected_credentials_are_authentication_errors(monkeypatch, response, is_auth):
    def urlopen(*args, **kwargs):
        if response == 'offline': raise urllib.error.URLError('offline')
        if response == 'http401': raise urllib.error.HTTPError('http://example.test', 401, '', {}, None)
        class Reply:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b'{"Status":"Failure"}'
        return Reply()
    monkeypatch.setattr(elnet.urllib.request, 'urlopen', urlopen)
    client = elnet.Client(CREDENTIALS.server, CREDENTIALS.username, CREDENTIALS.password)
    with pytest.raises(elnet.ELNetError) as error:
        client.login()
    assert isinstance(error.value, elnet.AuthenticationError) is is_auth
