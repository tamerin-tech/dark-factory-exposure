from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sample


class DashboardSampleTests(unittest.TestCase):
    def test_loader_populates_all_ecosystems_through_public_routes(self):
        with patch.object(sample, "_post") as post:
            sample.load_sample("http://127.0.0.1:8080")

        requests = [call.args[1:] for call in post.call_args_list]
        self.assertEqual(requests[0][0], "/_test/reset")
        self.assertEqual(requests[-1], ("/plans", {"day": 41, "slots": 0}, 201))
        releases = [body for path, body, _ in requests if path == "/releases"]
        self.assertEqual(
            {row["ecosystem"] for row in releases}, {"plain", "wren", "heron", "crane"}
        )
        self.assertEqual(
            len(
                {(row["ecosystem"], row["package"], row["version"]) for row in releases}
            ),
            len(releases),
        )
        self.assertEqual(sum(path.endswith("/scans") for path, _, _ in requests), 3)
        self.assertEqual(sum(path.endswith("/exploited") for path, _, _ in requests), 1)

    def test_command_prints_published_port_and_protects_access(self):
        credential = token_urlsafe(24)
        output = StringIO()
        with TemporaryDirectory() as directory:
            access = Path(directory) / "sample-access"
            with (
                patch.object(sample, "ACCESS_FILE", access),
                patch.object(sample, "load_sample", return_value=credential) as load,
                patch("sys.argv", ["sample.py", "--host-port", "9100"]),
                patch.dict("os.environ", {"PORT": "8081"}),
                redirect_stdout(output),
            ):
                sample.main()

            load.assert_called_once_with("http://127.0.0.1:8081")
            self.assertEqual(access.stat().st_mode & 0o777, 0o600)
            self.assertTrue(access.read_text().strip() == credential)
            self.assertIn("http://127.0.0.1:9100/dashboard", output.getvalue())
            self.assertIn(str(access), output.getvalue())
            self.assertTrue(credential not in output.getvalue())


if __name__ == "__main__":
    unittest.main()
