"""Aggregate expressions and aggregate predicate conditions."""

from pyzzel.errors import QueryError
from pyzzel.sql.builder import quote_ident
from pyzzel.sql.conditions import Condition, OrderBy


class Aggregate:
    __slots__ = ("function", "column", "distinct", "alias")

    def __init__(self, function, column=None, distinct=False, alias=None):
        if function not in {"COUNT", "SUM", "AVG", "MIN", "MAX"}:
            raise ValueError(f"Unsupported aggregate function: {function!r}")
        from pyzzel.core.column import Column

        if column is not None and not isinstance(column, Column):
            raise TypeError("Aggregate columns must be Column instances")
        if function == "COUNT" and column is None and distinct:
            raise QueryError("count(*) cannot use distinct=True")
        self.function = function
        self.column = column
        self.distinct = distinct
        self.alias = alias

    @property
    def name(self):
        if self.alias is not None:
            return self.alias
        if self.function == "COUNT" and self.column is None:
            return "count"
        prefix = self.function.lower()
        if self.function == "COUNT" and self.distinct:
            prefix += "_distinct"
        return f"{prefix}_{self.column.name}"

    def label(self, alias):
        try:
            quote_ident(alias)
        except ValueError as error:
            raise QueryError(f"Invalid column label: {error}") from error
        return Aggregate(self.function, self.column, self.distinct, alias)

    def render(self, qualify=False):
        if self.column is None:
            argument = "*"
        else:
            from pyzzel.sql.conditions import _quote

            argument = _quote(self.column.name, self.column.table, qualify)
        if self.distinct:
            argument = f"DISTINCT {argument}"
        return f'{self.function}({argument}) AS {quote_ident(self.name)}'

    def expression(self, qualify=False):
        rendered = self.render(qualify)
        return rendered.rsplit(" AS ", 1)[0]

    def asc(self):
        return OrderBy(self, "ASC")

    def desc(self):
        return OrderBy(self, "DESC")

    def _compare(self, operator, value):
        return AggregateComparison(self, operator, value)

    def __eq__(self, value):
        return self._compare("=", value)

    def __ne__(self, value):
        return self._compare("<>", value)

    def __lt__(self, value):
        return self._compare("<", value)

    def __le__(self, value):
        return self._compare("<=", value)

    def __gt__(self, value):
        return self._compare(">", value)

    def __ge__(self, value):
        return self._compare(">=", value)

    def __hash__(self):
        return object.__hash__(self)


class AggregateComparison(Condition):
    __slots__ = ("aggregate", "operator", "value")
    _operators = {"=", "<>", "<", "<=", ">", ">="}

    def __init__(self, aggregate, operator, value):
        if operator not in self._operators:
            raise ValueError(f"Unsupported comparison operator: {operator!r}")
        self.aggregate = aggregate
        self.operator = operator
        self.value = value

    @property
    def has_aggregate(self):
        return True

    def render(self, qualify=False):
        return f"{self.aggregate.expression(qualify)} {self.operator} %s", (self.value,)

    def columns(self):
        column = self.aggregate.column
        return [] if column is None else [(column.table, column.name)]


class _Functions:
    def count(self, column=None, *, distinct=False):
        return Aggregate("COUNT", column, distinct)

    def sum(self, column):
        return Aggregate("SUM", column)

    def avg(self, column):
        return Aggregate("AVG", column)

    def min(self, column):
        return Aggregate("MIN", column)

    def max(self, column):
        return Aggregate("MAX", column)


func = _Functions()
