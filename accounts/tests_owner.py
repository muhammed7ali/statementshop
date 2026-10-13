import os
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

User = get_user_model()


class EnsureOwnerTests(TestCase):
    def run_cmd(self, env):
        out = StringIO()
        with mock.patch.dict(os.environ, env, clear=False):
            call_command("ensure_owner", stdout=out)
        return out.getvalue()

    def test_creates_owner_once_and_never_resets_password(self):
        self.run_cmd({"OWNER_EMAIL": "Owner@Shop.com", "OWNER_PASSWORD": "First-pass-123"})
        u = User.objects.get()
        self.assertEqual(u.email, "owner@shop.com")
        self.assertTrue(u.is_staff and u.is_superuser and u.check_password("First-pass-123"))
        self.run_cmd({"OWNER_EMAIL": "owner@shop.com", "OWNER_PASSWORD": "Different-456"})
        u.refresh_from_db()
        self.assertTrue(u.check_password("First-pass-123"))
        self.assertEqual(User.objects.count(), 1)

    def test_skips_without_env(self):
        with mock.patch.dict(os.environ, {"OWNER_EMAIL": "", "OWNER_PASSWORD": ""}):
            call_command("ensure_owner", stdout=StringIO())
        self.assertEqual(User.objects.count(), 0)
