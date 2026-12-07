from contextlib import contextmanager
from typing import Any, Iterator

from exception.domain_errors import DatabaseOperationError
from util.db_connection import DBConnection


class DatabaseContext:
    def __init__(self, connection: Any | None = None) -> None:
        self.connection = connection if connection is not None else DBConnection.get_connection()

    @contextmanager
    def _managed_cursor(self) -> Iterator[Any]:
        cursor: Any | None = None
        try:
            cursor = self.connection.cursor()
            yield cursor
        except BaseException as error:
            self.connection.rollback()
            if error.__class__.__module__.startswith("pyodbc"):
                raise DatabaseOperationError(
                    "A SQL Server operation failed. Check the database connection and data."
                ) from error
            raise
        else:
            self.connection.commit()
        finally:
            if cursor is not None:
                cursor.close()

    @contextmanager
    def cursor(self) -> Iterator[Any]:
        with self._managed_cursor() as cursor:
            yield cursor

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        with self._managed_cursor() as cursor:
            yield cursor
