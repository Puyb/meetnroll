"""Aides communes aux tests."""
import datetime
from contextlib import contextmanager
from unittest import mock


@contextmanager
def date_figee(jour: datetime.date):
    """Fige ``timezone.localdate()`` (toutes les regles de periode passent par elle)."""
    with mock.patch("django.utils.timezone.localdate", return_value=jour):
        yield jour
