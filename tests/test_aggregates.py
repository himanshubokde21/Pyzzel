import os
from decimal import Decimal

import pytest

from pyzzel import Base, Column, Float, Integer, Numeric, String, func
from pyzzel.errors import TooManyRowsError


pytestmark = pytest.mark.skipif(
    not os.environ.get("PYZZEL_TEST_DATABASE_URL"),
    reason="Set PYZZEL_TEST_DATABASE_URL to a dedicated disposable PostgreSQL test database.",
)


@pytest.fixture
def models(database, prepare_test_table):
    user_table = "pyzzel_test_aggregate_users"
    order_table = "pyzzel_test_aggregate_orders"
    prepare_test_table(order_table)
    prepare_test_table(user_table)

    class User(Base):
        __tablename__ = user_table
        id = Column(Integer, primary_key=True)
        name = Column(String, nullable=False)
        region = Column(String)
        age = Column(Integer)
        decimal_amount = Column(Numeric(10, 2))
        float_amount = Column(Float)

    class Order(Base):
        __tablename__ = order_table
        id = Column(Integer, primary_key=True)
        user_id = Column(Integer, foreign_key=f"{user_table}.id")
        total = Column(Integer)

    Base.create_tables()
    return User, Order


def test_group_aggregates_having_and_parameterized_values(models):
    User, Order = models
    first = User.create(name="first", region="north")
    second = User.create(name="second", region="north")
    empty = User.create(name="empty", region="south")
    Order.create(user_id=first.id, total=40)
    Order.create(user_id=first.id, total=60)
    Order.create(user_id=second.id, total=50)
    Order.create(user_id=empty.id, total=None)

    rows = User.select(
        User.region,
        func.count(Order.id).label("orders"),
        func.count(Order.total).label("priced"),
        func.sum(Order.total).label("revenue"),
        func.avg(Order.total).label("average"),
        func.min(Order.total).label("minimum"),
        func.max(Order.total).label("maximum"),
    ).left_join(Order).group_by(User.region).having(
        func.sum(Order.total) > 75
    ).order_by(User.region).all()

    assert len(rows) == 1
    assert rows[0].region == "north"
    assert (rows[0].orders, rows[0].priced, rows[0].revenue) == (3, 3, 150)
    assert isinstance(rows[0].revenue, int)
    assert (rows[0].average, rows[0].minimum, rows[0].maximum) == (50, 40, 60)


def test_left_join_count_null_groups_and_empty_aggregate(models):
    User, Order = models
    user = User.create(name="no orders", region=None)
    rows = User.select(
        User.region,
        func.count().label("joined_rows"),
        func.count(Order.id).label("orders"),
        func.count(Order.total).label("priced"),
        func.sum(Order.total).label("total"),
    ).left_join(Order).group_by(User.region).all()
    assert len(rows) == 1
    assert rows[0].region is None
    assert (rows[0].joined_rows, rows[0].orders, rows[0].priced) == (1, 0, 0)
    assert rows[0].total is None

    empty_result = User.select(func.count()).where(User.name == "missing").all()
    assert len(empty_result) == 1 and empty_result[0].count == 0
    no_rows = Order.select(
        func.count().label("all_orders"),
        func.count(Order.total).label("priced_orders"),
        func.count(Order.user_id, distinct=True).label("users"),
        func.sum(Order.total).label("total"),
    ).where(Order.id < 0).first()
    assert (no_rows.all_orders, no_rows.priced_orders, no_rows.users) == (0, 0, 0)
    assert no_rows.total is None


def test_count_column_nulls_and_distinct_values(models):
    User, Order = models
    first = User.create(name="first", region="north")
    second = User.create(name="second", region="north")
    Order.create(user_id=first.id, total=10)
    Order.create(user_id=second.id, total=None)
    row = Order.select(
        func.count().label("all_orders"),
        func.count(Order.total).label("priced_orders"),
        func.count(Order.user_id, distinct=True).label("distinct_users"),
    ).first()
    assert (row.all_orders, row.priced_orders, row.distinct_users) == (2, 1, 2)


def test_bulk_generated_ids_and_database_state_for_aggregate(models):
    User, _ = models
    ids = User.create_many([
        {"name": f"bulk-{index}", "region": "bulk"} for index in range(25)
    ])
    assert len(ids) == 25 and len(set(ids)) == 25
    result = User.select(
        func.count().label("count"), func.min(User.id), func.max(User.id)
    ).where(User.region == "bulk").first()
    assert result.count == 25
    assert result.min_id == min(ids) and result.max_id == max(ids)


def test_numeric_float_python_types_grouping_and_row_guard(models, monkeypatch):
    User, _ = models
    User.create(name="a", region="north", age=20, decimal_amount=Decimal("2.50"), float_amount=1.5)
    User.create(name="b", region="north", age=30, decimal_amount=Decimal("3.75"), float_amount=2.5)
    User.create(name="c", region="south", age=40, decimal_amount=Decimal("8.00"), float_amount=4.0)
    rows = User.select(
        User.region,
        func.sum(User.decimal_amount).label("decimal_sum"),
        func.avg(User.decimal_amount).label("decimal_average"),
        func.avg(User.age).label("integer_average"),
        func.sum(User.float_amount).label("float_sum"),
        func.avg(User.float_amount).label("float_average"),
        func.min(User.decimal_amount).label("minimum"),
        func.max(User.decimal_amount).label("maximum"),
        func.min(User.float_amount).label("float_minimum"),
        func.max(User.float_amount).label("float_maximum"),
    ).where(User.name != "").group_by(User.region, User.name).having(
        func.max(User.decimal_amount) > Decimal("0")
    ).order_by(func.sum(User.decimal_amount).desc()).limit(2).all()
    assert len(rows) == 2
    assert isinstance(rows[0].decimal_sum, Decimal)
    assert isinstance(rows[0].decimal_average, Decimal)
    assert isinstance(rows[0].integer_average, Decimal)
    assert isinstance(rows[0].float_sum, float)
    assert isinstance(rows[0].float_average, float)
    assert isinstance(rows[0].minimum, Decimal)
    assert isinstance(rows[0].maximum, Decimal)
    assert isinstance(rows[0].float_minimum, float)
    assert isinstance(rows[0].float_maximum, float)

    monkeypatch.setattr(User, "max_rows", 1)
    with pytest.raises(TooManyRowsError):
        User.select(User.region, func.count()).group_by(User.region).all()


def test_aggregates_inside_transaction_and_parameterized_having(models):
    User, _ = models
    malicious = "name'); DROP TABLE pyzzel_test_aggregate_users;--"
    with Base.transaction():
        User.create(name=malicious, region="safe", age=42)
        statement = User.select(
            User.region,
            func.count().label("count"),
        ).group_by(User.region).having(func.max(User.name) == malicious).to_sql()
        assert malicious not in statement.sql
        assert statement.params == (malicious,)
        row = User.select(
            User.region,
            func.count().label("count"),
        ).group_by(User.region).having(func.max(User.name) == malicious).first()
        assert row.count == 1
    assert User.select(func.count()).first().count == 1
