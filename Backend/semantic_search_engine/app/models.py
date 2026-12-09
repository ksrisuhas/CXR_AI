from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, ForeignKey
from sqlalchemy import Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import declarative_base
from pgvector.sqlalchemy import Vector

Base = declarative_base()

class KnowledgeChunk(Base):

    __tablename__ = "knowledge_chunks"

    id = Column(Integer, primary_key=True)

    content = Column(Text)

    source = Column(Text)

    embedding = Column(Vector(384))

    document_id = Column(Integer, ForeignKey("documents.id", name="fk_knowledge_chunks_document_id"), nullable=True)
    chunk_index = Column(Integer, nullable=True)
    page_number = Column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_chunks_document_chunk"),
        CheckConstraint("chunk_index IS NULL OR chunk_index >= 0", name="ck_knowledge_chunks_chunk_index_nonnegative"),
        CheckConstraint("document_id IS NULL OR chunk_index IS NOT NULL", name="ck_knowledge_chunks_document_chunk_index_required"),
        CheckConstraint("page_number IS NULL OR page_number >= 1", name="ck_knowledge_chunks_page_number_positive"),
    )


class DocumentRecord(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_name = Column(Text, nullable=False)
    file_type = Column(String(10), nullable=False)
    file_hash = Column(String(64), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    chunk_count = Column(Integer, nullable=False, default=0, server_default="0")

    __table_args__ = (
        UniqueConstraint("file_hash", name="uq_documents_file_hash"),
        CheckConstraint("file_size >= 0", name="ck_documents_file_size_nonnegative"),
        CheckConstraint("chunk_count >= 0", name="ck_documents_chunk_count_nonnegative"),
    )
