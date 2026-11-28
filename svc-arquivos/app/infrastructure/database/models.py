from sqlalchemy import Column, DateTime, Index, Integer, String
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class StoredFile(Base):
    __tablename__ = "kealex_stored_files"
    __table_args__ = (
        Index("ix_kealex_stored_files_owner", "tenant_id", "uploaded_by_id", "created_at"),
        Index("ix_kealex_stored_files_process", "tenant_id", "process_id", "deleted_at"),
        Index(
            "uq_kealex_stored_files_idempotency",
            "tenant_id",
            "uploaded_by_id",
            "idempotency_key",
            unique=True,
        ),
    )

    id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), primary_key=True)
    tenant_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=False)
    uploaded_by_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=False)
    original_name = Column(String(255), nullable=False)
    content_type = Column(String(127), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64).with_variant(mysql.CHAR(64), "mysql"), nullable=False)
    process_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=True)
    idempotency_key = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"), nullable=False)
    deleted_at = Column(DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"), nullable=True)


class FileAuditEvent(Base):
    __tablename__ = "kealex_file_audit_events"
    __table_args__ = (
        Index("ix_kealex_file_audit_tenant_time", "tenant_id", "occurred_at"),
        Index("ix_kealex_file_audit_file_time", "file_id", "occurred_at"),
    )

    id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), primary_key=True)
    tenant_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=False)
    actor_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=False)
    file_id = Column(String(36).with_variant(mysql.CHAR(36), "mysql"), nullable=True)
    action = Column(String(32), nullable=False)
    occurred_at = Column(DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"), nullable=False)
