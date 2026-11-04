from django.apps import AppConfig
from django.db.models.signals import m2m_changed


class ClinicaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "clinica"
    verbose_name = "Clínica veterinária"

    def ready(self):
        from django.contrib.auth import get_user_model

        from .permissions import _limpar_papel_quando_grupos_mudam

        # Mudar os grupos de um user invalida o papel que estava em cache nesse objeto
        m2m_changed.connect(
            _limpar_papel_quando_grupos_mudam,
            sender=get_user_model().groups.through,
            dispatch_uid="clinica_limpar_papel",
        )
