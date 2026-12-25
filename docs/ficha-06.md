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

É o volume da tabela de base e da correção do Tiago. A do Nuno foi medida com mais dados
(na secção dele).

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

## Correções medidas (individual)

| Elemento | Endpoint | Antes (queries · ms BD · mediana) | Depois (queries · ms BD · mediana) | O que mudou |
|---|---|---|---|---|
| Tiago | `GET /api/v1/consultas/` | 5 · 383,4 ms · 411,4 ms | 5 · 62,0 ms · 96,3 ms | O `total` passou de `annotate(Sum("linhas__…"))` (JOIN + GROUP BY de todas as consultas) para uma subquery correlacionada que só corre para as 20 da página ([`62cf86b`](https://github.com/alexandrenuno383-afk/clinica/commit/62cf86b27b345e472e8cd338c98d57c71a6da4d2); teste [`5cc1efd`](https://github.com/alexandrenuno383-afk/clinica/commit/5cc1efd124dc91d83eaac4d77c9b3c8eac0b0f79)) |
| Nuno | `GET /api/v1/pagamentos/` | 4 · 36,2 ms · 64,3 ms | 4 · 17,0 ms · 53,1 ms | Índice em `(criado_em, id)` para a ordenação padrão ([`34b3047`](https://github.com/alexandrenuno383-afk/clinica/commit/34b3047)) |

## Nuno — lista de pagamentos

### Escolha

`/pagamentos/` tinha 4 queries, mas cerca de 69 ms na BD com 20 003 pagamentos.
O `EXPLAIN (ANALYZE, BUFFERS)` antes da alteração mostrou um `Hash Join` que lia os
20 003 pagamentos e as 50 005 consultas, seguido de um `Sort` top-N para devolver
20 registos (80,4 ms de execução).

### Alteração e medição

Foi acrescentado um índice composto em `(criado_em, id)`, as duas colunas da ordenação
padrão `-criado_em, -id`. O plano passou a fazer `Index Scan Backward` e a juntar só
os 20 pagamentos da página: no `EXPLAIN ANALYZE`, de **80,4 ms para 0,5 ms**.

Para a tabela de pagamentos passar das 50 000 linhas, a medição foi repetida no M3, no
portátil do Nuno, com `seed_big --consultas 130000` (49,0 s): **130 005 consultas** e
**52 003 pagamentos**. Os mesmos dados, só com o índice removido e depois restaurado; gestor,
primeira página e `measure.py -n 30` (após 3 pedidos de aquecimento):

| `GET /api/v1/pagamentos/` | Queries | ms na BD | Mediana | p95 |
|---|---:|---:|---:|---:|
| sem índice | 4 | 36,2 | 64,3 | 79,5 |
| **com índice** | 4 | **17,0** | **53,1** | **71,0** |

O tempo na BD desceu **53%** e a mediana **17%**, com as mesmas 4 queries. O índice só acelera a
query da página; o `COUNT` da paginação continua a percorrer a tabela.

Na primeira medição, com 20 003 pagamentos, a mediana tinha descido de 87,9 para 33,9 ms. As
duas não se comparam entre si: mudaram os dados e as condições.

### Teste que conta queries

`clinica/tests/test_ficha06_pagamentos_performance.py` confirma que a lista executa
as mesmas 2 queries (COUNT + página) com 5 e com 20 pagamentos, sem medir tempo.

## Tiago — lista de consultas

### Escolha

Na tabela de base, `/consultas/` é a lista mais lenta e tem **poucas queries (5) com o
tempo quase todo na base de dados** (338 de 366 ms). Pela tabela do enunciado, o caminho
é `explain(analyze=True)`, seguido de um índice ou de uma subquery em vez de
`annotate(Sum(...))`. O `explain` (abaixo) mostrou o porquê:

- **página** (~330 ms): `Merge Left Join` consulta ⋈ linhaconsulta (100 015 linhas), seguido de
  `GroupAggregate` (50 008 grupos) e de um `Sort` top-N. Para devolver 20 consultas, o Postgres
  juntava e agrupava **todas**, só para ter o `total` de cada uma antes de ordenar;
- **COUNT** (55–135 ms): o `count()` da paginação herdava o mesmo `LEFT JOIN … GROUP BY`
  (`SELECT COUNT(*) FROM (… GROUP BY 1) subquery`), porque a anotação com `Sum` agrega.

### A alteração (uma só)

Em `ConsultaViewSet.get_queryset` (`clinica/views/consultas.py`) o total passou a ser:

```python
total = (
    LinhaConsulta.objects.filter(consulta=OuterRef("pk"))
    .values("consulta")
    .annotate(soma=Sum(F("quantidade") * F("preco_unitario"), output_field=DINHEIRO))
    .values("soma")
)
qs = (
    Consulta.objects.select_related(...)
    .prefetch_related(...)
    .annotate(
        total=Coalesce(Subquery(total, output_field=DINHEIRO), Value(0, output_field=DINHEIRO))
    )
)
```

A API não mudou (o mesmo campo `total`, o mesmo `?ordering=total`), e o `schema.yaml`
gerado ficou igual.

### Antes e depois

Mesmo comando (`measure.py … --token -n 30`), mesmos dados (50 008 consultas), gestor.
O "antes" foi medido outra vez imediatamente antes da alteração, para as duas medições
terem as mesmas condições da máquina (na tabela de base tinha dado 366 ms de mediana:
nesta máquina há ~10 % de ruído entre execuções).

| `GET /api/v1/consultas/` | Queries | ms na BD | Mediana | p95 |
|---|---:|---:|---:|---:|
| antes | 5 | 383,4 | 411,4 | 587,2 |
| **depois** | 5 | **62,0** | **96,3** | **171,2** |
| `?ordering=total`, antes | 5 | 371,4 | 403,2 | 564,6 |
| `?ordering=total`, depois | 5 | 231,7 | 260,1 | 308,5 |
| `?ordering=-total`, antes | 5 | 310,6 | 333,2 | 453,2 |
| `?ordering=-total`, depois | 5 | 222,1 | 243,9 | 384,4 |

`EXPLAIN ANALYZE` (Execution Time): página **542,6 → 85,7 ms**, COUNT **135,3 → 11,3 ms**.

- **Página:** sem JOIN às linhas nem GROUP BY. A subquery corre **20 vezes**
  (`SubPlan 1 … loops=20`, 0,006 ms cada, pelo índice `linhaconsulta(consulta_id)`).
- **COUNT:** o Django deixa de fora do `count()` as anotações que não são usadas em
  filtros, e fica `SELECT COUNT(*) FROM clinica_consulta` (Index Only Scan).
- **`?ordering=total`:** melhora, mas pouco. Para ordenar pelo total, o Postgres tem de o
  calcular para **todas** as consultas, e a subquery corre **50 008 vezes** (`loops=50008`,
  200 413 buffers). Fica mais rápido do que o GROUP BY antigo (317 vs 543 ms no `explain`),
  porque o COUNT já não paga o JOIN, mas continua a ser um varrimento completo. Para ficar
  rápido seria preciso guardar o total na consulta (desnormalizar e manter atualizado ao
  criar linhas), o que já é outra alteração. A SPA não ordena por total, por isso fica
  registado e não foi feito.
- **O que ainda pesa na página (85,7 ms):** `Seq Scan` com `Hash Join` das 50 008
  consultas (~50 ms) e o `Sort` top-N por `inicio, id` (~35 ms). Um índice em
  `(inicio, id)` permitiria ler só as primeiras 20 pela ordem do índice, mas seria uma
  segunda alteração e **não foi feita**: os números ficam aqui para decidir depois.

### Teste que conta queries

`clinica/tests/test_ficha06_performance.py`: aquece; 5 consultas (2 linhas cada) dão
exatamente **3 queries** (COUNT, consultas com o total em subquery, linhas da página com
o serviço); cria mais 15 e exige as **mesmas 3** com 20, e o `total` certo. Sem medir
tempo. Tirando o `prefetch_related` das linhas, o teste falha com
`Expected to perform 3 queries but 17 were done`. Um segundo teste confirma que uma consulta
sem linhas tem total `0.00` e que `?ordering=-total` continua a funcionar.

### Os `EXPLAIN (ANALYZE, BUFFERS)`

#### Página — antes

```sql
SELECT consulta.*, animal.*, veterinario.*, … AS total FROM "clinica_consulta" LEFT OUTER JOIN "clinica_linhaconsulta" ON ("clinica_consulta"."id" = "clinica_linhaconsulta"."consulta_id") INNER JOIN "clinica_animal" ON ("clinica_consulta"."animal_id" = "clinica_animal"."id") INNER JOIN "clinica_veterinario" ON ("clinica_consulta"."veterinario_id" = "clinica_veterinario"."id") GROUP BY "clinica_consulta"."id", "clinica_animal"."id", "clinica_veterinario"."id" ORDER BY "clinica_consulta"."inicio" ASC, "clinica_consulta"."id" ASC LIMIT 20
```

```
Limit  (cost=22858.29..22858.34 rows=20 width=984) (actual time=542.540..542.546 rows=20 loops=1)
  Buffers: shared hit=2026
  ->  Sort  (cost=22858.29..23108.33 rows=100015 width=984) (actual time=542.538..542.542 rows=20 loops=1)
        Sort Key: clinica_consulta.inicio, clinica_consulta.id
        Sort Method: top-N heapsort  Memory: 32kB
        Buffers: shared hit=2026
        ->  GroupAggregate  (cost=1.45..20196.93 rows=100015 width=984) (actual time=0.175..492.084 rows=50008 loops=1)
              Group Key: clinica_consulta.id, clinica_animal.id, clinica_veterinario.id
              Buffers: shared hit=2026
              ->  Incremental Sort  (cost=1.45..17446.51 rows=100015 width=959) (actual time=0.161..299.777 rows=100015 loops=1)
                    Sort Key: clinica_consulta.id, clinica_animal.id, clinica_veterinario.id
                    Presorted Key: clinica_consulta.id
                    Full-sort Groups: 3126  Sort Method: quicksort  Average Memory: 32kB  Peak Memory: 32kB
                    Buffers: shared hit=2026
                    ->  Merge Left Join  (cost=1.14..14696.08 rows=100015 width=959) (actual time=0.049..192.825 rows=100015 loops=1)
                          Merge Cond: (clinica_consulta.id = clinica_linhaconsulta.consulta_id)
                          Buffers: shared hit=2026
                          ->  Nested Loop  (cost=0.72..8309.24 rows=50008 width=952) (actual time=0.040..105.595 rows=50008 loops=1)
                                Buffers: shared hit=1011
                                ->  Nested Loop  (cost=0.57..7062.91 rows=50008 width=503) (actual time=0.028..66.938 rows=50008 loops=1)
                                      Buffers: shared hit=1007
                                      ->  Index Scan using clinica_consulta_pkey on clinica_consulta  (cost=0.41..5815.53 rows=50008 width=80) (actual time=0.009..17.767 rows=50008 loops=1)
                                            Buffers: shared hit=993
                                      ->  Memoize  (cost=0.15..0.17 rows=1 width=423) (actual time=0.000..0.000 rows=1 loops=50008)
                                            Cache Key: clinica_consulta.animal_id
                                            Cache Mode: logical
                                            Hits: 50001  Misses: 7  Evictions: 0  Overflows: 0  Memory Usage: 2kB
                                            Buffers: shared hit=14
                                            ->  Index Scan using clinica_animal_pkey on clinica_animal  (cost=0.14..0.16 rows=1 width=423) (actual time=0.003..0.003 rows=1 loops=7)
                                                  Index Cond: (id = clinica_consulta.animal_id)
                                                  Buffers: shared hit=14
                                ->  Memoize  (cost=0.15..0.17 rows=1 width=449) (actual time=0.000..0.000 rows=1 loops=50008)
                                      Cache Key: clinica_consulta.veterinario_id
                                      Cache Mode: logical
                                      Hits: 50006  Misses: 2  Evictions: 0  Overflows: 0  Memory Usage: 1kB
                                      Buffers: shared hit=4
                                      ->  Index Scan using clinica_veterinario_pkey on clinica_veterinario  (cost=0.14..0.16 rows=1 width=449) (actual time=0.005..0.005 rows=1 loops=2)
                                            Index Cond: (id = clinica_consulta.veterinario_id)
                                            Buffers: shared hit=4
                          ->  Index Scan using clinica_linhaconsulta_consulta_id_b5448abb on clinica_linhaconsulta  (cost=0.42..5018.64 rows=100015 width=15) (actual time=0.006..37.255 rows=100015 loops=1)
                                Buffers: shared hit=1015
Planning:
  Buffers: shared hit=16
Planning Time: 1.000 ms
Execution Time: 542.641 ms
```

#### Count — antes

```sql
SELECT COUNT(*) FROM (SELECT "clinica_consulta"."id" AS "col1" FROM "clinica_consulta" LEFT OUTER JOIN "clinica_linhaconsulta" ON ("clinica_consulta"."id" = "clinica_linhaconsulta"."consulta_id") GROUP BY 1) subquery
```

```
Aggregate  (cost=7748.56..7748.57 rows=1 width=8) (actual time=134.841..134.847 rows=1 loops=1)
  Buffers: shared hit=1806
  ->  HashAggregate  (cost=6623.38..7123.46 rows=50008 width=8) (actual time=122.770..131.305 rows=50008 loops=1)
        Group Key: clinica_consulta.id
        Batches: 1  Memory Usage: 3601kB
        Buffers: shared hit=1806
        ->  Hash Right Join  (cost=3583.63..6373.35 rows=100015 width=8) (actual time=23.327..82.771 rows=100015 loops=1)
              Hash Cond: (clinica_linhaconsulta.consulta_id = clinica_consulta.id)
              Buffers: shared hit=1806
              ->  Seq Scan on clinica_linhaconsulta  (cost=0.00..2527.15 rows=100015 width=8) (actual time=0.011..12.354 rows=100015 loops=1)
                    Buffers: shared hit=1527
              ->  Hash  (cost=2958.53..2958.53 rows=50008 width=8) (actual time=23.271..23.274 rows=50008 loops=1)
                    Buckets: 65536  Batches: 1  Memory Usage: 2466kB
                    Buffers: shared hit=279
                    ->  Index Only Scan using clinica_consulta_pkey on clinica_consulta  (cost=0.41..2958.53 rows=50008 width=8) (actual time=0.013..8.814 rows=50008 loops=1)
                          Heap Fetches: 0
                          Buffers: shared hit=279
Planning:
  Buffers: shared hit=16
Planning Time: 0.254 ms
Execution Time: 135.346 ms
```

#### Página — depois

```sql
SELECT consulta.*, animal.*, veterinario.*, … AS total FROM "clinica_consulta" INNER JOIN "clinica_animal" ON ("clinica_consulta"."animal_id" = "clinica_animal"."id") INNER JOIN "clinica_veterinario" ON ("clinica_consulta"."veterinario_id" = "clinica_veterinario"."id") ORDER BY "clinica_consulta"."inicio" ASC, "clinica_consulta"."id" ASC LIMIT 20
```

```
Limit  (cost=4981.56..5151.41 rows=20 width=984) (actual time=85.526..85.606 rows=20 loops=1)
  Buffers: shared hit=2936
  ->  Result  (cost=4981.56..429674.50 rows=50008 width=984) (actual time=85.523..85.600 rows=20 loops=1)
        Buffers: shared hit=2936
        ->  Sort  (cost=4981.56..5106.58 rows=50008 width=952) (actual time=85.454..85.458 rows=20 loops=1)
              Sort Key: clinica_consulta.inicio, clinica_consulta.id
              Sort Method: top-N heapsort  Memory: 32kB
              Buffers: shared hit=2856
              ->  Hash Join  (cost=27.88..3650.86 rows=50008 width=952) (actual time=0.082..50.677 rows=50008 loops=1)
                    Hash Cond: (clinica_consulta.veterinario_id = clinica_veterinario.id)
                    Buffers: shared hit=2856
                    ->  Hash Join  (cost=14.05..3502.49 rows=50008 width=503) (actual time=0.039..29.511 rows=50008 loops=1)
                          Hash Cond: (clinica_consulta.animal_id = clinica_animal.id)
                          Buffers: shared hit=2855
                          ->  Seq Scan on clinica_consulta  (cost=0.00..3354.08 rows=50008 width=80) (actual time=0.002..6.844 rows=50008 loops=1)
                                Buffers: shared hit=2854
                          ->  Hash  (cost=11.80..11.80 rows=180 width=423) (actual time=0.013..0.014 rows=7 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                Buffers: shared hit=1
                                ->  Seq Scan on clinica_animal  (cost=0.00..11.80 rows=180 width=423) (actual time=0.005..0.007 rows=7 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=11.70..11.70 rows=170 width=449) (actual time=0.031..0.032 rows=2 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on clinica_veterinario  (cost=0.00..11.70 rows=170 width=449) (actual time=0.013..0.014 rows=2 loops=1)
                                Buffers: shared hit=1
        SubPlan 1
          ->  GroupAggregate  (cost=0.42..8.48 rows=1 width=40) (actual time=0.006..0.006 rows=1 loops=20)
                Buffers: shared hit=80
                ->  Index Scan using clinica_linhaconsulta_consulta_id_b5448abb on clinica_linhaconsulta u0  (cost=0.42..8.45 rows=2 width=15) (actual time=0.003..0.004 rows=2 loops=20)
                      Index Cond: (consulta_id = clinica_consulta.id)
                      Buffers: shared hit=80
Planning Time: 0.417 ms
Execution Time: 85.700 ms
```

#### Count — depois

```sql
SELECT COUNT(*) AS "__count" FROM "clinica_consulta"
```

```
Aggregate  (cost=1507.43..1507.44 rows=1 width=8) (actual time=11.231..11.233 rows=1 loops=1)
  Buffers: shared hit=50
  ->  Index Only Scan using clinica_consulta_animal_id_ad217da9 on clinica_consulta  (cost=0.29..1382.41 rows=50008 width=0) (actual time=0.032..7.104 rows=50008 loops=1)
        Heap Fetches: 0
        Buffers: shared hit=50
Planning Time: 0.120 ms
Execution Time: 11.272 ms
```

#### Página com `?ordering=total` — depois

```
Limit  (cost=429049.40..429049.45 rows=20 width=984) (actual time=315.824..315.833 rows=20 loops=1)
  Buffers: shared hit=203269
  ->  Sort  (cost=429049.40..429174.42 rows=50008 width=984) (actual time=301.201..301.207 rows=20 loops=1)
        Sort Key: (COALESCE((SubPlan 1), '0'::numeric))
        Sort Method: top-N heapsort  Memory: 33kB
        Buffers: shared hit=203269
        ->  Hash Join  (cost=27.88..427718.70 rows=50008 width=984) (actual time=0.135..257.829 rows=50008 loops=1)
              Hash Cond: (clinica_consulta.veterinario_id = clinica_veterinario.id)
              Buffers: shared hit=203269
              ->  Hash Join  (cost=14.05..3502.49 rows=50008 width=503) (actual time=0.023..30.253 rows=50008 loops=1)
                    Hash Cond: (clinica_consulta.animal_id = clinica_animal.id)
                    Buffers: shared hit=2855
                    ->  Seq Scan on clinica_consulta  (cost=0.00..3354.08 rows=50008 width=80) (actual time=0.003..6.490 rows=50008 loops=1)
                          Buffers: shared hit=2854
                    ->  Hash  (cost=11.80..11.80 rows=180 width=423) (actual time=0.010..0.011 rows=7 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on clinica_animal  (cost=0.00..11.80 rows=180 width=423) (actual time=0.005..0.006 rows=7 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=11.70..11.70 rows=170 width=449) (actual time=0.031..0.031 rows=2 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on clinica_veterinario  (cost=0.00..11.70 rows=170 width=449) (actual time=0.023..0.025 rows=2 loops=1)
                          Buffers: shared hit=1
              SubPlan 1
                ->  GroupAggregate  (cost=0.42..8.48 rows=1 width=40) (actual time=0.004..0.004 rows=1 loops=50008)
                      Buffers: shared hit=200413
                      ->  Index Scan using clinica_linhaconsulta_consulta_id_b5448abb on clinica_linhaconsulta u0  (cost=0.42..8.45 rows=2 width=15) (actual time=0.002..0.002 rows=2 loops=50008)
                            Index Cond: (consulta_id = clinica_consulta.id)
                            Buffers: shared hit=200413
Planning Time: 0.348 ms
JIT:
  Functions: 28
  Options: Inlining false, Optimization false, Expressions true, Deforming true
  Timing: Generation 1.091 ms, Inlining 0.000 ms, Optimization 0.641 ms, Emission 14.023 ms, Total 15.756 ms
Execution Time: 317.132 ms
```

## Observabilidade — opção B (log estruturado)

**Escolhemos a B** porque o projeto só precisa de saber o que aconteceu em cada pedido e
em cada marcação, e isso faz-se com o `logging` da biblioteca-padrão, sem dependências
nem serviços novos (Prometheus, Grafana) para manter. As linhas em JSON podem ir mais
tarde para qualquer agregador (Loki, CloudWatch).

- `core/middleware.py` — `RequestLogMiddleware`, no fim do `MIDDLEWARE`: uma linha por
  pedido (`request_id`, `method`, `path`, `view`, `status`, `duration_ms`, `db_queries`,
  `db_ms`, `user_id`) e os cabeçalhos `X-Request-ID` e `Server-Timing`. Conta as queries
  com `connection.execute_wrapper`, que funciona com `DEBUG=False`. Na altura ignorava
  `/api/health/`; desde o M3 também o mede, com o campo `healthcheck`.
- `core/logs.py` — `JsonFormatter` (uma linha de JSON; os campos de `extra={…}` passam a
  chaves) e `TextFormatter` (texto para dev, com os campos em `chave=valor` no fim).
- `config/settings/base.py` — `LOGGING` com um handler para a consola; `LOG_JSON=true` é o
  valor por omissão (produção). `dev.py` passa a texto, salvo `LOG_JSON=true` no `.env`.
- **Evento de negócio** `consulta_marcada` (`clinica/services/consultas.py`,
  `criar_consulta`), emitido com `transaction.on_commit`: se a marcação for desfeita
  (linha inválida, horário ocupado), o evento não sai.

Linha real (`LOG_JSON=true`, `POST /api/v1/consultas/` como `cliente.maria`):

```json
{"ts": "2026-11-28T11:38:40.417+00:00", "level": "INFO", "logger": "clinica.eventos", "event": "consulta_marcada", "consulta_id": 100014, "estado": "marcada", "veterinario_id": 1, "user_id": 3, "linhas": 1}
{"ts": "2026-11-28T11:38:40.428+00:00", "level": "INFO", "logger": "clinica.request", "event": "request", "request_id": "34648b8a73f4", "method": "POST", "path": "/api/v1/consultas/", "view": "consulta-list", "status": 201, "duration_ms": 60.8, "db_queries": 14, "db_ms": 25.4, "user_id": 3}
```

**Sem dados pessoais:** só ids, estados e números. Nunca nomes, emails, moradas, NIF ou
tokens. Os logs são copiados para muitos sítios, guardados durante meses e lidos por
quem opera o sistema, e um id só se liga a uma pessoa com acesso à base de dados (RGPD:
minimização). O teste `clinica/tests/test_ficha06_eventos.py` confirma que o nome do
animal, o username e o email do dono e o nome do veterinário não aparecem na linha.
