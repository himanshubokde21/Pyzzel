import pytest

from pyzzel import Base, Column, Integer, Numeric, String, func
from pyzzel.errors import QueryError
from pyzzel.sql.conditions import Condition


@pytest.fixture(autouse=True)
def restore_registry():
    original = Base._registry.copy()
    Base._registry.clear()
    yield
    Base._registry.clear()
    Base._registry.update(original)


@pytest.fixture
def models():
    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True)
        name = Column(String)
        age = Column(Integer)
        email = Column(String)

    class Order(Base):
        __tablename__ = "orders"
        id = Column(Integer, primary_key=True)
        user_id = Column(Integer, foreign_key="users.id")
        total = Column(Numeric)

    return User, Order


def test_aggregate_examples_one_and_two(models):
    User, Order = models
    assert User.select(func.count()).to_sql() == (
        'SELECT COUNT(*) AS "count" FROM "users"', ()
    )
    statement = Order.select(
        Order.user_id,
        func.sum(Order.total).label("spent"),
        func.count(),
    ).group_by(Order.user_id).to_sql()
    assert statement == (
        'SELECT "user_id", SUM("total") AS "spent", COUNT(*) AS "count" '
        'FROM "orders" GROUP BY "user_id"', ()
    )


def test_aggregate_examples_three_and_four(models):
    User, Order = models
    joined = User.select(
        User.name,
        func.count().label("orders"),
        func.sum(Order.total),
    ).join(Order).where(Order.total > 0).group_by(User.name).having(
        func.sum(Order.total) > 100
    ).order_by(func.sum(Order.total).desc()).limit(5).to_sql()
    assert joined == (
        'SELECT "users"."name", COUNT(*) AS "orders", SUM("orders"."total") AS "sum_total" '
        'FROM "users" INNER JOIN "orders" ON "orders"."user_id" = "users"."id" '
        'WHERE "orders"."total" > %s GROUP BY "users"."name" '
        'HAVING SUM("orders"."total") > %s ORDER BY SUM("orders"."total") DESC LIMIT %s',
        (0, 100, 5),
    )
    assert func.count(Order.user_id, distinct=True).render() == (
        'COUNT(DISTINCT "user_id") AS "count_distinct_user_id"'
    )
    assert func.count(User.email).render() == 'COUNT("email") AS "count_email"'
    assert [func.avg(User.age).render(), func.min(User.age).render(), func.max(User.age).render()] == [
        'AVG("age") AS "avg_age"', 'MIN("age") AS "min_age"', 'MAX("age") AS "max_age"'
    ]


def test_aggregate_example_five_binds_having_values_in_clause_order(models):
    User, Order = models
    statement = Order.select(Order.user_id, func.sum(Order.total)).group_by(Order.user_id).having(
        func.count() > 1, func.max(Order.total) < 500
    ).to_sql()
    assert statement == (
        'SELECT "user_id", SUM("total") AS "sum_total" FROM "orders" '
        'GROUP BY "user_id" HAVING (COUNT(*) > %s AND MAX("total") < %s)',
        (1, 500),
    )


def test_aggregate_condition_contract_and_query_immutability(models):
    User, _ = models
    predicate = func.count() > 0
    assert isinstance(predicate, Condition)
    assert hash(predicate)
    with pytest.raises(TypeError, match="Use &"):
        bool(predicate)
    aggregate = func.count(User.id)
    assert hash(aggregate)
    with pytest.raises(TypeError, match="Use &"):
        bool(aggregate == 1)
    original = User.select(User.age)
    grouped = original.group_by(User.age)
    assert original.grouping == ()
    assert grouped.grouping == (User.age,)
    assert grouped.having(func.count() > 0).having_condition.has_aggregate


def test_grouping_aggregate_validation(models):
    User, Order = models
    with pytest.raises(QueryError, match="must appear in group_by"):
        User.select(User.name, func.count()).to_sql()
    with pytest.raises(QueryError, match=r"select\(\) must specify"):
        User.select().group_by(User.age).to_sql()
    with pytest.raises(QueryError, match="use having"):
        User.select().where(func.count() > 1)
    with pytest.raises(QueryError, match="use having"):
        User.update_where(func.count() > 1, age=3)
    with pytest.raises(QueryError, match="use having"):
        User.delete_where(func.count() > 1)
    with pytest.raises(QueryError, match="use having"):
        User.get(func.count() > 1)
    with pytest.raises(QueryError, match="aggregates"):
        User.select(func.count()).with_(orders=Order.user_id)
    with pytest.raises(QueryError, match="cannot be combined"):
        User.select(func.count()).count()
    with pytest.raises(QueryError, match="Unknown column"):
        User.select(func.count(Order.id)).to_sql()
    with pytest.raises(QueryError, match="Unknown column"):
        User.select(func.count()).having(func.sum(Order.total) > 1).to_sql()
    with pytest.raises(QueryError, match="Invalid column label"):
        func.count().label('bad"label')


def test_duplicate_automatic_names_and_group_order_validation(models):
    User, Order = models
    with pytest.raises(QueryError, match="use .label"):
        User.select(func.sum(User.age), func.sum(User.age)).to_sql()
    with pytest.raises(QueryError, match="must be grouped or aggregated"):
        User.select(User.age, func.count()).group_by(User.age).order_by(User.name).to_sql()
    with pytest.raises(QueryError, match="Unknown column"):
        User.select(User.age).group_by(Order.total).to_sql()


def test_conditions_combine_and_aggregate_ordering(models):
    User, _ = models
    condition = (func.count() > 1) | (func.max(User.age) < 50)
    statement = User.select(func.count()).having(~condition).to_sql()
    assert 'HAVING NOT ((COUNT(*) > %s OR MAX("age") < %s))' in statement.sql
    assert statement.params == (1, 50)
    assert User.select(func.count()).order_by(func.count().desc()).to_sql().sql.endswith(
        "ORDER BY COUNT(*) DESC"
    )


def test_aggregate_import_does_not_load_psycopg():
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-c", "import sys, pyzzel; assert 'psycopg' not in sys.modules"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_old_select_sql_remains_unchanged(models):
    User, _ = models
    assert User.select(User.name).where(User.age > 18).order_by(User.name).to_sql() == (
        'SELECT "name" FROM "users" WHERE "age" > %s ORDER BY "name" ASC', (18,)
    )
