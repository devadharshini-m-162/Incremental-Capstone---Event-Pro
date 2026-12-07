"""Opt-in smoke test for the real SQL Server implementation.

Set EVENTPRO_RUN_SQL_INTEGRATION=1 only after creating and seeding EventProDB.
The test creates one uniquely named venue and deletes it in cleanup.
"""

import os
import unittest
from uuid import uuid4

from dao.database_services import VenueService
from entity.venue import Venue
from util.database_context import DatabaseContext
from util.db_connection import DBConnection


@unittest.skipUnless(
    os.getenv("EVENTPRO_RUN_SQL_INTEGRATION") == "1",
    "Set EVENTPRO_RUN_SQL_INTEGRATION=1 to run against the configured SQL Server.",
)
class SqlServerIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        DBConnection.close_connection()
        self.services = VenueService(DatabaseContext())
        self.venue_id: int | None = None

    def tearDown(self) -> None:
        if self.venue_id is not None:
            self.services.delete_venue(self.venue_id)
        DBConnection.close_connection()

    def test_venue_crud_uses_sql_server(self) -> None:
        name = f"Integration Venue {uuid4().hex[:12]}"
        venue = self.services.add_venue(Venue(venue_name=name, city="Test City", capacity=50))
        self.venue_id = venue.venue_id

        loaded = self.services.get_venue_by_id(self.venue_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.venue_name, name)

        venue.venue_name = f"{name} Updated"
        self.assertTrue(self.services.update_venue(venue))
        self.assertEqual(
            self.services.get_venue_by_id(self.venue_id).venue_name,
            venue.venue_name,
        )
        self.assertTrue(self.services.delete_venue(self.venue_id))
        self.venue_id = None
        self.assertIsNone(self.services.get_venue_by_id(venue.venue_id))
