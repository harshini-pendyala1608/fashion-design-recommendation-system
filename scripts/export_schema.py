"""Writes db/schema.sql (MySQL DDL) from the SQLAlchemy models:  python -m scripts.export_schema"""
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

from app import models  # noqa: F401
from app.config import ROOT
from app.db import Base

parts = ["-- StyleSense database schema (MySQL 8+). Generated from app/models.py by scripts/export_schema.py.\n"]
for table in Base.metadata.sorted_tables:
    parts.append(str(CreateTable(table).compile(dialect=mysql.dialect())).strip() + " ENGINE=InnoDB;\n")
    for index in sorted(table.indexes, key=lambda i: i.name):
        parts.append(str(CreateIndex(index).compile(dialect=mysql.dialect())).strip() + ";\n")
(ROOT / "db" / "schema.sql").write_text("\n".join(parts), encoding="utf-8")
print("Wrote db/schema.sql")
