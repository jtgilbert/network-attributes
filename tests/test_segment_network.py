import unittest
from unittest.mock import patch

import geopandas as gpd
from shapely.geometry import LineString

from tools.segment_network import split_network


class SplitNetworkTest(unittest.TestCase):
    def test_splits_line_into_features(self):
        network = gpd.GeoDataFrame(
            geometry=[LineString([(x, 0) for x in range(0, 31, 5)])],
            crs="EPSG:3857",
        )

        with patch("tools.segment_network.gpd.read_file", return_value=network):
            with patch.object(gpd.GeoDataFrame, "to_file", autospec=True) as to_file:
                split_network("input", 10, "output")

        result = to_file.call_args.args[0]
        self.assertEqual(len(result), 4)
        self.assertEqual(result.length.tolist(), [5, 10, 10, 5])


if __name__ == "__main__":
    unittest.main()
