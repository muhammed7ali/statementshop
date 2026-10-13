from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
GOOD = {"full_name": "Asha Rao", "email": "Asha@Example.com", "password1": "Sup3r-secret-pw", "password2": "Sup3r-secret-pw"}


class AccountTests(TestCase):
    def test_register_logs_in_and_lowercases_email(self):
        r = self.client.post(reverse("accounts:register"), GOOD)
        self.assertRedirects(r, reverse("core:home"))
        user = User.objects.get()
        self.assertEqual(user.email, "asha@example.com")
        self.assertEqual((user.first_name, user.last_name), ("Asha", "Rao"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_duplicate_email_rejected_case_insensitively(self):
        User.objects.create_user("asha@example.com", "x")
        r = self.client.post(reverse("accounts:register"), GOOD)
        self.assertContains(r, "already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_weak_and_mismatched_passwords_rejected(self):
        r = self.client.post(reverse("accounts:register"), {**GOOD, "password1": "12345678", "password2": "12345678"})
        self.assertEqual(User.objects.count(), 0)
        r = self.client.post(reverse("accounts:register"), {**GOOD, "password2": "different-Pw-1"})
        self.assertContains(r, "don&#x27;t match")

    def test_login_with_email_any_case(self):
        User.objects.create_user("asha@example.com", "Sup3r-secret-pw")
        r = self.client.post(reverse("accounts:login"), {"username": "ASHA@example.com", "password": "Sup3r-secret-pw"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_bad_login(self):
        User.objects.create_user("asha@example.com", "Sup3r-secret-pw")
        r = self.client.post(reverse("accounts:login"), {"username": "asha@example.com", "password": "nope"})
        self.assertContains(r, "Incorrect email or password")

    def test_logout_requires_post(self):
        u = User.objects.create_user("a@b.com", "pw-Strong-123")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_update_and_login_required(self):
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 302)
        u = User.objects.create_user("a@b.com", "pw-Strong-123")
        self.client.force_login(u)
        self.client.post(reverse("accounts:profile"), {"first_name": "Z", "last_name": "Y", "phone": "9876543210"})
        u.refresh_from_db()
        self.assertEqual((u.first_name, u.phone), ("Z", "9876543210"))

    def test_open_redirect_blocked_after_register(self):
        r = self.client.post(reverse("accounts:register") + "?next=https://evil.example/", GOOD)
        self.assertRedirects(r, reverse("core:home"))

    def test_password_reset_sends_email(self):
        from django.core import mail
        User.objects.create_user("a@b.com", "pw-Strong-123")
        self.client.post(reverse("accounts:password_reset"), {"email": "a@b.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/account/reset/", mail.outbox[0].body)
