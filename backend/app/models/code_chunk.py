from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.config import get_settings
from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.repository_file import RepositoryFile


class CodeChunk(Base):
    """Syntax-aware chunk of an indexed file, with its vector embedding."""

    __tablename__ = "code_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_file_id: Mapped[int] = mapped_column(
        ForeignKey("repository_files.id"), index=True
    )
    symbol_name: Mapped[str] = mapped_column(String(512), default="")
    symbol_type: Mapped[str] = mapped_column(String(32), default="module")  # module|class|function
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str] = mapped_column(String(255), default="")
    embedding = mapped_column(Vector(get_settings().embedding_dim), nullable=True)

    repository_file: Mapped["RepositoryFile"] = relationship(back_populates="chunks")
