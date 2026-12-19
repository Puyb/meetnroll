from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase


class UserTests(TestCase):
    def test_create_user_par_email(self):
        user = get_user_model().objects.create_user(email="Alice@Example.COM", password="x")
        self.assertEqual(user.email, "Alice@example.com")  # domaine normalise
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(hasattr(user, "username") and user.username)

    def test_create_superuser_par_email(self):
        user = get_user_model().objects.create_superuser(email="admin@example.com", password="x")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    def test_email_obligatoire(self):
        with self.assertRaises(ValueError):
            get_user_model().objects.create_user(email="", password="x")

    def test_email_unique(self):
        get_user_model().objects.create_user(email="bob@example.com")
        with self.assertRaises(IntegrityError):
            get_user_model().objects.create_user(email="bob@example.com")

    def test_username_field(self):
        self.assertEqual(get_user_model().USERNAME_FIELD, "email")
        self.assertEqual(get_user_model().REQUIRED_FIELDS, [])


class AdminTests(TestCase):
    def test_page_de_connexion_admin(self):
        # Pas de formulaire de mot de passe : redirection vers la connexion par code (0.2)
        reponse = self.client.get("/admin/login/")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith("/connexion"))
