"""Papéis e permissões base da clínica.

O papel é a pertença a um grupo Django (criado pela migração 0002), nunca um campo
no User. Há duas camadas, como na Ficha 03:
1. o queryset filtrado por papel (`queryset_por_papel`): um objeto alheio dá 404;
2. o `has_object_permission` de cada recurso: o que se pode fazer ao objeto visível.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

# Nomes dos grupos (iguais aos da migração 0002)
VETERINARIOS = "veterinarios"
GESTORES = "gestores"

# Papéis devolvidos por papel(user)
CLIENTE = "cliente"
VETERINARIO = "veterinario"
GESTOR = "gestor"


def papel(user):
    """Devolve "gestor", "veterinario", "cliente" ou None (anónimo).

    Custa uma query na primeira chamada e zero nas seguintes: o resultado fica
    guardado no próprio objeto user, que é o mesmo durante todo o pedido (o
    request.user). Assim uma lista não paga uma query de grupos por objeto (N+1).
    """
    if user is None or not user.is_authenticated:
        return None
    if not hasattr(user, "_papel"):
        user._papel = papel_dos_grupos(user.groups.values_list("name", flat=True))
    return user._papel


def papel_dos_grupos(nomes):
    """O papel a partir dos nomes dos grupos (o gestor ganha a um veterinário)."""
    nomes = set(nomes)
    if GESTORES in nomes:
        return GESTOR
    if VETERINARIOS in nomes:
        return VETERINARIO
    return CLIENTE


def limpar_papel(user):
    """Esquece o papel em cache (chamar depois de mudar os grupos do user)."""
    user.__dict__.pop("_papel", None)


def _limpar_papel_quando_grupos_mudam(sender, instance, action, **kwargs):
    # user.groups.add/remove/clear(...) invalida a cache desse objeto user automaticamente.
    # Se a mudança vier do lado do grupo (group.user_set.add(user)), chamar limpar_papel.
    if action in ("post_add", "post_remove", "post_clear") and hasattr(instance, "groups"):
        limpar_papel(instance)


def is_gestor(user):
    return papel(user) == GESTOR


def is_veterinario(user):
    return papel(user) == VETERINARIO


def is_cliente(user):
    return papel(user) == CLIENTE


def queryset_por_papel(view, qs, *, cliente, veterinario=None):
    """Primeira camada: cada papel só vê o que é seu.

    - gestor: tudo;
    - veterinário: `qs.filter(<veterinario>=user)`, ou nada se o recurso não tiver lookup;
    - cliente: `qs.filter(<cliente>=user)`.

    Exemplo: `queryset_por_papel(self, qs, cliente="animal__dono",
    veterinario="veterinario__user")`.

    Na geração do schema (drf-spectacular) não há utilizador real: devolve-se um
    queryset vazio, só para a documentação saber o modelo.
    """
    if getattr(view, "swagger_fake_view", False):
        return qs.none()
    user = view.request.user
    p = papel(user)
    if p == GESTOR:
        return qs
    if p == VETERINARIO:
        return qs.filter(**{veterinario: user}) if veterinario else qs.none()
    if p == CLIENTE:
        return qs.filter(**{cliente: user})
    return qs.none()


class IsGestor(BasePermission):
    """Só gestores (ex.: /utilizadores/, confirmar pagamentos)."""

    def has_permission(self, request, view):
        return is_gestor(request.user)


class IsGestorOrReadOnly(BasePermission):
    """Qualquer utilizador autenticado lê; só gestores escrevem (ex.: catálogo de serviços)."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or is_gestor(request.user)
