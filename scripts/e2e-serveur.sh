#!/bin/sh
# Serveur des tests de bout en bout (service django-e2e, fiche 4.6).
set -e
./manage.py migrate --no-input
./manage.py setup_e2e_data
# Worker des e-mails (vers Mailpit)
(while true; do ./manage.py runworker mail; sleep 1; done) &
# Reponses par e-mail des tests : deposees en .eml dans /echanges (pas d'IMAP en e2e)
(while true; do
    for f in /echanges/*.eml; do
        [ -f "$f" ] && ./manage.py releve_mails --fichier "$f" && rm -f "$f"
    done
    sleep 1
done) &
# Notifications groupees (cron chaque minute en production ; toutes les 3 s ici)
(while true; do ./manage.py envoie_notifications_messages >/dev/null; sleep 3; done) &
echo "serveur pret"
exec ./manage.py runserver 0.0.0.0:8000
