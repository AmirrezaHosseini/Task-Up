import os
import subprocess

from django.conf import settings
from django.core.management import call_command
from django.test import LiveServerTestCase


class BrowserTests(LiveServerTestCase):
    host = "127.0.0.1"

    def test_workspace(self):
        call_command("seed_demo")
        subprocess.run(["npm.cmd" if os.name == "nt" else "npm", "test"], check=True,
                       cwd=settings.ROOT / "apps/web",
                       env={**os.environ, "CLICKUP_TEST_URL": self.live_server_url})
