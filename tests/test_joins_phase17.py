import os

import pytest

from pyzzel import Base, Column, Integer, String, alias, func
from pyzzel.errors import TooManyRowsError


pytestmark = pytest.mark.skipif(
    not os.environ.get("PYZZEL_TEST_DATABASE_URL"),
    reason="Set PYZZEL_TEST_DATABASE_URL to a dedicated disposable PostgreSQL test database.",
)


@pytest.fixture
def models(database, prepare_test_table):
    names = (
        "pyzzel_test_join_users", "pyzzel_test_join_orders", "pyzzel_test_join_employees",
        "pyzzel_test_join_messages", "pyzzel_test_join_subscribers", "pyzzel_test_join_roles",
        "pyzzel_test_join_user_roles",
    )
    for name in names:
        prepare_test_table(name)

    class User(Base):
        __tablename__ = names[0]
        id = Column(Integer, primary_key=True)
        name = Column(String, nullable=False)
        age = Column(Integer)
        email = Column(String)
        min_age = Column(Integer)

    class Order(Base):
        __tablename__ = names[1]
        id = Column(Integer, primary_key=True)
        user_id = Column(Integer, foreign_key=f"{names[0]}.id")
        total = Column(Integer)

    class Employee(Base):
        __tablename__ = names[2]
        id = Column(Integer, primary_key=True)
        name = Column(String, nullable=False)
        manager_id = Column(Integer, foreign_key=f"{names[2]}.id")

    class Message(Base):
        __tablename__ = names[3]
        id = Column(Integer, primary_key=True)
        sender_id = Column(Integer, foreign_key=f"{names[0]}.id")
        receiver_id = Column(Integer, foreign_key=f"{names[0]}.id")
        body = Column(String)

    class Subscriber(Base):
        __tablename__ = names[4]
        id = Column(Integer, primary_key=True)
        email = Column(String)

    class Role(Base):
        __tablename__ = names[5]
        id = Column(Integer, primary_key=True)
        name = Column(String, nullable=False)

    class UserRole(Base):
        __tablename__ = names[6]
        id = Column(Integer, primary_key=True)
        user_id = Column(Integer, foreign_key=f"{names[0]}.id")
        role_id = Column(Integer, foreign_key=f"{names[5]}.id")

    Base.create_tables()
    return User, Order, Employee, Message, Subscriber, Role, UserRole


def test_right_and_full_join_preserve_unmatched_rows(models):
    User, Order, *_ = models
    User.create(name="unmatched user")
    Order.create(user_id=None, total=50)

    right = User.select(User.name, Order.total).right_join(Order).all()
    assert [(row.name, row.total) for row in right] == [(None, 50)]
    full = User.select(User.name, Order.total).full_join(Order).all()
    assert {(row.name, row.total) for row in full} == {("unmatched user", None), (None, 50)}


def test_on_column_comparison_and_extra_predicate_preserve_left_rows(models):
    User, Order, *_ = models
    matching = User.create(name="matching", age=50)
    User.create(name="preserved", age=30)
    Order.create(user_id=matching.id, total=50)
    Order.create(user_id=None, total=5)

    compared = User.select(User.name, Order.total).join(
        Order, on=Order.total == User.age
    ).all()
    assert [(row.name, row.total) for row in compared] == [("matching", 50)]

    on_filter = User.select(User.name, Order.total).left_join(
        Order, on=(Order.user_id == User.id) & (Order.total > 100)
    ).order_by(User.name).all()
    where_filter = User.select(User.name, Order.total).left_join(Order).where(
        Order.total > 100
    ).all()
    assert [(row.name, row.total) for row in on_filter] == [("matching", None), ("preserved", None)]
    assert where_filter == []


def test_self_join_and_two_aliases_of_one_table(models):
    User, _, Employee, Message, *_ = models
    boss = Employee.create(name="boss")
    Employee.create(name="worker", manager_id=boss.id)
    Boss = alias(Employee, "boss_alias")
    worker = Employee.select(Employee.name, Boss.name.label("boss")).left_join(
        Boss, on=Employee.manager_id == Boss.id
    ).where(Employee.name == "worker").first()
    assert (worker.name, worker.boss) == ("worker", "boss")

    sender = User.create(name="sender")
    receiver = User.create(name="receiver")
    Message.create(sender_id=sender.id, receiver_id=receiver.id, body="hello")
    Sender = alias(User, "sender")
    Receiver = alias(User, "receiver")
    message = Message.select(
        Sender.name.label("sender"), Receiver.name.label("receiver"), Message.body
    ).join(Sender, on=Message.sender_id == Sender.id).join(
        Receiver, on=Message.receiver_id == Receiver.id
    ).first()
    assert (message.sender, message.receiver, message.body) == ("sender", "receiver", "hello")
    assert Message.select().join(Sender, on=Message.sender_id == Sender.id).join(
        Receiver, on=Message.receiver_id == Receiver.id
    ).count() == 1


def test_alias_filter_order_group_count_row_guard_and_transaction(models):
    _, _, Employee, _, _, _, _ = models
    boss = Employee.create(name="boss")
    Employee.create(name="a", manager_id=boss.id)
    Employee.create(name="b", manager_id=boss.id)
    Boss = alias(Employee, "boss")

    with Base.transaction():
        grouped = Employee.select(Boss.name.label("boss"), func.count().label("staff")).join(
            Boss, on=Employee.manager_id == Boss.id
        ).where(Boss.name == "boss").group_by(Boss.name).order_by(Boss.name).all()
        assert [(row.boss, row.staff) for row in grouped] == [("boss", 2)]

    previous_max = Employee.max_rows
    try:
        Employee.max_rows = 1
        with pytest.raises(TooManyRowsError):
            Employee.select(Employee.name, Boss.name.label("boss")).join(
                Boss, on=Employee.manager_id == Boss.id
            ).all()
    finally:
        Employee.max_rows = previous_max


def test_many_to_many_through_link_model(models):
    User, _, _, _, _, Role, UserRole = models
    user = User.create(name="member")
    first = Role.create(name="reader")
    second = Role.create(name="writer")
    UserRole.create(user_id=user.id, role_id=first.id)
    UserRole.create(user_id=user.id, role_id=second.id)
    rows = User.select(User.name, Role.name.label("role")).join(UserRole).join(Role).order_by(
        Role.name
    ).all()
    assert [(row.name, row.role) for row in rows] == [("member", "reader"), ("member", "writer")]
