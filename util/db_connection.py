from threading import RLock
from typing import Any, ClassVar

from util.property_util import PropertyUtil


class DBConnection:
    connection: ClassVar[Any | None] = None
    _connection_lock: ClassVar[RLock] = RLock()

    @classmethod
    def get_connection(cls) -> Any:
        if cls.connection is not None:
            return cls.connection

        with cls._connection_lock:
            if cls.connection is not None:
                return cls.connection

            try:
                import pyodbc
            except ImportError as error:
                raise RuntimeError(
                    "pyodbc is required to connect to SQL Server; install project requirements."
                ) from error

            connection_string = PropertyUtil.get_property_string()
            cls.connection = pyodbc.connect(connection_string)
            return cls.connection

    @classmethod
    def close_connection(cls) -> None:
        """Close and clear the cached connection when the application exits."""
        with cls._connection_lock:
            connection = cls.connection
            cls.connection = None
            if connection is not None:
                connection.close()
