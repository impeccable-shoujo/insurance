from datetime import datetime

from sqlalchemy import ARRAY, BigInteger, DateTime, Text

from modules.product.model import Product


def test_product_model_matches_database_schema() -> None:
    table = Product.__table__

    # 与 deploy/postgres/init/01-init-biz-schema.sql 对齐
    assert table.columns.id.type.__class__ is BigInteger
    assert table.columns.highlights.type.__class__ is ARRAY
    assert table.columns.highlights.type.item_type.__class__ is Text

    created_at = table.columns.created_at
    updated_at = table.columns.updated_at
    assert isinstance(created_at.type, DateTime)
    assert created_at.type.timezone is True
    assert created_at.server_default is not None
    assert isinstance(updated_at.type, DateTime)
    assert updated_at.type.timezone is True
    assert updated_at.server_default is not None


def test_product_timestamps_are_python_datetimes() -> None:
    assert Product.__mapper__.columns.created_at.type.python_type is datetime
    assert Product.__mapper__.columns.updated_at.type.python_type is datetime
