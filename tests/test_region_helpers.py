# SPDX-FileCopyrightText: none
#
# SPDX-License-Identifier: CC0-1.0

import sys
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from metadata import HttpSource  # noqa: E402
import region_helpers  # noqa: E402


class DataGovGrLatestResourceTest(unittest.TestCase):
    def test_ignores_downloadall_resources_with_last_modified(self):
        source = HttpSource({
            "name": "test",
            "type": "http",
            "url": "https://data.gov.gr/api/3/action/package_show?id=test",
        })
        response = unittest.mock.Mock()
        response.json.return_value = {
            "result": {
                "resources": [
                    {
                        "url": "https://example.invalid/download-all.zip",
                        "last_modified": "2026-12-30T12:00:00+00:00",
                        "downloadall_datapackage_hash": "hash",
                    },
                    {
                        "url": "https://example.invalid/gtfs.zip",
                        "last_modified": "2026-12-29T12:00:00+00:00",
                    },
                ]
            }
        }

        with patch.object(region_helpers.requests, "get", return_value=response):
            region_helpers.data_gov_gr_latest_resource(source)

        self.assertEqual(source.url, "https://example.invalid/gtfs.zip")


if __name__ == "__main__":
    unittest.main()
