import pytest

from pyzzel import Base, Column, Integer, String, alias, func
from pyzzel.errors import QueryError
from pyzzel.sql import Statement


@pytest.fixture
def models():
    original = Base._registry.copy()
    Base._registry.clear()

    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True)
        name = Column(String)
        age = Column(Integer)
        email = Column(String)
        min_age = Column(Integer)

    class Order(Base):
        __tablename__ = "orders"
        id = Column(Integer, primary_key=True)
        user_id = Column(Integer, foreign_key="users.id")
        total = Column(Integer)

    class Employee(Base):
        __tablename__ = "employees"
        id = Column(Integer, primary_key=True)
        name = Column(String)
        manager_id = Column(Integer, foreign_key="employees.id")

    class Message(Base):
        __tablename__ = "messages"
        id = Column(Integer, primary_key=True)
        sender_id = Column(Integer, foreign_key="users.id")
        receiver_id = Column(Integer, foreign_key="users.id")
        body = Column(String)

    class Sub(Base):
        __tablename__ = "subscribers"
        id = Column(Integer, primary_key=True)
        email = Column(String)

    yield User, Order, Employee, Message, Sub
    Base._registry.clear()
    Base._registry.update(original)


def test_right_and_full_join_exact_sql(models):
    User, Order, *_ = models
    right = User.select(User.name, Order.total).right_join(Order).to_sql()
    assert right == Statement(
        'SELECT "users"."name", "orders"."total" FROM "users" RIGHT JOIN "orders" '
        'ON "orders"."user_id" = "users"."id"', ()
    )
    assert User.select(User.name, Order.total).full_join(Order).to_sql().sql == (
        'SELECT "users"."name", "orders"."total" FROM "users" FULL JOIN "orders" '
        'ON "orders"."user_id" = "users"."id"'
    )


def test_non_foreign_key_on_condition_and_parameter_order(models):
    User, Order, *_ = models
    statement = User.select(User.name, Order.total).left_join(
        Order, on=(Order.user_id == User.id) & (Order.total > 100)
    ).where(User.age > 18).to_sql()
    assert statement == Statement(
        'SELECT "users"."name", "orders"."total" FROM "users" LEFT JOIN "orders" '
        'ON ("orders"."user_id" = "users"."id" AND "orders"."total" > %s) '
        'WHERE "users"."age" > %s',
        (100, 18),
    )


def test_on_accepts_any_condition_and_validates_its_columns(models):
    User, Order, _, _, Sub = models
    query = User.select(User.name, Sub.email).join(Sub, on=User.email == Sub.email)
    assert query.to_sql().sql == (
        'SELECT "users"."name", "subscribers"."email" FROM "users" INNER JOIN "subscribers" '
        'ON "users"."email" = "subscribers"."email"'
    )
    with pytest.raises(QueryError, match="Unknown column"):
        User.select().join(Sub, on=User.email == Order.total)
    with pytest.raises(QueryError, match="aggregates"):
        User.select().join(Sub, on=func.count() > 1)


def test_alias_columns_are_cached_and_self_join_sql_is_exact(models):
    _, _, Employee, *_ = models
    Boss = alias(Employee, "boss")
    assert Boss.name is Boss.name and Boss.name.table == "boss"
    with pytest.raises(AttributeError):
        _ = Boss.missing
    statement = Employee.select(Employee.name, Boss.name.label("boss")).left_join(
        Boss, on=Employee.manager_id == Boss.id
    ).to_sql()
    assert statement == Statement(
        'SELECT "employees"."name", "boss"."name" AS "boss" FROM "employees" '
        'LEFT JOIN "employees" AS "boss" ON "employees"."manager_id" = "boss"."id"', ()
    )
    assert Employee.select(Employee.name, Boss.name.label("boss")).join(Boss).to_sql().sql.endswith(
        'INNER JOIN "employees" AS "boss" ON "employees"."manager_id" = "boss"."id"'
    )
    assert Employee.select(Employee.name, Boss.name.label("boss")).join(
        Boss, on=Boss.manager_id == Employee.id
    ).to_sql().sql.endswith(
        'INNER JOIN "employees" AS "boss" ON "boss"."manager_id" = "employees"."id"'
    )


def test_two_aliases_of_same_table_sql_is_exact(models):
    User, _, _, Message, _ = models
    Sender = alias(User, "sender")
    Receiver = alias(User, "receiver")
    statement = Message.select(
        Sender.name.label("sender"), Receiver.name.label("receiver"), Message.body
    ).join(Sender, on=Message.sender_id == Sender.id).join(
        Receiver, on=Message.receiver_id == Receiver.id
    ).to_sql()
    assert statement == Statement(
        'SELECT "sender"."name" AS "sender", "receiver"."name" AS "receiver", '
        '"messages"."body" FROM "messages" INNER JOIN "users" AS "sender" '
        'ON "messages"."sender_id" = "sender"."id" INNER JOIN "users" AS "receiver" '
        'ON "messages"."receiver_id" = "receiver"."id"', ()
    )


