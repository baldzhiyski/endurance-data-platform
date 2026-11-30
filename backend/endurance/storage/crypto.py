"""Encrypt Strava tokens before they are stored.

A refresh token gives full read access to an athlete's Strava account, so a
leaked database backup must not leak tokens. Fernet (from the `cryptography`
package) is symmetric authenticated encryption: the same key encrypts and
decrypts, and any change to the stored text makes decryption fail instead of
returning garbage.

    cipher = TokenCipher(key)
    stored = cipher.encrypt("a1b2c3")   # "gAAAAABn..." different every time
    cipher.decrypt(stored)              # "a1b2c3"

The key lives in ENDURANCE_TOKEN_ENCRYPTION_KEY (backend/.env), never in the database.
"""

from cryptography.fernet import Fernet, InvalidToken


class TokenDecryptionError(Exception):
    """The stored token was encrypted with another key, or was changed."""


class TokenCipher:
    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode())

    @staticmethod
    def generate_key() -> str:
        """A new random key, as text to put in the .env file."""
        return Fernet.generate_key().decode()

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except InvalidToken as error:
            raise TokenDecryptionError("Cannot decrypt a stored Strava token.") from error
