"""Generate PBKDF2 password hashes for .env configuration."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth import hash_password

if __name__ == "__main__":
    defaults = [("admin", "admin123"), ("faculty", "faculty123"), ("guest", "guest123")]
    print("# Copy these into your .env file:\n")
    for username, password in defaults:
        print(f"{username.upper()}_USERNAME={username}")
        print(f"{username.upper()}_PASSWORD_HASH={hash_password(password)}")
        print()
