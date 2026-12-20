"""Derniere activite d'un compte (fiche 4.5), mise a jour au plus une fois par heure."""
import datetime

from django.contrib.auth import get_user_model
from django.utils import timezone


def noter(user):
    if user is None or not getattr(user, "pk", None):
        return
    maintenant = timezone.now()
    limite = maintenant - datetime.timedelta(hours=1)
    from django.db.models import Q

    get_user_model().objects.filter(pk=user.pk).filter(
        Q(derniere_activite_le__isnull=True) | Q(derniere_activite_le__lt=limite)
        | Q(avertissement_inactivite_le__isnull=False)
    ).update(derniere_activite_le=maintenant, avertissement_inactivite_le=None)
