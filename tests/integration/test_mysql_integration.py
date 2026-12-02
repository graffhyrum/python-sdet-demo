from __future__ import annotations

import os
import unittest

from sut import MySQLSettings, create_mysql_store


@unittest.skipUnless(
    os.environ.get("RUN_MYSQL_INTEGRATION") == "1", "mysql integration disabled"
)
class MySQLIntegrationTests(unittest.TestCase):
    def test_create_mysql_store(self) -> None:
        try:
            settings = MySQLSettings.from_env()
            store = create_mysql_store(settings)
        except RuntimeError as exc:
            self.skipTest(str(exc))

        self.assertTrue(store.available)
        self.assertEqual(store.snapshot()["pending_rows"], 0)


if __name__ == "__main__":
    unittest.main()
