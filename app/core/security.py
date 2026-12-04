"""Mã hóa và xác minh mật khẩu người dùng."""

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

password_hash = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng thuật toán Argon2 trước khi lưu vào database."""
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Kiểm tra mật khẩu người dùng nhập có khớp với mật khẩu đã băm hay không."""
    return password_hash.verify(plain_password, hashed_password)
