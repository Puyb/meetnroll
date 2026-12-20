import factory

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from courses.factories import CourseFactory

from .models import Conversation, Message, ParticipantConversation, Role, Sens


class ConversationFactory(factory.django.DjangoModelFactory):
    """Conversation ouverte avec ses deux participants, ses deux annonces et un message."""

    class Meta:
        model = Conversation
        skip_postgeneration_save = True

    course = factory.SubFactory(CourseFactory)
    profil_equipe = factory.SubFactory(ProfilEquipeFactory)
    profil_equipier = factory.SubFactory(ProfilEquipierFactory)
    annonce_equipe = factory.LazyAttribute(lambda o: AnnonceEquipeFactory(
        course=o.course, profil=o.profil_equipe))
    annonce_equipier = factory.LazyAttribute(lambda o: AnnonceEquipierFactory(
        course=o.course, profil=o.profil_equipier))
    initiateur = factory.LazyAttribute(lambda o: o.profil_equipier.user)
    sens_initial = Sens.EQUIPIER_VERS_EQUIPE

    @factory.post_generation
    def participants(self, create, extracted, **kwargs):
        if not create:
            return
        ParticipantConversation.objects.create(conversation=self, role=Role.EQUIPE,
                                               user=self.profil_equipe.responsable)
        ParticipantConversation.objects.create(conversation=self, role=Role.EQUIPIER,
                                               user=self.profil_equipier.user)
        Message.objects.create(conversation=self, auteur=self.initiateur,
                               role_auteur=Role.EQUIPIER, corps="Bonjour !")
