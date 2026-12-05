import json, os, tempfile, unittest
import _helpers  # noqa
from bondengine import cli

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "sample_bonds.json")


class CliTests(unittest.TestCase):
    def test_sample_run_is_deterministic_and_complete(self):
        a, b = cli.price_sample(DATA), cli.price_sample(DATA)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(len(a["bonds"]), 10)
        for r in a["bonds"]:
            self.assertGreater(float(r["clean"]), 0)
            self.assertGreaterEqual(float(r["accrued"]), 0)

    def test_price_input_reprices_exactly(self):
        res = cli.price_sample(DATA)
        row = next(r for r in res["bonds"] if r["isin"] == "CORP-A365-8.25-2029")
        self.assertEqual(float(row["clean"]), 101.25)

    def test_main_writes_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            cli.main(["bench", "-n", "300", "--out", d])
            cli.main(["price", "--data", DATA, "--out", d])
            self.assertTrue(os.path.exists(os.path.join(d, "results.json")))
            self.assertTrue(os.path.exists(os.path.join(d, "benchmark.json")))


if __name__ == "__main__":
    unittest.main()
