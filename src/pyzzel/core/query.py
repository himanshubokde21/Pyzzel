"""Immutable model queries and result conversion."""

from collections import namedtuple

from pyzzel.core.column import Column, Labeled
from pyzzel.sql.aggregates import Aggregate
from pyzzel.errors import QueryError, TooManyRowsError
from pyzzel.sql import (
    ColumnRef, Condition, Join, OrderBy, and_, count as build_count,
    quote_ident, select as build_select,
)


_row_types = {}
_UNSET = object()


def _validate_condition_columns(models, conditions, main_model=None):
    if not isinstance(models, (tuple, list)):
        models = (models,)
    by_table = {_model_name(model): _underlying_model(model) for model in models}
    main_table = _model_name(main_model if main_model is not None else models[0])
    for condition in conditions:
        for table, name in condition.columns():
            table = table or main_table
            model = by_table.get(table)
            if model is None:
                from pyzzel import Base

                joined_model = Base._registry.get(table)
                label = joined_model.__name__ if joined_model is not None else table
                raise QueryError(
                    f"Unknown column {table}.{name} in this query; Join {label} first"
                )
            if name not in model._all_columns:
                raise QueryError(f"Unknown column {table}.{name} for {model.__name__}")


def _underlying_model(model):
    return model._alias_model if isinstance(model, _ModelAlias) else model


def _model_name(model):
    return model._alias_name if isinstance(model, _ModelAlias) else model.__tablename__


def _column_for(model, name):
    return getattr(model, name) if isinstance(model, _ModelAlias) else model._all_columns[name]


def _owns_column(model, column):
    if isinstance(model, _ModelAlias):
        return model._column_cache.get(column.name) is column
    return model._all_columns.get(column.name) is column


class _ModelAlias:
    __slots__ = ("_alias_model", "_alias_name", "_column_cache")

    def __init__(self, model, name):
        object.__setattr__(self, "_alias_model", model)
        object.__setattr__(self, "_alias_name", name)
        object.__setattr__(self, "_column_cache", {})

    def __getattr__(self, name):
        if name not in self._alias_model._all_columns:
            raise AttributeError(name)
        column = self._column_cache.get(name)
        if column is None:
            column = self._alias_model._all_columns[name]._clone()
            column.table = self._alias_name
            self._column_cache[name] = column
        return column


def alias(model, name):
    """Create a validated table alias for a model used in a join."""
    from pyzzel import Base

    if not isinstance(model, type) or not issubclass(model, Base):
        raise QueryError("alias() needs a registered model class")
    if Base._registry.get(getattr(model, "__tablename__", None)) is not model:
        raise QueryError("alias() needs a registered model class")
    try:
        quote_ident(name)
    except ValueError as error:
        raise QueryError(f"Invalid table alias: {error}") from error
    return _ModelAlias(model, name)


def _row_type(names):
    row_type = _row_types.get(names)
    if row_type is None:
        row_type = namedtuple("Row", names)
        _row_types[names] = row_type
    return row_type


