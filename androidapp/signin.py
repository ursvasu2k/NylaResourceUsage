"""Remember an Android sign-in using an app-only Android Keystore AES key.

No plaintext credentials, server AES constant, or exported encryption key is
used for local storage. Desktop previews keep sign-in data in memory only.
"""
import base64
from dataclasses import dataclass, field
import json
import os
from pathlib import Path


class StorageError(Exception):
    pass


@dataclass(frozen=True)
class Credentials:
    server: str
    username: str
    password: str = field(repr=False)

    def checked(self):
        if any(not isinstance(v, str) or not v or len(v) > 8192
               for v in (self.server, self.username, self.password)):
            raise ValueError('Incomplete sign-in')
        if not self.server.startswith(('http://', 'https://')):
            raise ValueError('Invalid server address')
        return self


class MemoryStore:
    """Used by non-Android previews; never writes a password to disk."""
    def __init__(self):
        self.value = None

    def load(self):
        return self.value

    def save(self, credentials):
        self.value = credentials.checked()

    def clear(self):
        self.value = None


class AndroidCipher:
    ALIAS = 'org.nyla.meter.saved-signin.v1'
    AAD = b'nyla.saved-signin.v1'

    def __init__(self):
        from jnius import autoclass, cast
        self.cast = cast
        self.Cipher = autoclass('javax.crypto.Cipher')
        self.GCM = autoclass('javax.crypto.spec.GCMParameterSpec')
        self.Generator = autoclass('javax.crypto.KeyGenerator')
        self.Builder = autoclass('android.security.keystore.KeyGenParameterSpec$Builder')
        self.keys = autoclass('java.security.KeyStore').getInstance('AndroidKeyStore')
        self.keys.load(None)

    @staticmethod
    def _java_bytes(value):
        # PyJNIus accepts a bytearray buffer for Java byte[]. Integer lists
        # with negative entries overflow while constructing GCMParameterSpec.
        return bytearray(value)

    @staticmethod
    def _bytes(value):
        return bytes(v & 255 for v in value)

    def _key(self, create=False):
        if not self.keys.containsAlias(self.ALIAS):
            if not create:
                raise StorageError('Saved sign-in key is unavailable')
            # KeyProperties.PURPOSE_ENCRYPT | PURPOSE_DECRYPT = 3.
            builder = self.Builder(self.ALIAS, 3)
            builder.setKeySize(256)
            # PyJNIus packs Java varargs itself. A Python list here becomes a
            # nested String[] and Android aborts with ArrayStoreException.
            builder.setBlockModes('GCM')
            builder.setEncryptionPaddings('NoPadding')
            builder.setRandomizedEncryptionRequired(True)
            generator = self.Generator.getInstance('AES', 'AndroidKeyStore')
            generator.init(self.cast('java.security.spec.AlgorithmParameterSpec', builder.build()))
            generator.generateKey()
        return self.keys.getKey(self.ALIAS, None)

    def seal(self, plain):
        cipher = self.Cipher.getInstance('AES/GCM/NoPadding')
        cipher.init(1, self.cast('java.security.Key', self._key(create=True)))
        cipher.updateAAD(self._java_bytes(self.AAD))
        encrypted = self._bytes(cipher.doFinal(self._java_bytes(plain)))
        return self._bytes(cipher.getIV()), encrypted

    def open(self, iv, encrypted):
        cipher = self.Cipher.getInstance('AES/GCM/NoPadding')
        parameters = self.cast('java.security.spec.AlgorithmParameterSpec', self.GCM(128, self._java_bytes(iv)))
        cipher.init(2, self.cast('java.security.Key', self._key()), parameters)
        cipher.updateAAD(self._java_bytes(self.AAD))
        return self._bytes(cipher.doFinal(self._java_bytes(encrypted)))

    def clear(self):
        if self.keys.containsAlias(self.ALIAS):
            self.keys.deleteEntry(self.ALIAS)


class EncryptedStore:
    def __init__(self, path, cipher):
        self.path, self.cipher = Path(path), cipher

    def load(self):
        try:
            if not self.path.exists():
                return None
            if self.path.stat().st_size > 65536:
                raise ValueError('Invalid saved sign-in')
            blob = json.loads(self.path.read_text(encoding='utf-8'))
            if blob['version'] != 1:
                raise ValueError('Unknown saved-sign-in version')
            iv, encrypted = [base64.b64decode(blob[k], validate=True) for k in ('iv', 'data')]
            plain = self.cipher.open(iv, encrypted)
            data = json.loads(plain.decode('utf-8'))
            return Credentials(data['server'], data['username'], data['password']).checked()
        except Exception:
            raise StorageError('Saved sign-in could not be opened') from None

    def save(self, credentials):
        try:
            credentials.checked()
            plain = json.dumps({'server': credentials.server, 'username': credentials.username,
                                'password': credentials.password}, ensure_ascii=False).encode('utf-8')
            iv, encrypted = self.cipher.seal(plain)
            blob = {'version': 1, 'iv': base64.b64encode(iv).decode('ascii'),
                    'data': base64.b64encode(encrypted).decode('ascii')}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix('.tmp')
            with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as stream:
                json.dump(blob, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except Exception:
            raise StorageError('Sign-in could not be saved securely') from None

    def clear(self):
        try:
            self.path.unlink(missing_ok=True)
            self.path.with_suffix('.tmp').unlink(missing_ok=True)
        except OSError:
            raise StorageError('Saved sign-in could not be removed') from None
        # Once the credential file is gone, a leftover key cannot restore it.
        try:
            self.cipher.clear()
        except Exception:
            pass


def create_store():
    from kivy.utils import platform
    if platform != 'android':
        return MemoryStore()
    try:
        from jnius import autoclass
        activity = autoclass('org.kivy.android.PythonActivity').mActivity
        private = activity.getApplicationContext().getNoBackupFilesDir().getAbsolutePath()
        return EncryptedStore(Path(str(private))/'saved-signin.json', AndroidCipher())
    except Exception:
        raise StorageError('Secure sign-in storage is unavailable') from None


class Session:
    """Ignore stale login results so Sign out cannot be undone by a worker."""
    def __init__(self, store):
        self.store, self.credentials, self.generation = store, None, 0
        self.saved = False

    def restore(self):
        self.credentials = self.store.load()
        self.saved = self.credentials is not None
        return self.credentials

    def begin(self, credentials):
        if credentials != self.credentials:
            self.saved = False
        self.credentials = credentials.checked()
        self.generation += 1
        return self.generation

    def current(self, generation):
        return generation == self.generation and self.credentials is not None

    def remember(self, generation):
        if self.current(generation):
            self.store.save(self.credentials)
            self.saved = True

    def sign_out(self):
        self.generation += 1
        self.credentials = None
        self.saved = False
        self.store.clear()
