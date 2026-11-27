"""Print a new TOKEN_ENCRYPTION_KEY."""
from cryptography.fernet import Fernet

print(Fernet.generate_key().decode())
