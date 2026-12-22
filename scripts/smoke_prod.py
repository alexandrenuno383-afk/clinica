"""Teste de fumo do compose.prod.yaml: login, marcar uma consulta e receber o aviso.

    python3 scripts/smoke_prod.py [http://localhost]

Só biblioteca-padrão, depois do `seed`. Passa pelo Nginx, pelo Gunicorn, pelo Redis, pelo
worker e pelo SMTP; termina com erro se o aviso não ficar «enviado» em 30 s.
"""

import json
import sys
import time
from datetime import datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost").rstrip("/")


def api(metodo, caminho, corpo=None, token=None):
    pedido = Request(
        f"{BASE}/api/v1/{caminho}",
        method=metodo,
        data=json.dumps(corpo).encode() if corpo is not None else None,
        headers={"Content-Type": "application/json"},
    )
    if token:
        pedido.add_header("Authorization", f"Bearer {token}")
    with urlopen(pedido, timeout=10) as resposta:
        return json.load(resposta)


def marcar(token):
    """Tenta dias úteis seguidos: repetir o script encontra os horários já ocupados (409)."""
    corpo = {
        "animal": api("GET", "animais/?search=Luna", token=token)["results"][0]["id"],
        "veterinario": api("GET", "veterinarios/?search=Ana", token=token)["results"][0]["id"],
        "linhas": [{"servico": api("GET", "servicos/", token=token)["results"][0]["id"]}],
        "motivo": "Teste de fumo",
    }
    dia = datetime.now(ZoneInfo("Europe/Lisbon")).replace(hour=11, minute=0, second=0)
    for n in range(20, 60):
        inicio = dia.replace(microsecond=0) + timedelta(days=n)
        if inicio.weekday() > 4:
            continue
        try:
            return api("POST", "consultas/", {**corpo, "inicio": inicio.isoformat()}, token)
        except HTTPError as erro:
            if erro.code != 409:
                raise
    sys.exit("Sem horários livres para o teste.")


with urlopen(f"{BASE}/", timeout=10) as spa:
    assert b'id="app"' in spa.read(), "o Nginx não serviu a SPA"
for caminho, tipo in (("sw.js", "javascript"), ("manifest.webmanifest", "manifest+json")):
    with urlopen(f"{BASE}/{caminho}", timeout=10) as pwa:  # e não o index.html do fallback
        assert tipo in pwa.headers["Content-Type"], f"PWA: /{caminho} mal servido"
login = {"username": "cliente.maria", "password": "demo-pass-2026"}
token = api("POST", "auth/token/", login)["access"]
consulta = marcar(token)
for _ in range(30):
    [aviso] = api("GET", f"consultas/{consulta['id']}/avisos/", token=token)
    if aviso["estado"] != "pendente":
        break
    time.sleep(1)
print(f"consulta {consulta['id']} · aviso {aviso['estado']}")
sys.exit(aviso["estado"] != "enviado")