def test_column_comparisons_render_unqualified_or_qualified(models):
    User, Order, *_ = models
    condition = User.age > User.min_age
    assert condition.render() == ('"age" > "min_age"', ())
    assert condition.columns() == [("users", "age"), ("users", "min_age")]
    assert condition.has_aggregate is False
    assert User.select(User.id).where(condition).to_sql().sql == (
        'SELECT "id" FROM "users" WHERE "age" > "min_age"'
    )
    joined = User.select(User.id, Order.id.label("order_id")).join(
        Order, on=Order.user_id == User.id
    ).where(Order.total >= User.min_age).to_sql()
    assert joined == Statement(
        'SELECT "users"."id", "orders"."id" AS "order_id" FROM "users" INNER JOIN "orders" '
        'ON "orders"."user_id" = "users"."id" WHERE "orders"."total" >= "users"."min_age"', ()
    )


@pytest.mark.parametrize(
    ("operator", "expected"),
    [("=", "="), ("<>", "<>"), ("<", "<"), ("<=", "<="), (">", ">"), (">=", ">=")],
)
def test_all_column_comparison_operators(models, operator, expected):
    User, *_ = models
    condition = {
        "=": User.age.__eq__, "<>": User.age.__ne__, "<": User.age.__lt__,
        "<=": User.age.__le__, ">": User.age.__gt__, ">=": User.age.__ge__,
    }[operator](User.min_age)
    assert condition.render() == (f'"age" {expected} "min_age"', ())


def test_join_alias_validation_ambiguity_and_alias_aggregate(models):
    User, _, Employee, Message, _ = models
    with pytest.raises(QueryError, match="Invalid table alias"):
        alias(User, "not-valid")
    with pytest.raises(QueryError, match="already in this query"):
        User.select().join(alias(User, "users"))
    with pytest.raises(QueryError, match=r"use alias\(Employee"):
        Employee.select().join(Employee)
    Sender = alias(User, "sender")
    with pytest.raises(QueryError, match="on="):
        Message.select().join(Sender)
    Boss = alias(Employee, "boss")
    aggregate = Employee.select(Boss.name.label("boss"), func.count().label("staff")).join(
        Boss, on=Employee.manager_id == Boss.id
    ).group_by(Boss.name).to_sql()
    assert aggregate == Statement(
        'SELECT "boss"."name" AS "boss", COUNT(*) AS "staff" FROM "employees" '
        'INNER JOIN "employees" AS "boss" ON "employees"."manager_id" = "boss"."id" '
        'GROUP BY "boss"."name"', (),
    )


def test_auto_join_same_underlying_table_alias_is_ambiguous(models):
    User, _, _, Message, _ = models
    Sender = alias(User, "sender")
    Receiver = alias(User, "receiver")
    with pytest.raises(QueryError, match="on="):
        Message.select().join(Sender)
    with pytest.raises(QueryError, match="already in this query"):
        Message.select().join(Sender, on=Message.sender_id == Sender.id).join(
            alias(User, "sender"), on=Message.receiver_id == Receiver.id
        )
    with pytest.raises(QueryError, match="on="):
        Message.select().join(Sender, on=Message.sender_id == Sender.id).join(
            Receiver, on=Message.receiver_id == Receiver.id
        ).join(models[1])


def test_join_where_having_limit_parameter_order(models):
    User, _, _, _, Sub = models
    statement = User.select(User.age, func.count().label("n")).join(
        Sub, on=(User.email == Sub.email) & (Sub.id > 1)
    ).where(User.age > 18).group_by(User.age).having(func.count() > 2).limit(3).offset(4).to_sql()
    assert statement.params == (1, 18, 2, 3, 4)


def test_count_join_on_parameters_precede_where_parameters(models, monkeypatch):
    User, _, _, _, Sub = models
    calls = []
    monkeypatch.setattr(User, "execute", classmethod(
        lambda cls, sql, params=None: calls.append((sql, params)) or [(4,)]
    ))
    query = User.select().join(
        Sub, on=(User.email == Sub.email) & (Sub.id > 1)
    ).where(User.age > 18)
    assert query.count() == 4
    assert calls == [(
        'SELECT COUNT(*) FROM "users" INNER JOIN "subscribers" '
        'ON ("users"."email" = "subscribers"."email" AND "subscribers"."id" > %s) '
        'WHERE "users"."age" > %s',
        (1, 18),
    )]
