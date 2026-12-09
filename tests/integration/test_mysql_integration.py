from __future__ import annotations

import os
import unittest
from contextlib import closing
from uuid import uuid4

from sut import MySQLSettings, create_mysql_connection, create_mysql_store


@unittest.skipUnless(
    os.environ.get("RUN_MYSQL_INTEGRATION") == "1", "mysql integration disabled"
)
class MySQLIntegrationTests(unittest.TestCase):
    def test_mysql_store_round_trips_pending_rows(self) -> None:
        try:
            settings = MySQLSettings.from_env()
            store = create_mysql_store(settings)
        except RuntimeError as exc:
            self.skipTest(str(exc))

        self.assertTrue(store.available)
        self.assertEqual(store.snapshot()["pending_rows"], 0)
        request_id = uuid4()
        table_name = f"mysql_integration_{request_id}"
        try:
            store.write(
                table_name,
                request_id,
                {"source": "mysql integration"},
                pending=True,
            )
            rows = store.rows(table_name)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].table_name, table_name)
            self.assertEqual(rows[0].request_id, request_id)
            self.assertEqual(rows[0].payload, {"source": "mysql integration"})
            self.assertEqual(store.flush(), 1)
        finally:
            with closing(create_mysql_connection(settings)) as connection:
                with closing(connection.cursor()) as cursor:
                    cursor.execute(
                        "DELETE FROM event_rows WHERE request_id = %s",
                        (str(request_id),),
                    )
                connection.commit()


if __name__ == "__main__":
    unittest.main()
