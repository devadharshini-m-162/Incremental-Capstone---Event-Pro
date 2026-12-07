from configparser import ConfigParser
from pathlib import Path


class PropertyUtil:
    @staticmethod
    def _odbc_value(value: str) -> str:
        return "{" + value.replace("}", "}}") + "}"

    @staticmethod
    def get_property_string(config_path: str | Path | None = None) -> str:
        path = (
            Path(config_path)
            if config_path is not None
            else Path(__file__).resolve().parents[1] / "config.ini"
        )
        if not path.is_file():
            raise FileNotFoundError(
                f"Database settings file was not found: {path}. "
                "Create config.ini from config.ini.example."
            )

        parser = ConfigParser(interpolation=None)
        parser.read(path, encoding="utf-8")
        if not parser.has_section("database"):
            raise ValueError("Database settings file must contain a [database] section.")

        settings = parser["database"]
        required = ("hostname", "database", "username", "password", "port", "driver")
        missing = [key for key in required if not settings.get(key, "").strip()]
        if missing:
            raise ValueError(
                "Missing required database settings: " + ", ".join(missing)
            )
        if settings["password"] == "REPLACE_WITH_YOUR_SA_PASSWORD":
            raise ValueError("Set the SQL Server password in the ignored config.ini file.")

        try:
            port = int(settings["port"])
        except ValueError as error:
            raise ValueError("Database port must be an integer between 1 and 65535.") from error
        if not 1 <= port <= 65535:
            raise ValueError("Database port must be an integer between 1 and 65535.")

        hostname = settings["hostname"].strip()
        if any(character in hostname for character in ";{}"):
            raise ValueError("Database hostname cannot contain ODBC delimiters.")
        database = PropertyUtil._odbc_value(settings["database"].strip())
        username = PropertyUtil._odbc_value(settings["username"].strip())
        password = PropertyUtil._odbc_value(settings["password"])
        driver = PropertyUtil._odbc_value(settings["driver"].strip())
        trust_certificate = settings.getboolean(
            "trust_server_certificate", fallback=False
        )

        connection_parts = [
            f"DRIVER={driver}",
            f"SERVER={hostname},{port}",
            f"DATABASE={database}",
            f"UID={username}",
            f"PWD={password}",
            "Encrypt=yes",
            f"TrustServerCertificate={'yes' if trust_certificate else 'no'}",
        ]
        return ";".join(connection_parts)