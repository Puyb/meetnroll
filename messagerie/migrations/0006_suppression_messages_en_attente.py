# Candidature reservee aux membres connectes (Q33) : plus de messages en attente.

from django.db import migrations


def supprimer_images(apps, schema_editor):
    """Les images gardees pour une adresse deja inscrite resteraient sinon en fichiers orphelins."""
    MessageEnAttente = apps.get_model("messagerie", "MessageEnAttente")
    for attente in MessageEnAttente.objects.exclude(image=""):
        attente.image.delete(save=False)


class Migration(migrations.Migration):

    dependencies = [
        ('messagerie', '0005_image_message_en_attente'),
    ]

    operations = [
        migrations.RunPython(supprimer_images, migrations.RunPython.noop),
        migrations.DeleteModel(
            name='MessageEnAttente',
        ),
    ]
