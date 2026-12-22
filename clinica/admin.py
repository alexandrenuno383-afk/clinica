from django.contrib import admin

from .models import (
    Animal,
    Aviso,
    Consulta,
    LinhaConsulta,
    Pagamento,
    RegistoClinico,
    Servico,
    Veterinario,
)


@admin.register(Veterinario)
class VeterinarioAdmin(admin.ModelAdmin):
    list_display = ["nome", "especialidade", "cedula", "ativo"]
    list_filter = ["especialidade", "ativo"]
    search_fields = ["nome", "cedula", "user__username"]
    list_select_related = ["user"]


@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):
    list_display = ["nome", "especie", "dono", "arquivado"]
    list_filter = ["especie", "arquivado"]
    search_fields = ["nome", "dono__username"]
    list_select_related = ["dono"]


@admin.register(Servico)
class ServicoAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nome", "preco", "duracao_min", "ativo"]
    list_filter = ["ativo"]
    search_fields = ["codigo", "nome"]


class LinhaConsultaInline(admin.TabularInline):
    model = LinhaConsulta
    extra = 0


@admin.register(Consulta)
class ConsultaAdmin(admin.ModelAdmin):
    list_display = ["id", "inicio", "animal", "veterinario", "estado"]
    list_filter = ["estado", "veterinario"]
    search_fields = ["animal__nome", "animal__dono__username", "motivo"]
    list_select_related = ["animal", "veterinario"]
    date_hierarchy = "inicio"
    inlines = [LinhaConsultaInline]


@admin.register(Pagamento)
class PagamentoAdmin(admin.ModelAdmin):
    list_display = ["referencia", "consulta", "valor", "metodo", "estado", "pago_em"]
    list_filter = ["estado", "metodo"]
    search_fields = ["referencia"]
    list_select_related = ["consulta"]


@admin.register(RegistoClinico)
class RegistoClinicoAdmin(admin.ModelAdmin):
    list_display = ["id", "consulta", "autor", "peso_kg", "criado_em"]
    search_fields = ["diagnostico", "consulta__animal__nome"]
    list_select_related = ["consulta", "autor"]


@admin.register(Aviso)
class AvisoAdmin(admin.ModelAdmin):
    list_display = ["id", "consulta", "tipo", "estado", "tentativas", "criado_em", "enviado_em"]
    list_filter = ["estado", "tipo"]
    raw_id_fields = ["consulta"]
