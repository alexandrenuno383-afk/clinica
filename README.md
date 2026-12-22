# Clínica veterinária · DWFA (M1 + M2 + M3)

[![CI](https://github.com/alexandrenuno383-afk/clinica/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/alexandrenuno383-afk/clinica/actions/workflows/ci.yml)

API REST para gerir uma clínica veterinária: clientes registam os seus animais e marcam consultas com veterinários, serviços e horários disponíveis; os veterinários acompanham a agenda e escrevem fichas clínicas; o gestor administra contas, catálogo, horários e pagamentos.

## Grupo

| Membro | N.º | Recurso | Ecrã M2 | Correção M3 |
| --- | --- | --- | --- | --- |
| Tiago Ribeiro | A22607558 | RegistoClinico | Registos clínicos | `/consultas/` |
| Nuno Alexandre | A22607462 | Horario | Horários | `/pagamentos/` |

## Como correr

Num clone limpo, com Docker Compose e [uv](https://docs.astral.sh/uv/) instalados:

```bash
docker compose up -d
cp .env.example .env
uv sync
uv run manage.py migrate
uv run manage.py seed
uv run manage.py runserver
```

A API fica em `http://localhost:8000/api/v1/` e o Swagger em `http://localhost:8000/api/docs/`.

### SPA em desenvolvimento

Noutro terminal, instala as dependências e inicia o frontend:

```bash
cd frontend
npm ci
npm run dev
```

A SPA fica em `http://localhost:5173`. Mantém a API e a base de dados iniciadas como acima.

### Stack local de produção

Para validar as imagens de produção (SPA em `http://localhost`, API encaminhada pelo Nginx e administração em `http://localhost/admin/`):

```bash
cp .env.example .env
docker compose -f compose.prod.yaml up --build -d --wait
docker compose -f compose.prod.yaml exec backend python manage.py seed
```

O backend aplica as migrações e corre `collectstatic` ao arrancar; o `--wait` espera que os serviços fiquem saudáveis. O Nginx serve os ficheiros em `/static/` e encaminha `/api/` e `/admin/` para o backend. Para entrar no admin, cria uma conta de staff/superuser:

```bash
docker compose -f compose.prod.yaml exec backend python manage.py createsuperuser
```

O `.env.example` usa HTTP local e desativa as opções HTTPS; configura HTTPS antes de publicar a stack num servidor.

### Avisos por email (M3)

Marcar, reagendar ou cancelar uma consulta envia um email ao dono, por uma tarefa Celery. O estado aparece no detalhe da consulta («a enviar…» → «enviado em …») e os emails da demonstração leem-se no Mailpit, em `http://localhost:8025`. Para testar tudo de uma vez, depois do `seed`: `python3 scripts/smoke_prod.py`.

### Aplicação instalável, PWA (M3)

Na stack de produção (`http://localhost`), o Chrome e o Edge oferecem **Instalar a aplicação**. Para ver o modo offline: abrir a aplicação uma vez, F12 → Network → **Offline** → F5. A aplicação abre e avisa que não há ligação; quando a ligação volta, retoma a sessão e o ecrã pedido. Os dados da clínica nunca ficam guardados no dispositivo. Fora de `localhost`, o browser só permite uma PWA com HTTPS. Em `npm run dev` o service worker está desligado.

### Ver os logs

Cada pedido escreve uma linha de JSON com a duração, o número de queries e o tempo na base de dados; os eventos de negócio são `consulta_marcada` (backend) e `aviso_enviado` (worker).

```bash
docker compose -f compose.prod.yaml logs -f --no-log-prefix backend worker
```

### Assistente da clínica (M3)

O assistente está disponível a clientes, veterinários e gestores em `/assistente`. Pode consultar animais, consultas, horários, pagamentos, serviços, veterinários, perfil e registos clínicos; o gestor também pode consultar a lista de utilizadores. Cada ferramenta aplica no backend os mesmos filtros de leitura por papel usados pela API. Os dados clínicos só são enviados ao Gemini quando a pergunta pede essa área e apenas dentro do âmbito autorizado ao utilizador. O assistente só lê: não cria, altera, cancela nem confirma registos; não dá diagnósticos; e horários semanais não garantem uma vaga livre. As consultas são Django ORM com campos e filtros fixos; nenhum SQL, nome de tabela ou lookup vindo do modelo é executado. Para ativar, define `GEMINI_API_KEY` no `.env` local e reconstrói a stack com `docker compose -f compose.prod.yaml up --build -d backend frontend`. A chave fica no backend; nunca a coloques no frontend nem no Git.

## Credenciais de demonstração

Todas as contas de demonstração usam a password `demo-pass-2026`.

| Papel | Utilizador |
| --- | --- |
| Gestor | `gestor` |
| Veterinário | `vet.ana` |
| Veterinário | `vet.rui` |
| Cliente | `cliente.maria` |
| Cliente | `cliente.joao` |
| Cliente | `cliente.sofia` |

## Fluxo ponta a ponta com curl

O `seed` cria os dados iniciais. Os IDs são lidos das listas para não depender da ordem da base de dados. O exemplo usa `curl` e `jq` (instala o `jq` se ainda não estiver disponível no teu sistema).

```bash
API=http://localhost:8000/api/v1
J='Content-Type: application/json'

# 1. Login do cliente
LOGIN=$(curl -s -X POST "$API/auth/token/" -H "$J" \
  -d '{"username":"cliente.maria","password":"demo-pass-2026"}')
TOKEN=$(echo "$LOGIN" | jq -r '.access')
REFRESH=$(echo "$LOGIN" | jq -r '.refresh')

# 2. Descobrir os IDs e marcar consulta com duas linhas
ANIMAL_ID=$(curl -s "$API/animais/?search=Luna" -H "Authorization: Bearer $TOKEN" | jq -r '.results[0].id')
VET_ID=$(curl -s "$API/veterinarios/?search=Ana" -H "Authorization: Bearer $TOKEN" | jq -r '.results[0].id')
SERVICE_IDS=$(curl -s "$API/servicos/" -H "Authorization: Bearer $TOKEN" | jq -r '[.results[0].id,.results[1].id]')
SERVICE_1=$(echo "$SERVICE_IDS" | jq -r '.[0]')
SERVICE_2=$(echo "$SERVICE_IDS" | jq -r '.[1]')
# Próximo dia útil daqui a ≥ 2 dias, às 10h de Lisboa (o seed dá horário de 2.ª a 6.ª, 9h–17h)
INICIO=$(uv run python -c "from datetime import *; from zoneinfo import ZoneInfo
d = date.today() + timedelta(days=2)
d += timedelta(days=(7 - d.weekday()) % 7 if d.weekday() > 4 else 0)
print(datetime.combine(d, time(10), ZoneInfo('Europe/Lisbon')).isoformat())")
CONSULTA=$(curl -s -X POST "$API/consultas/" -H "$J" -H "Authorization: Bearer $TOKEN" \
  -d "{\"animal\":$ANIMAL_ID,\"veterinario\":$VET_ID,\"inicio\":\"$INICIO\",\"motivo\":\"Vacinação anual\",\"linhas\":[{\"servico\":$SERVICE_1,\"quantidade\":1},{\"servico\":$SERVICE_2,\"quantidade\":2}]}" )
CONSULTA_ID=$(echo "$CONSULTA" | jq -r '.id')
# Repetir o mesmo pedido devolve 409 application/problem+json (o horário já está ocupado);
# para correr o fluxo outra vez, troca time(10) por outra hora (ex.: time(11)).

# 3. O veterinário realiza a consulta
VLOGIN=$(curl -s -X POST "$API/auth/token/" -H "$J" \
  -d '{"username":"vet.ana","password":"demo-pass-2026"}')
VTOKEN=$(echo "$VLOGIN" | jq -r '.access')
curl -s -X POST "$API/consultas/$CONSULTA_ID/realizar/" -H "Authorization: Bearer $VTOKEN"

# 4. O veterinário cria a ficha clínica; o cliente consegue lê-la
curl -s -X POST "$API/registos-clinicos/" -H "$J" -H "Authorization: Bearer $VTOKEN" \
  -d "{\"consulta\":$CONSULTA_ID,\"diagnostico\":\"Saudável\",\"tratamento\":\"Vacina da raiva\",\"peso_kg\":\"12.40\"}"
curl -s "$API/registos-clinicos/?consulta=$CONSULTA_ID" -H "Authorization: Bearer $TOKEN"

# 5. O cliente paga e o gestor confirma
PAGAMENTO=$(curl -s -X POST "$API/consultas/$CONSULTA_ID/pagar/" -H "$J" \
  -H "Authorization: Bearer $TOKEN" -d '{"metodo":"mbway"}')
PAGAMENTO_ID=$(echo "$PAGAMENTO" | jq -r '.id')
GLOGIN=$(curl -s -X POST "$API/auth/token/" -H "$J" \
  -d '{"username":"gestor","password":"demo-pass-2026"}')
GTOKEN=$(echo "$GLOGIN" | jq -r '.access')
curl -s -X POST "$API/pagamentos/$PAGAMENTO_ID/confirmar/" -H "Authorization: Bearer $GTOKEN"

# 6. Logout invalida o refresh do cliente
curl -s -X POST "$API/auth/logout/" -H "$J" -d "{\"refresh\":\"$REFRESH\"}"
```

O `seed` é idempotente. Para criar mais animais de investigação em lote, usa `uv run manage.py seed --animais 1000`.

## Declaração de IA

Usámos Claude Code (Anthropic) para apoiar a geração e revisão de código e testes a partir de especificações definidas pelo grupo. Cada membro reviu o seu trabalho e os PRs do outro.

**Tiago Ribeiro:** no M3 usei o Claude Code para implementar os avisos por email (Celery, Redis, ecrã), o arranque de produção, a correção do limite de login, o reagendamento na SPA, a PWA, os respetivos testes e o rascunho do relatório técnico. Verificação: testes pytest e Vitest, a stack de produção arrancada a partir de um clone limpo, com o Redis desligado a meio, o ecrã usado num browser e a PWA aberta sem rede.

**Nuno Alexandre:** usei OpenAI Codex como apoio para analisar e implementar partes de animais, veterinários, serviços, pagamentos, horários, seed e frontend; investigar a concorrência na validação de horários; acrescentar o registo público de clientes; preparar a configuração de produção com Docker e Nginx; e rever documentação. No M3, usei-o para analisar o ciclo de vida dos pagamentos, reabrir pagamentos cancelados com validação transacional, expor o estado do pagamento à SPA, preparar testes de horários para 403/Retry e evitar colisões do `seed_big` com consultas de demonstração. Também o usei para medir a lista de pagamentos e executar o fluxo local com os três papéis e os emails no Mailpit. Pedi explicações, propostas de implementação e ajuda a localizar erros. Revisei o código e executei as verificações automatizadas; as decisões funcionais e a responsabilidade pelo código final são minhas.

Na valorização M3, usei o Codex para apoiar a integração do Gemini no backend, implementar ferramentas de leitura filtradas por papel e montar o ecrã do assistente. O backend executa consultas ORM fixas com o utilizador autenticado; só envia ao modelo as áreas pedidas e autorizadas, e a chave fica em variável de ambiente do servidor.
