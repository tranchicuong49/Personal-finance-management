from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Lớp nền dùng chung cho toàn bộ SQLAlchemy models trong dự án."""