class Query:
    """Immutable query for one model."""

    __slots__ = (
        "model", "selected", "condition", "ordering", "_limit", "_offset",
        "_unlimited", "relations", "models", "joins", "_distinct",
        "grouping", "having_condition", "_model_map",
    )

    def __init__(
        self, model, selected=(), condition=None, ordering=(), limit=None,
        offset=None, unlimited=False, relations=(), models=None, joins=(), distinct=False,
        grouping=(), having=None,
    ):
        object.__setattr__(self, "model", model)
        object.__setattr__(self, "selected", tuple(selected))
        object.__setattr__(self, "condition", condition)
        object.__setattr__(self, "ordering", tuple(ordering))
        object.__setattr__(self, "_limit", limit)
        object.__setattr__(self, "_offset", offset)
        object.__setattr__(self, "_unlimited", unlimited)
        object.__setattr__(self, "relations", tuple(relations))
        object.__setattr__(self, "models", tuple(models or (model,)))
        object.__setattr__(self, "joins", tuple(joins))
        object.__setattr__(self, "_distinct", distinct)
        object.__setattr__(self, "grouping", tuple(grouping))
        object.__setattr__(self, "having_condition", having)
        object.__setattr__(self, "_model_map", {
            _model_name(reference): _underlying_model(reference)
            for reference in (models or (model,))
        })

    def __setattr__(self, name, value):
        raise AttributeError("Query objects are immutable")

    def _new(
        self, *, condition=_UNSET, ordering=_UNSET, limit=_UNSET, offset=_UNSET,
        unlimited=_UNSET, relations=_UNSET, models=_UNSET, joins=_UNSET,
        distinct=_UNSET,
        grouping=_UNSET, having_condition=_UNSET,
    ):
        return Query(
            self.model,
            self.selected,
            self.condition if condition is _UNSET else condition,
            self.ordering if ordering is _UNSET else ordering,
            self._limit if limit is _UNSET else limit,
            self._offset if offset is _UNSET else offset,
            self._unlimited if unlimited is _UNSET else unlimited,
            self.relations if relations is _UNSET else relations,
            self.models if models is _UNSET else models,
            self.joins if joins is _UNSET else joins,
            self._distinct if distinct is _UNSET else distinct,
            self.grouping if grouping is _UNSET else grouping,
            self.having_condition if having_condition is _UNSET else having_condition,
        )

    def with_(self, **relations):
        """Return a query that loads explicitly named one-level relations."""
        from pyzzel import Base

        if (
            self.grouping
            or any(isinstance(item, Aggregate) for item in self.selected)
            or (self.having_condition is not None and self.having_condition.has_aggregate)
        ):
            raise QueryError("with_() cannot be combined with group_by() or aggregates")

        if self.joins:
            raise QueryError("with_() cannot be combined with joins")

        selected_names = set()
        for item in self.selected:
            if isinstance(item, Labeled):
                selected_names.update((item.column.name, item.alias))
            else:
                selected_names.add(item.name)
        if not selected_names:
            selected_names = set(self.model._columns)
        additions = []
        existing_names = {name for name, *_ in self.relations}
        for name, column in relations.items():
            if not isinstance(column, Column) or column.foreign_key is None:
                raise QueryError(f"Relation {name!r} must be a foreign-key Column")
            if name in selected_names or name in existing_names:
                raise QueryError(f"Relation name {name!r} conflicts with a selected column or relation")
            owner = Base._registry.get(column.table)
            if owner is None or owner._all_columns.get(column.name) is not column:
                raise QueryError(f"Could not find exactly one model owning column {column.name!r}")
            parent_table, parent_name = column.foreign_key.split(".")
            parent = Base._registry.get(parent_table)
            if parent is None:
                raise QueryError(f"Foreign-key parent table {parent_table!r} is not registered")
            if parent_name not in parent._columns:
                raise QueryError(f"Foreign-key column {parent_table}.{parent_name} is not registered")
            if self.model is owner and self.model is parent:
                raise QueryError("self-referencing relations are not supported by with_ yet")
            if self.model is owner:
                direction = "many"
                key_column = column
            elif self.model is parent:
                direction = "one"
                key_column = parent._columns[parent_name]
            else:
                raise QueryError(f"{column.name} does not link {self.model.__name__} to another model")
            if key_column.name not in selected_names:
                raise QueryError(f"Add {key_column.name!r} to select() to load relation {name!r}")
            additions.append((name, column, owner, parent, direction, parent._columns[parent_name]))
            existing_names.add(name)
        return self._new(relations=self.relations + tuple(additions))

    def join(self, model, on=None):
        return self._join(model, "INNER", on)

    def left_join(self, model, on=None):
        return self._join(model, "LEFT", on)

    def right_join(self, model, on=None):
        return self._join(model, "RIGHT", on)

    def full_join(self, model, on=None):
        return self._join(model, "FULL", on)

    def _join(self, model, kind, on):
        from pyzzel import Base

        target = _underlying_model(model) if isinstance(model, _ModelAlias) else model
        if not isinstance(target, type) or not issubclass(target, Base):
            raise QueryError("join() needs a registered model class")
        if Base._registry.get(getattr(target, "__tablename__", None)) is not target:
            raise QueryError("join() needs a registered model class")
        if self.relations:
            raise QueryError("joins cannot be combined with with_()")
        target_name = _model_name(model)
        existing_names = {_model_name(item) for item in self.models}
        if not isinstance(model, _ModelAlias) and any(
            _underlying_model(item) is target for item in self.models
        ):
            raise QueryError(
                f"Model {target.__name__} is already in this query; use alias({target.__name__}, \"name\")"
            )
        if target_name in existing_names:
            raise QueryError(f"Table or alias {target_name!r} is already in this query")

        candidates = []
        automatic_candidates = []
        for column in target._columns.values():
            if column.foreign_key:
                parent_table, parent_column = column.foreign_key.split(".")
                for existing in self.models:
                    if parent_table == _underlying_model(existing).__tablename__:
                        candidate = (
                            _column_for(model, column.name), target_name, column.name,
                            _model_name(existing), parent_column,
                        )
                        candidates.append(candidate)
                        if parent_table != target.__tablename__:
                            automatic_candidates.append(candidate)
        for existing in self.models:
            existing_model = _underlying_model(existing)
            for column in existing_model._columns.values():
                if column.foreign_key:
                    parent_table, parent_column = column.foreign_key.split(".")
                    if parent_table == target.__tablename__:
                        candidate = (
                            _column_for(existing, column.name), _model_name(existing),
                            column.name, target_name, parent_column,
                        )
                        candidates.append(candidate)
                        automatic_candidates.append(candidate)

        condition = None
        if on is not None:
            if isinstance(on, Column):
                candidate = next((item for item in candidates if item[0] is on), None)
                if on.foreign_key is None or candidate is None:
                    raise QueryError("on= must be a foreign-key column linking the joined model to this query")
                candidates = [candidate]
            elif isinstance(on, Condition):
                if on.has_aggregate:
                    raise QueryError("JOIN ON conditions cannot contain aggregates")
                _validate_condition_columns(self.models + (model,), (on,), self.model)
                condition = on
                candidates = []
            else:
                raise QueryError("on= must be a foreign-key Column or a non-aggregate Condition")
        else:
            candidates = automatic_candidates
        if on is None and not candidates:
            existing_names = ", ".join(_underlying_model(item).__name__ for item in self.models)
            raise QueryError(f"no foreign key links {existing_names} and {target.__name__}")
        elif on is None and len(candidates) > 1:
            raise QueryError(f"Several foreign keys link this query and {target.__name__}; pass on=")

        if candidates:
            _, left_table, left_column, right_table, right_column = candidates[0]
        else:
            left_table = left_column = right_table = right_column = None
        join = Join(kind, target.__tablename__, left_table, left_column, right_table,
                    right_column, target_name if isinstance(model, _ModelAlias) else None, condition)
        return self._new(models=self.models + (model,), joins=self.joins + (join,))

    def distinct(self):
        return self._new(distinct=True)

    def where(self, *conditions):
        if not conditions or any(not isinstance(condition, Condition) for condition in conditions):
            raise TypeError("where() needs conditions such as User.age > 18")
        combined = and_(*conditions)
        if combined.has_aggregate:
            raise QueryError("use having() for aggregates")
        if self.condition is not None:
            combined = self.condition & combined
        return self._new(condition=combined)

    def group_by(self, *columns):
        if not columns or any(not isinstance(column, Column) for column in columns):
            raise TypeError("group_by() needs one or more Columns")
        return self._new(grouping=self.grouping + tuple(columns))

    def having(self, *conditions):
        if not conditions or any(not isinstance(condition, Condition) for condition in conditions):
            raise TypeError("having() needs conditions")
        combined = and_(*conditions)
        if self.having_condition is not None:
            combined = self.having_condition & combined
        return self._new(having_condition=combined)

    def order_by(self, *items):
        additions = []
        for item in items:
            if isinstance(item, Column):
                name = item.name
                order_item = OrderBy(name, "ASC", item.table)
            elif isinstance(item, OrderBy):
                name = item.column
                order_item = item
            else:
                raise TypeError("order_by() needs Columns or OrderBy values")
            additions.append(order_item)
        return self._new(ordering=self.ordering + tuple(additions))

    def limit(self, value):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise QueryError("limit() needs an int greater than or equal to 0")
        return self._new(limit=value)

    def offset(self, value):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise QueryError("offset() needs an int greater than or equal to 0")
        return self._new(offset=value)

    def _validated_parts(self):
        from pyzzel import Base

        by_table = self._model_map
        refs_by_table = {_model_name(model): model for model in self.models}
        if not self.selected and self.grouping:
            raise QueryError("select() must specify columns when using group_by() or aggregates")
        entries = []
        if self.selected:
            for selected in self.selected:
                if isinstance(selected, Aggregate):
                    column, alias = selected, selected.name
                elif isinstance(selected, Labeled):
                    column, alias = selected
                else:
                    column, alias = selected, None
                if isinstance(column, Aggregate):
                    if column.column is not None:
                        model = by_table.get(column.column.table)
                        if model is None or not _owns_column(refs_by_table[column.column.table], column.column):
                            _validate_condition_columns(self.models,
                                (column.column.is_not_null(),), self.model)
                        if model is not None and not _owns_column(refs_by_table[column.column.table], column.column):
                            raise QueryError(
                                f"Column {column.column.table}.{column.column.name} does not belong to {model.__name__}"
                            )
                    entries.append((column, alias))
                    continue
                if not isinstance(column, Column):
                    raise QueryError("select() accepts Columns, labeled Columns, or aggregates")
                table = column.table
                model = by_table.get(table)
                if model is None:
                    owner = Base._registry.get(table)
                    label = owner.__name__ if owner is not None else str(table)
                    raise QueryError(
                        f"Unknown column {table}.{column.name} in this query; Join {label} first"
                    )
                if not _owns_column(refs_by_table[table], column):
                    raise QueryError(f"Column {table}.{column.name} does not belong to {model.__name__}")
                entries.append((column, alias))
        else:
            entries = [(column, None) for column in self.model._columns.values()]

        names = tuple(alias or column.name for column, alias in entries)
        if len(set(names)) != len(names):
            raise QueryError("A selected result field appears more than once; use .label(\"...\")")

        if self.condition is not None:
            _validate_condition_columns(self.models, (self.condition,), self.model)
        if self.having_condition is not None:
            _validate_condition_columns(self.models, (self.having_condition,), self.model)
        group_keys = set()
        for column in self.grouping:
            table = column.table
            model = by_table.get(table)
            if model is None or not _owns_column(refs_by_table.get(table), column):
                _validate_condition_columns(self.models, (column.is_not_null(),), self.model)
            group_keys.add((table, column.name))
        aggregate_query = (
            bool(self.grouping)
            or any(isinstance(column, Aggregate) for column, _ in entries)
            or (self.having_condition is not None and self.having_condition.has_aggregate)
        )
        if aggregate_query:
            if not self.selected:
                raise QueryError("select() must specify columns when using group_by() or aggregates")
            for column, _ in entries:
                if isinstance(column, Column) and (column.table, column.name) not in group_keys:
                    raise QueryError(
                        f"column {column.table}.{column.name} must appear in group_by() or be used in an aggregate"
                    )
        for item in self.ordering:
            if isinstance(item.column, Aggregate):
                aggregate = item.column
                if aggregate.column is not None:
                    model = by_table.get(aggregate.column.table)
                    if model is None or not _owns_column(refs_by_table[aggregate.column.table], aggregate.column):
                        _validate_condition_columns(self.models,
                            (aggregate.column.is_not_null(),), self.model)
                    if model is not None and not _owns_column(refs_by_table[aggregate.column.table], aggregate.column):
                        raise QueryError(
                            f"Column {aggregate.column.table}.{aggregate.column.name} does not belong to {model.__name__}"
                        )
                continue
            table = item.table or self.model.__tablename__
            target = by_table.get(table)
            if target is None or item.column not in target._all_columns:
                from pyzzel import Base

                joined = Base._registry.get(table)
                label = joined.__name__ if joined is not None else table
                raise QueryError(
                    f"Unknown column {table}.{item.column} in this query; Join {label} first"
                )
            if aggregate_query and (table, item.column) not in group_keys:
                raise QueryError(f"ORDER BY column {table}.{item.column} must be grouped or aggregated")
        refs = [column if isinstance(column, Aggregate) else ColumnRef(column.table, column.name, alias)
                for column, alias in entries]
        return refs, names, entries

    def to_sql(self):
        """Build the full query statement, including any joins."""
        refs, _, _ = self._validated_parts()
        return build_select(
            self.model.__tablename__,
            refs,
            where=self.condition,
            order_by=self.ordering,
            limit=self._limit,
            offset=self._offset,
            joins=self.joins,
            distinct=self._distinct,
            group_by=[ColumnRef(column.table, column.name) for column in self.grouping],
            having=self.having_condition,
        )

    def all(self):
        ".all() adds LIMIT max_rows + 1 at run time only to detect an overflow."
        statement = self.to_sql()
        max_rows = self.model.max_rows
        guarded = self._limit is None and not self._unlimited and max_rows is not None
        if guarded:
            refs, _, _ = self._validated_parts()
            statement = build_select(
                self.model.__tablename__,
                refs,
                where=self.condition,
                order_by=self.ordering,
                limit=max_rows + 1,
                offset=self._offset,
                joins=self.joins,
                distinct=self._distinct,
                group_by=[ColumnRef(column.table, column.name) for column in self.grouping],
                having=self.having_condition,
            )
        rows = self.model.execute(statement.sql, statement.params)
        if guarded and len(rows) > max_rows:
            raise TooManyRowsError(
                f"Query returned more than {max_rows} rows. Add limit(), page with offset(), or call unlimited()."
            )
        _, names, entries = self._validated_parts()
        if not self.relations:
            row_type = _row_type(names)
            return [row_type(*row) for row in rows]

        related_by_name = {}
        for name, fk_column, owner, parent, direction, parent_column in self.relations:
            if direction == "one":
                key_index = next(index for index, (column, _) in enumerate(entries)
                                 if column is parent_column)
                keys = list(dict.fromkeys(row[key_index] for row in rows if row[key_index] is not None))
                grouped = {}
                if keys:
                    children = owner.select().where(fk_column.in_(keys)).order_by(
                        owner._all_columns[owner._pk_name]
                    ).all()
                    for child in children:
                        grouped.setdefault(getattr(child, fk_column.name), []).append(child)
                related_by_name[name] = [
                    grouped.get(row[key_index], []) if row[key_index] is not None else []
                    for row in rows
                ]
            else:
                key_index = next(index for index, (column, _) in enumerate(entries)
                                 if column is fk_column)
                keys = list(dict.fromkeys(row[key_index] for row in rows if row[key_index] is not None))
                matched = {}
                if keys:
                    parents = parent.select().where(parent_column.in_(keys)).all()
                    matched = {getattr(row, parent_column.name): row for row in parents}
                related_by_name[name] = [
                    matched.get(row[key_index]) if row[key_index] is not None else None
                    for row in rows
                ]
        row_type = _row_type((*names, *(relation[0] for relation in self.relations)))
        return [
            row_type(*row, *(related_by_name[relation[0]][index] for relation in self.relations))
            for index, row in enumerate(rows)
        ]

    def unlimited(self):
        """Return a query without the automatic row guard."""
        return self._new(unlimited=True)

    def first(self):
        rows = self.limit(1).all()
        return rows[0] if rows else None

    def count(self):
        if (
            self.grouping
            or any(isinstance(item, Aggregate) for item in self.selected)
            or (self.having_condition is not None and self.having_condition.has_aggregate)
        ):
            raise QueryError("count() cannot be combined with group_by() or aggregates")
        if self._distinct:
            raise QueryError("count() with distinct() is not supported yet")
        self._validated_parts()
        statement = build_count(self.model.__tablename__, self.condition, joins=self.joins)
        rows = self.model.execute(statement.sql, statement.params)
        return rows[0][0]

    def __iter__(self):
        return iter(self.all())

    def __repr__(self):
        return f"Query({self.to_sql().sql!r})"
