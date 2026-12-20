"""Recherche plein texte multilingue sans accents (fiche 2.5) : configuration ``mnr_simple``
(dictionnaire simple, precede de unaccent)."""
from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("annonces", "0001_initial")]

    operations = [
        UnaccentExtension(),
        migrations.RunSQL(
            sql="""
                CREATE TEXT SEARCH CONFIGURATION mnr_simple (COPY = simple);
                ALTER TEXT SEARCH CONFIGURATION mnr_simple
                    ALTER MAPPING FOR asciiword, asciihword, hword_asciipart, word, hword,
                                      hword_part
                    WITH unaccent, simple;
            """,
            reverse_sql="DROP TEXT SEARCH CONFIGURATION IF EXISTS mnr_simple;",
        ),
    ]
