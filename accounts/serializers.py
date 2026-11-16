"""Serializers de autenticação e utilizadores.

O papel nunca é escrito por aqui: é a pertença a grupos, e nenhum destes
serializers aceita `groups`, `is_staff`, `is_superuser` ou `is_active` no corpo.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from clinica.permissions import papel, papel_dos_grupos

User = get_user_model()

# No OpenAPI o papel é um enum (e não uma string qualquer): a SPA recebe o tipo
# 'cliente' | 'veterinario' | 'gestor' gerado, sem o escrever à mão.
PapelField = extend_schema_field(
    serializers.ChoiceField(choices=["cliente", "veterinario", "gestor"])
)


def _partir_nome(nome):
    """ "Maria Silva Costa" → ("Maria", "Silva Costa"); o get_full_name() volta a juntá-los."""
    primeiro, _, resto = nome.strip().partition(" ")
    return primeiro, resto.strip()


def _validar_email_unico(email, instancia=None):
    # O AbstractUser não obriga a e-mail único; aqui obrigamos (sem distinguir maiúsculas)
    qs = User.objects.filter(email__iexact=email)
    if instancia is not None:
        qs = qs.exclude(pk=instancia.pk)
    if qs.exists():
        raise serializers.ValidationError("Já existe uma conta com este e-mail.")
    return email


class MeSerializer(serializers.ModelSerializer):
    """GET e PATCH de /me/: só o nome e o e-mail se alteram."""

    nome = serializers.CharField(source="get_full_name", max_length=150, required=False)
    papel = serializers.SerializerMethodField()
    groups = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")

    class Meta:
        model = User
        fields = ["id", "username", "nome", "email", "papel", "groups"]
        read_only_fields = ["id", "username", "papel", "groups"]

    @PapelField
    def get_papel(self, obj):
        return papel(obj)

    def validate_email(self, value):
        return _validar_email_unico(value, self.instance)

    def update(self, instance, validated_data):
        nome = validated_data.pop("get_full_name", None)
        if nome is not None:
            instance.first_name, instance.last_name = _partir_nome(nome)
        return super().update(instance, validated_data)


class RegistoSerializer(serializers.ModelSerializer):
    """POST /auth/registo/: cria uma conta de cliente (sem grupos)."""

    nome = serializers.CharField(max_length=150, write_only=True)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["username", "nome", "email", "password"]
        extra_kwargs = {"email": {"required": True}}

    def validate_email(self, value):
        return _validar_email_unico(value)

    def validate(self, attrs):
        # Os validadores de settings (12 caracteres, comum, numérica, parecida com o username)
        candidato = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], candidato)
        except DjangoValidationError as erro:
            # O erro fica no campo "password" (e não em non_field_errors)
            raise serializers.ValidationError({"password": list(erro.messages)}) from erro
        return attrs

    def create(self, validated_data):
        primeiro, resto = _partir_nome(validated_data.pop("nome"))
        return User.objects.create_user(first_name=primeiro, last_name=resto, **validated_data)

    def to_representation(self, instance):
        return MeSerializer(instance).data


class MudarPasswordSerializer(serializers.Serializer):
    password_atual = serializers.CharField(write_only=True, style={"input_type": "password"})
    password_nova = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_password_atual(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("A password atual está errada.")
        return value

    def validate_password_nova(self, value):
        validate_password(value, self.context["request"].user)
        return value


class UtilizadorSerializer(serializers.ModelSerializer):
    """Lista do gestor: tudo só de leitura (as alterações são por ações)."""

    nome = serializers.CharField(source="get_full_name", read_only=True)
    papel = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "nome", "email", "papel", "is_active", "date_joined"]
        read_only_fields = fields

    @PapelField
    def get_papel(self, obj):
        # Usa os grupos do prefetch_related (sem uma query por utilizador)
        return papel_dos_grupos(g.name for g in obj.groups.all())
