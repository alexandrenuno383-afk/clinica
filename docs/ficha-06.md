# Ficha 06 (Aula 09) — Performance e observabilidade

Grupo: Tiago Ribeiro e Nuno Alexandre · ramo `ficha-06` · tag `ficha-06`

## Como medir

```bash
docker compose up -d db
uv run python manage.py migrate
uv run python manage.py seed          # dados de demonstração do M2 (gestor, vets, animais…)
uv run python manage.py seed_big      # +50 000 consultas, com linhas, pagamentos e registos
uv run python manage.py runserver

# outro terminal: um token do gestor (o login tem limite de 10/min) e medir
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"gestor","password":"demo-pass-2026"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access"])')
python3 scripts/measure.py http://localhost:8000/api/v1/consultas/ --token "$TOKEN" -n 30
```

- Cada pedido escreve uma linha de log (`core/middleware.py`) e devolve
  `Server-Timing: app;dur=…, db;dur=…;desc="N queries"`; o `measure.py` lê esse cabeçalho.
- `scripts/measure.py`: 3 pedidos de aquecimento e depois 30 pedidos seguidos
  (`-n 30 -c 1`); mostra a mediana, o p95 e as queries e ms na BD (medianas).
- Condições: `runserver` (dev, `DEBUG=True`) e PostgreSQL 16 em Docker, no portátil do
  Tiago (WSL2). Páginas de 20. Os números absolutos valem pouco fora desta máquina; o
  que interessa é comparar o antes e o depois com o mesmo comando e os mesmos dados.

## Volume (`seed_big`)

`uv run python manage.py seed_big` demorou **23,4 s** (repetível: a 2.ª vez apaga e
recria as suas consultas e fica com as mesmas contagens).

| Tabela | Linhas |
|---|---:|
| `clinica_consulta` | 50 008 |
| `clinica_linhaconsulta` | 100 015 |
| `clinica_pagamento` | 20 004 |
| `clinica_registoclinico` | 15 006 |
| animais · veterinários · serviços (do seed do M2) | 7 · 2 · 8 |

Estados: 9 em cada 10 consultas realizadas, 1 em 10 marcada. Datas (`inicio` e
`criado_em`) espalhadas pelos últimos ~2 anos.

## Tabela de base

Papel `gestor` (vê tudo), 1.ª página, 30 pedidos depois do aquecimento.
As 4 queries das listas simples são: utilizador do token, grupo (papel), `COUNT` da
paginação e a página.

| Endpoint | Papel | Queries | ms na BD | Mediana (ms) | p95 (ms) |
|---|---|---:|---:|---:|---:|
| `GET /api/v1/consultas/` | gestor | 5 | 338,4 | 366,4 | 536,3 |
| `GET /api/v1/pagamentos/` | gestor | 4 | 68,9 | 92,5 | 141,4 |
| `GET /api/v1/registos-clinicos/` | gestor | 4 | 55,8 | 78,3 | 86,0 |
| `GET /api/v1/horarios/` | gestor | 4 | 8,4 | 39,9 | 61,8 |
| `GET /api/v1/linhas-consulta/` | gestor | 4 | 11,6 | 30,8 | 33,6 |
| `GET /api/v1/animais/` | gestor | 4 | 5,3 | 25,0 | 31,4 |
| `GET /api/v1/veterinarios/` | gestor | 4 | 5,2 | 24,6 | 28,3 |
| `GET /api/v1/servicos/` | gestor | 4 | 4,9 | 23,2 | 26,1 |

Nenhuma lista tem N+1 (as queries não passam de 5 com 20 objetos por página). A mais
lenta é a das **consultas**: poucas queries, mas o tempo vai quase todo para a base de
dados.
