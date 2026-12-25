# Decisões · Decisions

PT: uma linha por decisão — o quê, porquê, alternativa rejeitada. Cresce ficha a ficha; o M1/M2/M3 avaliam este ficheiro.
EN: one line per decision — what, why, rejected alternative. Grows ficha by ficha; M1/M2/M3 grade this file.

## Esqueleto · Skeleton

- **`AUTH_USER_MODEL = "accounts.User"` desde o dia zero** — trocar depois da primeira migração obriga a reescrever o histórico; um `AbstractUser` vazio não custa nada. Rejeitado: o `auth.User` do Django. · Declared on day zero; swapping later means rewriting migration history; an empty `AbstractUser` is free.
- **Settings por ambiente (`base/dev/test/prod`) com `django-environ`** — o mesmo código em todos os ambientes, só as variáveis mudam (12-factor); segredos fora do git. Rejeitado: um só `settings.py` com `if DEBUG`. · Same code everywhere, only env vars change; secrets stay out of git.
- **`/api/health/` devolve 503, não 500, com a base de dados em baixo** — é o código que um load balancer lê como "tira esta instância de rotação". Rejeitado: deixar a exceção da BD dar 500. · 503 is what a load balancer reads as "take this instance out of rotation".

## M1 · Bloco 0 — domínio e fundações (Tiago)

### Domínio

- **O cliente é o próprio `User`, sem perfil `Cliente`** — ficamos com 6 entidades e o dono de um animal é `animal.dono`. Rejeitado: um modelo `Cliente` 1:1 que só repetiria nome e e-mail.
- **Papéis como grupos Django (`veterinarios`, `gestores`) criados por migração de dados** — existem em dev, CI e prod sem passos manuais. Rejeitado: um campo `papel` no `User`, que um PATCH mal protegido poderia mudar.
- **`papel(user)` calculado uma vez e guardado no `user`** — uma lista não paga uma query de grupos por objeto (N+1). Rejeitado: `groups.filter(...).exists()` em cada verificação.
- **`PROTECT` em tudo o que é histórico** (dono → animal, animal/veterinário → consulta, serviço → linha, consulta → pagamento) — desativa-se ou arquiva-se, nunca se perde histórico. Rejeitado: `CASCADE`, que apagaria o histórico clínico e contabilístico.
- **`CASCADE` só em `LinhaConsulta.consulta`** — uma linha não tem sentido sem a consulta. Rejeitado: `PROTECT`, que obrigaria a apagar as linhas à mão.
- **`SET_NULL` em `criada_por` e `confirmado_por`** — são auditoria e não devem impedir nada. Rejeitado: `PROTECT`.
- **`UniqueConstraint` parcial em (`veterinario`, `inicio`) quando o estado não é `cancelada`** — a BD impede a dupla marcação mesmo com dois pedidos em simultâneo, e uma cancelada liberta o horário. Rejeitado: verificar só no Python (corrida entre pedidos) ou uma constraint total (o horário cancelado ficava bloqueado).
- **`CheckConstraint` `data_nascimento <= now()`, data opcional** — a regra vale também no admin e no seed; animais adotados podem não ter data. Rejeitado: validar só no serializer.
- **`preco_unitario` copiado do serviço para a linha** — mudar o preço do catálogo não altera consultas antigas. Rejeitado: ler sempre `servico.preco`.
- **`Pagamento.consulta` `OneToOne`** — no máximo um pagamento por consulta, garantido pela BD. Rejeitado: FK com verificação no código.
- **`CheckConstraint` "pago ⇒ `pago_em` preenchido"** — um pagamento pago tem sempre data. Rejeitado: confiar só no serviço.
- **Dinheiro em `DecimalField`** (string no JSON), somas no servidor. Rejeitado: `float`, com erros de arredondamento.
- **Datas em UTC (`USE_TZ`), regras de horário na hora de Lisboa (`TIME_ZONE`, `timezone.localtime`)** — as 9h–19h continuam certas na mudança da hora. Rejeitado: guardar a hora local sem fuso.

### API e segurança

- **Erros RFC 9457 (`application/problem+json`) com `errors` por campo nos 400** — um só formato de erro para a SPA. Rejeitado: o formato do DRF, que muda de forma conforme o erro.
- **Exceção `Conflito` (409) partilhada pelos serviços** — estado errado ou repetição é 409, não 400. Rejeitado: `ValidationError`, que diria "corrige os dados" quando o problema é o estado.
- **`IsAuthenticated` por omissão** — cada vista que abre tem de o dizer. Rejeitado: `AllowAny` por omissão.
- **JWT (access 30 min, refresh 1 dia, rotação e blacklist), depois sessão** — a SPA usa tokens; o admin e a Browsable API usam a sessão. Rejeitado: só sessão (cookies e CSRF na SPA).
- **Argon2 primeiro, PBKDF2 a seguir; password mínima de 12** — os hashes antigos continuam a validar e migram no próximo login. Rejeitado: só PBKDF2.
- **`CORS_ALLOWED_ORIGINS` lido do `.env`** — só a SPA (`http://localhost:5173` em dev). Rejeitado: `CORS_ALLOW_ALL_ORIGINS`.
- **Pacotes por recurso (`views/`, `serializers/`, `services/`) e rotas pré-registadas em `clinica/urls.py`** — os dois membros trabalham em paralelo sem conflitos. Rejeitado: um `views.py` único.

## M1 · T1 — autenticação e contas (Tiago)

- **Logout = blacklist do refresh (`TokenBlacklistView`)** — o refresh deixa de renovar; o access expira sozinho em ≤ 30 min. Rejeitado: blacklist de access tokens, que obrigaria a uma query em cada pedido.
- **Mudar a password e desativar uma conta terminam todas as sessões** (blacklist de todos os refresh do utilizador) — quem roubou um refresh perde o acesso. Rejeitado: manter as sessões abertas.
- **Desativar, nunca apagar utilizadores (sem DELETE em `/utilizadores/`)** — têm animais, consultas e pagamentos com `PROTECT`. Rejeitado: DELETE com cascata.
- **Desativar não mexe nos grupos** — `is_active=False` já basta para o JWT recusar o token (401) e o histórico do papel fica. Rejeitado: retirar os grupos.
- **O registo anónimo cria sempre um cliente** e ignora `groups`, `is_staff`, etc. (não estão nos `fields`) — ninguém se autopromove. Rejeitado: escolher o papel no registo.
- **`/me/` só aceita GET e PATCH de `nome` e `email`; `papel` e `groups` são só de leitura** — o papel só muda no admin, por um gestor. Rejeitado: PUT, que obrigaria a mandar todos os campos.
- **`nome` é `first_name` + `last_name`, partido no primeiro espaço** — a API mostra um campo e o `User` do Django fica intacto. Rejeitado: um campo `nome` novo no `User`.
- **E-mail único sem distinguir maiúsculas, verificado no serializer** — evita duas contas para a mesma pessoa. Rejeitado: `unique=True` no modelo, que obrigaria a uma migração no `User` do esqueleto.
- **Throttling: `auth` 10/min no login e `registo` 10/hora** — contra força bruta e criação de contas em massa. Rejeitado: o mesmo scope para os dois, que partilharia o contador.
- **Um gestor não se desativa a si próprio (409)** — evita ficar sem gestores. Rejeitado: permitir.
- **O papel em cache no `user` é invalidado por um sinal `m2m_changed` quando os grupos mudam** — o `as_(user)` dos testes reutiliza o mesmo objeto. Rejeitado: não guardar em cache (N+1).

### Matriz endpoint × papel — autenticação e contas

| Endpoint | Anónimo | Cliente | Veterinário | Gestor |
| --- | --- | --- | --- | --- |
| `POST /auth/token/`, `/auth/token/refresh/`, `/auth/logout/` | ✔ (throttling no login) | ✔ | ✔ | ✔ |
| `POST /auth/registo/` | ✔ cria cliente (throttling) | ✔ cria cliente | ✔ cria cliente | ✔ cria cliente |
| `GET`/`PATCH /me/` | 401 | ✔ (nome, e-mail) | ✔ | ✔ |
| `PUT /me/` | 401 | 405 | 405 | 405 |
| `POST /me/password/` | 401 | ✔ (pede a atual) | ✔ | ✔ |
| `GET /utilizadores/`, `/utilizadores/{id}/` | 401 | 403 | 403 | ✔ |
| `POST /utilizadores/{id}/desativar/` | 401 | 403 | 403 | ✔ (409 se repetido ou o próprio) |
| `DELETE /utilizadores/{id}/` | 401 | 403 | 403 | 405 |

## M1 · T2 — consultas e fluxo de negócio (Tiago)

- **Marcar = um só `POST /consultas/` com as linhas, num `transaction.atomic`** — a consulta é gravada primeiro e as linhas a seguir; uma linha inválida levanta a exceção e desfaz tudo. Rejeitado: criar a consulta e depois `POST /linhas-consulta/` (estados intermédios sem linhas).
- **Horário ocupado detetado só pela `UniqueConstraint` (o `IntegrityError` passa a 409), sem um "SELECT existe?" antes** — é o único método correto com dois pedidos em simultâneo. Rejeitado: verificar em Python, que tem uma janela de corrida.
- **O `save` da consulta corre num savepoint (`atomic` aninhado)** — o `IntegrityError` não deixa a transação de fora num estado partido. Rejeitado: apanhar o erro sem savepoint.
- **Horário: `inicio` entre as 9h00 e as 18h30 de Lisboa, em blocos de 30 min** — o último bloco acaba às 19h. Rejeitado: aceitar 19h00, que acabaria fora de horas.
- **A regra do horário é sobre `timezone.localtime(inicio)`** — no verão, 09:00 em Lisboa são 08:00 UTC. Rejeitado: comparar a hora UTC.
- **Veterinário inativo dá 400 (erro no campo `veterinario`); veterinário ocupado dá 409** — o inativo é um dado inválido, o ocupado é um conflito de estado. Rejeitado: o mesmo código para os dois.
- **Os erros das linhas vêm por posição (`{"linhas": [{}, {"servico": [...]}]}`)** — a SPA marca a linha certa. Rejeitado: uma mensagem única.
- **Serviço repetido na mesma consulta dá 400 na validação** — não chega à `UniqueConstraint`, que daria um 409 enganador. Rejeitado: deixar a BD recusar.
- **Os serviços são bloqueados (`select_for_update`) ao copiar o preço** — o preço copiado é o que está no catálogo nesse instante. Rejeitado: ler sem bloqueio.
- **`total` calculado com `annotate(Coalesce(Sum(quantidade × preco_unitario), 0))`** — 3 queries por página (COUNT, consultas com total, linhas por prefetch). Rejeitado: somar em Python por consulta (N+1).
- **Ações (`realizar`, `cancelar`) e o PATCH bloqueiam a consulta (`select_for_update`) e verificam o estado** — repetir ou estar fora de estado dá 409. Rejeitado: verificar sem bloqueio.
- **O dono só cancela ou reagenda com ≥ 24 h (senão 400); o veterinário da consulta e o gestor cancelam sempre** — a regra de antecedência protege a agenda, não o pessoal da clínica. Rejeitado: 24 h para todos.
- **O veterinário não marca nem reagenda (403); só o gestor muda o `veterinario` (403 para o cliente)** — a escolha mais restritiva da secção 3 (o documento só dá ao veterinário a agenda, `realizar` e `cancelar`). Rejeitado: o veterinário reagendar a sua agenda.
- **`realizar` não exige que a hora já tenha passado** — o fluxo de demonstração (marcar → realizar → registo clínico) tem de correr num só `curl`. Rejeitado: 409 antes do `inicio`.
- **Papel por ação verificado em `has_object_permission` (depois do `get_object`)** — um veterinário que tenta mexer na consulta de outro recebe 404, não 403. Rejeitado: verificar tudo em `has_permission`, que dava 403 e confirmava que o objeto existe.
- **O cliente escolhe o animal num queryset filtrado (`get_fields`, só no serializer de topo)** — um animal alheio dá 400 "não existe" e nada mais. Rejeitado: 403, que confirma que o animal existe.
- **Sem PUT e sem DELETE em consultas, e as linhas só de leitura (405)** — cancela-se, não se apaga; as linhas só nascem com a consulta. Rejeitado: DELETE com `CASCADE` nas linhas.
- **O `estado` nunca muda por PATCH** — não está no serializer de alteração; só as ações o mudam. Rejeitado: um PATCH a `estado` validado à mão.

### Matriz endpoint × papel — consultas e linhas

| Endpoint | Anónimo | Cliente | Veterinário | Gestor |
| --- | --- | --- | --- | --- |
| `GET /consultas/`, `/consultas/{id}/` | 401 | as dos seus animais (alheias 404) | a sua agenda (as de outros 404) | todas |
| `POST /consultas/` (com linhas) | 401 | ✔ para os seus animais | 403 | ✔ para qualquer animal |
| `PATCH /consultas/{id}/` (`inicio`, `motivo`) | 401 | ✔ se marcada e ≥ 24 h | 403 (as de outros 404) | ✔ (e o `veterinario`) |
| `POST /consultas/{id}/realizar/` | 401 | 403 | ✔ as suas (409 se repetido) | ✔ |
| `POST /consultas/{id}/cancelar/` | 401 | ✔ com ≥ 24 h (senão 400) | ✔ as suas | ✔ |
| `PUT` ou `DELETE /consultas/{id}/` | 401 | 405 | 405 | 405 |
| `GET /linhas-consulta/` | 401 | as suas | as das suas consultas | todas |
| `POST`/`PATCH`/`DELETE /linhas-consulta/` | 401 | 405 | 405 | 405 |

## M1 · T3 — hardening e CI (Tiago)

- **`schema.yaml` commitado e verificado no CI (`spectacular --validate --fail-on-warn` + `diff`)** — a documentação nunca fica atrás do código e a SPA do M2 gera os tipos a partir dele. Rejeitado: gerar o schema só à mão.
- **`check --deploy --fail-level WARNING` com `config.settings.prod` no CI, com uma chave aleatória longa** — um aviso de segurança de produção parte o CI. Rejeitado: correr só localmente, ou uma chave curta, que dá sempre o W009.
- **Um teste percorre todos os serializers e falha se um campo sensível for escrevível** (estado, dinheiro calculado, auditoria, papel e flags do `User`) — um serializer novo fica coberto sem mexer no teste. Rejeitado: rever à mão serializer a serializer.
- **HSTS de 30 dias com subdomínios e preload, SSL redirect, cookies `Secure`** — tudo no `prod.py`; em dev não, porque o `runserver` não tem HTTPS. Rejeitado: as mesmas settings em todos os ambientes.

## M1 · T4 — registos clínicos, o recurso extra do Tiago

Cobre as "fichas clínicas" da frase do domínio aprovada pelo professor.

- **`RegistoClinico` com FK para a consulta (não `OneToOne`)** — uma consulta pode ter mais de um registo (por exemplo, um adendo depois de análises). Rejeitado: `OneToOne`, que obrigaria a reescrever o registo.
- **`PROTECT` na consulta e no autor, e sem DELETE (405)** — é histórico clínico; corrige-se por PATCH. Rejeitado: permitir apagar.
- **Só se escreve em consultas `realizada` (senão 409), com a consulta bloqueada (`select_for_update`)** — não há diagnóstico de uma consulta que não aconteceu. Rejeitado: 400, porque o problema é o estado e não os dados.
- **O autor vem do token (`user.veterinario`) e é só de leitura** — ninguém assina por outro veterinário. Rejeitado: `autor` no corpo.
- **O veterinário só escolhe as suas consultas (queryset do campo `consulta`)** — a consulta de outro veterinário dá 400 "não existe", sem confirmar que existe. Rejeitado: 403.
- **Um registo não muda de consulta (`consulta` só de leitura no PATCH)** — evita mover uma ficha para outro animal. Rejeitado: permitir.
- **O gestor lê todos mas não escreve (403)** — a ficha clínica é um ato médico. Rejeitado: o gestor escrever "em nome" do veterinário.
- **Índice nomeado `ix_registo_consulta` com `db_index=False` na FK** — um só índice em `consulta_id`, em vez de dois iguais. Rejeitado: deixar o índice automático da FK e acrescentar outro.
- **`CheckConstraint` `peso_kg > 0`, e `min_value` no serializer** — a BD garante a regra e a API dá o erro no campo. Rejeitado: só uma das duas camadas.
- **Lista e detalhe com `select_related` (2 queries por página, sem prefetch)** — simples e determinístico. Rejeitado: aninhar a consulta inteira no registo.

### Matriz endpoint × papel — registos clínicos

| Endpoint | Anónimo | Cliente | Veterinário | Gestor |
| --- | --- | --- | --- | --- |
| `GET /registos-clinicos/`, `/registos-clinicos/{id}/` | 401 | os dos seus animais (alheios 404) | os das suas consultas (outros 404) | todos |
| `POST /registos-clinicos/` | 401 | 403 | ✔ nas suas consultas realizadas (senão 409) | 403 |
| `PATCH /registos-clinicos/{id}/` | 401 | 403 | ✔ os das suas consultas (outros 404) | 403 |
| `PUT` ou `DELETE /registos-clinicos/{id}/` | 401 | 405 | 405 | 405 |

## M1 · Recursos do Nuno

- **O dono do animal vem do token para clientes e só o gestor o pode alterar** — evita transferências feitas pelo próprio cliente. Rejeitado: aceitar `dono` no corpo de qualquer papel.
- **Animais com consultas não se apagam (409), arquivam-se** — conserva o histórico clínico e de faturação. Rejeitado: `CASCADE` sobre consultas.
- **O perfil veterinário cria utilizador, grupo e perfil na mesma transação** — não deixa contas incompletas. Rejeitado: três pedidos separados.
- **Serviços usados não se apagam (409), desativam-se** — mantém os preços históricos das linhas. Rejeitado: remover o serviço do catálogo com histórico ligado.
- **Pagamentos mudam de estado apenas por ações e com `select_for_update`** — serializa pagamento, confirmação e cancelamento concorrentes. Rejeitado: aceitar o estado ou o valor no corpo.
- **Horários são janelas semanais; sem janelas ativas mantém-se a regra geral 9h–19h** — permite adotar o calendário gradualmente. Rejeitado: tornar obrigatórios horários antes de os veterinários os configurarem.
- **Sobreposições são rejeitadas e o intervalo é semiaberto `[início, fim)`** — janelas adjacentes podem encostar sem conflito. Rejeitado: proibir horários que começam exatamente quando o anterior termina.
- **A validação de sobreposição bloqueia a linha do veterinário com `select_for_update` até gravar a janela** — pedidos simultâneos para o mesmo veterinário são serializados e o segundo revalida contra a janela já gravada. Rejeitado: confiar apenas num `exists()` antes da gravação, que permite uma corrida.
- **O bloco inteiro da consulta (30 min) tem de caber numa janela ativa** — uma janela até às 12h15 não aceita uma consulta às 12h00. Rejeitado: verificar só a hora de início.
- **O horário semanal verifica-se ao marcar, ao reagendar e quando o gestor muda o veterinário** — qualquer caminho que mude a agenda respeita a mesma regra. Rejeitado: verificar só no `POST /consultas/`.
- **Horários com as duas camadas: queryset (o veterinário só vê os seus → 404) e `has_object_permission` (só o dono ou o gestor altera)** — se o queryset mudar, a regra por objeto continua a proteger. Rejeitado: confiar só no queryset.
- **O OpenAPI de horários usa um serializer de escrita separado do serializer de resposta** — documenta `veterinario` opcional para atribuição pelo gestor e as respostas 400/403/404, mantendo os campos da resposta apenas de leitura. Rejeitado: reutilizar o serializer de resposta como corpo de escrita.
- **O gestor edita qualquer perfil veterinário, incluindo a especialidade; o `ativo` só muda pela ação `desativar`** — como pede o enunciado ("criar, editar, desativar"), e a desativação continua a fechar também a conta. Rejeitado: deixar o `ativo` editável por PATCH, que desativaria o perfil sem desativar a conta.
- **O gestor também cancela pagamentos pendentes** — como pede o enunciado ("o dono, se pendente, ou o gestor"); o veterinário só lê. Rejeitado: cancelar só pelo dono.
- **O seed identifica dados demonstrativos por nomes/códigos estáveis e cria consultas por chave estável** — repetir o comando não multiplica os registos. Rejeitado: dados aleatórios novos em cada execução.
- **`seed --animais N` cria extras determinísticos em `bulk_create`** — permite preparar conjuntos grandes para o trabalho de investigação. Rejeitado: inserir cada animal extra numa operação individual.

### Matriz endpoint × papel — recursos do Nuno

| Endpoint | Anónimo | Cliente | Veterinário | Gestor |
| --- | --- | --- | --- | --- |
| `GET /animais/` e detalhe | 401 | os seus | os das suas consultas | todos |
| `POST/PATCH/DELETE /animais/` | 401 | os seus; com consultas, DELETE 409 | 403 | todos; muda dono |
| `POST /animais/{id}/arquivar/` | 401 | os seus | 403 | qualquer |
| `GET /veterinarios/` | 401 | campos públicos | perfil próprio completo | todos |
| `POST /veterinarios/`, `desativar` | 401 | 403 | 403 | permitido |
| `PATCH /veterinarios/{id}/` | 401 | 403 | só o perfil próprio (sem `especialidade` e `ativo`) | qualquer perfil, incluindo a `especialidade` |
| `PUT` ou `DELETE /veterinarios/{id}/` | 401 | 405 | 405 | 405 |
| `GET /servicos/` | 401 | ativos | ativos | todos |
| CRUD `/servicos/` | 401 | 403 | 403 | permitido; DELETE usado 409 |
| `POST /consultas/{id}/pagar/` | 401 | dono ou gestor | 403 | permitido |
| `GET /pagamentos/` | 401 | os seus | das suas consultas | todos |
| `POST`/`PUT`/`PATCH`/`DELETE /pagamentos/` | 401 | 405 | 405 | 405 |
| `POST /pagamentos/{id}/cancelar/` | 401 | pendente próprio | 403 | pendente de qualquer consulta |
| `POST /pagamentos/{id}/confirmar/` | 401 | 403 | 403 | pendente de qualquer consulta |
| `GET /horarios/` | 401 | ativos | os próprios | todos |
| CRUD `/horarios/` | 401 | 403 | os próprios | todos |

## M2 · F0 — fundações do frontend (Tiago)

- **`frontend/` no mesmo repositório, a partir da Ficha 04 do Tiago** — o enunciado permite reutilizar o cliente, a store `auth`, o middleware e o guard; os ecrãs são todos novos. A SPA e a API mudam juntas (o `schema.yaml` da raiz gera os tipos), por isso um PR pode alterar as duas. Rejeitado: começar do zero (o mesmo código, com menos testes).
- **Cliente gerado: `openapi-typescript` + `openapi-fetch`** — `npm run gen:api` gera `src/api/schema.d.ts` do `schema.yaml` (commitado); `src/types.ts` só tem aliases (`Readable<>`/`Writable<>`) e o CI falha se o `schema.d.ts` não for o que o `schema.yaml` gera. O corpo de erro (problem+json) não está no schema, por isso lê-se como `unknown` com verificações, sem um tipo escrito à mão. Rejeitado: tipos à mão (desatualizam-se sem aviso).
- **`papel` como enum no OpenAPI** — era `string`; com `extend_schema_field(ChoiceField)` passa a `PapelEnum`, e a SPA compara com `'gestor'` com o tipo verificado. É uma correção ao M1 (ver `docs/m2.md`).
- **Sessão: access em memória, refresh em `localStorage`, renovado uma vez no 401** — o middleware põe o `Bearer` e, a um 401, renova uma só vez (uma renovação partilhada entre pedidos simultâneos, por causa da rotação com blacklist) e repete o pedido; um segundo 401 já não renova. Se a renovação falhar: sessão limpa e `/login?next=…`. No arranque, `restore()` renova antes de montar o router (F5 mantém a sessão). O logout põe o refresh na blacklist (`/auth/logout/`). Risco aceite: um XSS lê o refresh; mitigado por refresh de 1 dia, rotação, sem `v-html`. Rejeitado: refresh em cookie HttpOnly (mexia no backend e obrigava a CSRF).
- **Guard privado por omissão** — todas as rotas pedem sessão salvo `meta.public` (login, 404); esquecer o meta numa rota nova não a deixa aberta. `meta.papeis` restringe por papel (vai para `/sem-permissao`). O `next` só aceita caminhos internos (sem open redirect). A interface esconde; quem recusa é sempre a API.
- **Erros: `ApiError` lê o RFC 9457** — `detail` é a mensagem; `errors` (nos 400) dá os erros por campo, incluindo as linhas filhas (`linhas.1.servico`). `useFormErrors` põe-nos em cada `FormField` (ao lado do input, com `aria-describedby`) e o resto (409, 403, `non_field_errors`, API parada) numa mensagem geral.
- **Quatro estados num só componente (`StateView`)** — loading · error com «Tentar de novo» · empty · data; todos os ecrãs que carregam dados usam-no com o `useFetch` (só a resposta mais recente conta).
- **Pesquisa, filtros e página no URL (`useQueryParams`)** — F5, voltar atrás e partilhar o link mantêm o ecrã; mudar um filtro volta à página 1.
- **CORS em desenvolvimento, a mesma origem em produção** — em dev a SPA chama `VITE_API_URL` (`http://localhost:8000`) e a API autoriza só `http://localhost:5173` (`CORS_ALLOWED_ORIGINS`, já do M1). Sem `VITE_API_URL` o cliente usa caminhos relativos, que é o que o Nginx serve em produção (SPA e `/api/` na mesma origem, sem CORS). Rejeitado: proxy do Vite (só existe no `npm run dev` e esconde problemas de CORS).
- **Menu por papel num só sítio (`src/menu.ts`)** — cada ecrã acrescenta uma linha com os papéis que o veem, igual ao `meta.papeis` da rota.
- **Sem biblioteca de UI** — CSS simples em `main.css`; a aparência não é avaliada e cada dependência é mais uma coisa a explicar na defesa.

## M2 · F1 — consultas na SPA (Tiago)

- **Uma lista para os três papéis** — `/consultas` mostra o que a API devolve (o cliente as dos seus animais, o veterinário as suas, o gestor todas); só muda o título e o botão «Nova consulta» (cliente e gestor, os que a API deixa criar). Rejeitado: ecrãs por papel (o filtro já está na API, que é quem decide).
- **Nova consulta numa só chamada** — `POST /consultas/` com as `linhas`; a API cria tudo numa transação, por isso não há consultas a meio. Os erros das linhas chegam como `{"linhas": {"0": {"quantidade": [...]}}}` e aparecem ao lado da linha certa (`linhas.0.quantidade`). O 409 (horário ocupado) é uma mensagem geral com o `detail` da API. O total no formulário é só uma estimativa; o que conta é o da API.
- **Botões só a quem pode, a API decide** — «Marcar como realizada» ao veterinário (que só recebe as suas consultas) e ao gestor; «Cancelar» a quem vê a consulta marcada, desligado para o cliente a menos de 24 h, com a regra escrita. Os 400 e 409 das ações aparecem com a mensagem da API.
- **Datas: `datetime-local` em hora local, enviado em UTC** — `new Date(valor).toISOString()`; a API guarda em UTC e valida o horário na hora de Lisboa.

## M2 · Contributos do Nuno

- **As listas de catálogo e animais mantêm pesquisa/paginação no URL e reutilizam os estados e formulários comuns da SPA** — os filtros sobrevivem a F5 e os erros da API aparecem junto aos campos. Rejeitado: estado apenas em memória ou validação duplicada no frontend.
- **O ecrã de horários mostra os dados permitidos pela API e reserva ações ao gestor e ao veterinário dono** — clientes consultam; a API permanece como autoridade da permissão. Rejeitado: usar apenas esconder botões como controlo de acesso.
- **O dono vê a ação de pagamento apenas em consulta realizada que pertence a um dos seus animais** — a SPA confirma a relação na API antes de expor a ação; o endpoint continua a decidir autorização. Rejeitado: mostrar a ação indiscriminadamente e depender só do 403.
- **A gestão de pagamentos é um ecrã separado, restrito ao gestor** — distingue consulta de pagamentos das ações de confirmar/cancelar. Rejeitado: expor controlos de gestão a todos os papéis.
- **Filtros e paginação ficam no URL** — F5, voltar atrás e partilha do link preservam o ecrã. Rejeitado: estado de pesquisa apenas em memória.
- **A imagem backend inclui `factory-boy`, usado pelo comando de seed** — a demonstração funciona também na imagem final. Rejeitado: deixar o seed falhar por dependência exclusiva de desenvolvimento.
- **Nginx serve a SPA e encaminha `/api/` para Gunicorn** — frontend e API partilham origem na stack de produção. Rejeitado: expor a API numa origem separada.

## M2 · Ecrã do Tiago — registos clínicos

- **Escreve-se a partir da consulta** — «Escrever registo» aparece ao veterinário no detalhe de uma consulta realizada e na lista filtrada por essa consulta (`/registos/novo?consulta=7`); não há um `<select>` de consultas, porque o veterinário só pode escrever nas suas e só nas realizadas. Rejeitado: escolher a consulta no formulário (muitas opções inválidas).
- **Consulta não realizada: aviso antes e 409 depois** — o formulário lê a consulta e, se não estiver realizada, explica a regra e desliga o botão; se o estado mudar entretanto, o 409 da API aparece com o `detail` e uma ligação para a consulta.
- **O dono e o gestor só leem** — a interface só mostra «Escrever»/«Corrigir» ao veterinário (que só recebe os registos das suas consultas); a API devolve 403 ao PATCH do gestor e do dono.
- **Peso com vírgula** — o campo aceita «12,5» (como se escreve em PT) e envia o decimal `"12.5"`; o mínimo (0,01) valida-o a API e o erro aparece ao lado do campo.
- **Um formulário para escrever e corrigir** — `/registos/novo` faz `POST` e `/registos/:id/editar` faz `PATCH` com o que está gravado; a consulta de um registo não muda (é só de leitura na API).

## M2 · N3 — contentores de produção (Nuno)

- **Backend em imagem multi-stage com `uv sync --frozen` e Gunicorn, a correr como utilizador sem privilégios** — dependências repetíveis e servidor WSGI próprio; rejeitado: `runserver` em produção.
- **Nginx serve o `dist/` e encaminha `/api/` para o backend na mesma origem** — o fallback para `index.html` permite recarregar rotas Vue; rejeitado: CORS e um servidor público separado para a API.
- **As opções HTTPS vêm do ambiente e são seguras por omissão no `prod.py`** — `.env.example` desativa SSL, cookies Secure e HSTS apenas para o exercício local em HTTP; rejeitado: retirar as proteções do código para conseguir testar em localhost.

## M3 · frontend e operação local (Nuno)

- **Os componentes Vue são formatados com Prettier e verificados no CI** — templates legíveis e estilo uniforme sem depender de revisão visual; rejeitado: formatar apenas ficheiros novos ou à mão.
- **O backend corre `collectstatic` ao arrancar e partilha `STATIC_ROOT` com o Nginx** — o Nginx entrega `/static/` diretamente, incluindo os recursos do admin; rejeitado: enviar estáticos pelo Gunicorn em cada pedido.
- **O Nginx encaminha `/admin/` para o mesmo backend da API** — o Django admin fica na mesma origem e usa os estáticos publicados em `/static/`; rejeitado: expor uma segunda porta de administração.
- **A declaração de IA identifica ferramenta e uso por membro** — explicita onde Codex apoiou a análise, implementação, depuração e documentação das contribuições do Nuno; rejeitado: uma declaração coletiva sem atribuição.
- **O assistente M3 usa uma ferramenta de leitura no backend, com áreas selecionadas por pergunta** — inclui animais, consultas, horários, pagamentos, serviços, veterinários, perfil e registos clínicos; o gestor também pode consultar utilizadores. Cada área replica o âmbito de leitura da API: cliente nos próprios animais/consultas/pagamentos/registos, veterinário nos recursos ligados às suas consultas e horários, gestor nos dados de gestão. Rejeitado: o modelo escolher utilizador, tabela, lookup ou SQL.
- **A ferramenta é só de leitura e limita campos e resultados** — pesquisas textuais usam lookups fixos do Django ORM, resultados têm limites por área, e passwords, tokens e chaves nunca são devolvidos. Nenhum SQL construído pelo modelo é executado; rejeitado: dar ao modelo credenciais ou acesso direto à base de dados.
- **Registos clínicos só são enviados ao Gemini quando pedidos e dentro do âmbito do papel** — a SPA informa que dados autorizados podem ser processados pelo serviço externo; o modelo pode resumir, mas não diagnosticar nem prescrever. Rejeitado: incluir toda a informação clínica em cada pergunta.
- **A chave Gemini fica apenas no ambiente do backend e o endpoint tem limite de uso** — evita expor a credencial no browser e limita chamadas/custos; rejeitado: chamar Gemini diretamente pela SPA.
- **O modelo por omissão é `gemini-3.5-flash-lite`, configurável por `GEMINI_MODEL`** — é um modelo estável, de baixa latência e com function calling; `gemini-3.8-flash` e `gemini-4-hydrogen` responderam 503 no teste local. A indisponibilidade externa continua a ser apresentada como 503 ao utilizador.

### Pagamentos e horários (Nuno)

- **Um pagamento cancelado pode ser reaberto na mesma linha `OneToOne`** — a consulta continua bloqueada com `select_for_update`; o total é recalculado e o método e referência são renovados. Pagamentos pendentes ou pagos continuam a devolver 409. Rejeitado: criar um segundo pagamento ou deixar a consulta num beco sem saída.
- **A SPA lê `pagamento_estado` na resposta da consulta** — esconde «Pagar» quando o pagamento está pendente ou pago, enquanto o backend continua a validar cada pedido. Rejeitado: inferir o estado pelo histórico visual da página.
- **O schema dá um nome canónico ao enum do pagamento** — `estado` e `pagamento_estado` partilham a mesma enumeração; o override evita tipos duplicados e avisos na validação OpenAPI. Rejeitado: deixar o gerador criar nomes de colisão.
- **O ecrã Horários mantém testes explícitos para 403 e recuperação com Retry** — o comentário do professor no M2 elogiou os filtros, permissões e mensagens de erro, sem apontar uma falha funcional. Os novos testes protegem esses comportamentos; não registam uma correção inexistente.
- **`seed_big` evita instantes já ocupados por consultas fora da seed de volume** — a constraint única cobre qualquer estado exceto cancelada; o comando desloca apenas a ocorrência conflituosa um minuto. Rejeitado: apagar ou alterar consultas demonstrativas para conseguir gerar volume.
- **A comparação de `/pagamentos/` usa a mesma seed de 130 000 consultas e alterna apenas o índice** — mede 30 pedidos depois de três de aquecimento, sem misturar dados ou condições. Rejeitado: comparar números de volumes diferentes.

## M3 · operação e avisos por email (Tiago)

- **A peça assíncrona é o aviso por email ao dono quando a consulta é marcada, reagendada ou cancelada** — o SMTP é lento e falha, e quem marca não tem de esperar por ele. Rejeitado: a cache, porque na altura o Trabalho de Investigação não tinha um ganho conclusivo que justificasse manter a invalidação. As medições de 22/12/2026, no endpoint de animais, deram uma redução do p95 de 33 % com 99 % de acertos, abaixo dos 50 % previstos, e de 6 % com 80 %.
- **O `Aviso` grava-se na mesma transação da consulta e a tarefa Celery sai no `on_commit`** — uma marcação desfeita não avisa ninguém, e um aviso não se perde se a fila falhar. Rejeitado: chamar `delay()` dentro da transação (o worker podia ler antes do commit).
- **A tarefa é idempotente por estado: bloqueia a linha com `select_for_update` e só envia se estiver `pendente`** — a mesma tarefa entregue duas vezes, ou a dois workers, manda um email. Custo aceite: se o worker morrer entre o SMTP aceitar e o commit, o email repete-se. Rejeitado: marcar como enviado antes de enviar, que podia perder o aviso.
- **Cinco tentativas com espera crescente e uma tarefa periódica (5 min) que volta a pôr na fila os pendentes** — recupera de SMTP ou Redis em baixo sem intervenção. Rejeitado: fazer o pedido HTTP falhar por causa de um email.
- **A SPA pergunta `GET /consultas/{id}/avisos/` a cada 2 s, no máximo 30 s, enquanto houver pendentes** — o envio demora milissegundos e um GET chega. Rejeitado: WebSocket, que pedia ASGI e Channels para um só ecrã.
- **O Redis é também a cache partilhada em produção** — o limite de login vivia na memória de cada um dos 3 processos do Gunicorn, o que permitia até 30 tentativas por minuto em vez de 10. Custo: sem Redis o login responde 503 (fecha em vez de abrir sem limite).
- **`NUM_PROXIES=1` em produção** — sem isto o DRF identificava o cliente pelo `X-Forwarded-For` inteiro, e inventar um valor por pedido contornava o limite. Rejeitado: confiar no cabeçalho do cliente. Com mais um proxy à frente do Nginx, muda-se a variável.
- **As migrações correm no arranque do backend e o worker só arranca com ele saudável** — um clone limpo sobe com um comando. Rejeitado: `migrate` à mão. Com várias réplicas do backend passaria a um serviço próprio.
- **Todos os pedidos, incluindo `/api/health/`, são medidos e registados em JSON** — a decisão anterior excluía o health check para reduzir ruído, mas também escondia duração, queries e tempo na BD. O campo `healthcheck` permite distingui-lo e filtrá-lo na análise sem perder a medição; o custo aceite é uma linha adicional por verificação periódica. Rejeitado: ignorar o pedido antes da medição.
- **Sem access log do Gunicorn** — repetia em texto a linha JSON do `RequestLogMiddleware`; o worker usa a mesma configuração de logs. As mensagens de arranque (`migrate`, Gunicorn) continuam em texto.
- **Mailpit no `compose.prod.yaml`, só em `127.0.0.1:8025`** — a demonstração mostra o email sem o enviar a ninguém. Rejeitado: escrever o email no log, que ficava com dados pessoais.
- **Sem `REDIS_URL` (dev e testes) as tarefas correm no próprio processo** — os testes não precisam de Redis nem de worker.
- **O CI arranca o `compose.prod.yaml` e corre `scripts/smoke_prod.py`** — marca uma consulta pelo Nginx e espera pelo aviso enviado. Rejeitado: confiar só nos testes, que não veem os contentores.

### Valorização — PWA

- **O service worker guarda só os ficheiros do build, nunca `/api/`** — as respostas têm dados clínicos, que num computador partilhado ficariam no disco depois de a pessoa sair. Rejeitado: guardar as últimas consultas para ver offline.
- **Navegação pela rede primeiro, ficheiros de `/assets/` pela cache** — o HTML é sempre o atual; os assets mudam de nome quando mudam de conteúdo, por isso a cópia nunca fica desatualizada.
- **`pwa/sw.js` escrito à mão, com a lista e o hash preenchidos no build** — são cerca de 50 linhas, sem dependências novas, e explicam-se na defesa. Rejeitado: `vite-plugin-pwa`, que gera o service worker por nós.
- **Sem `skipWaiting`** — uma versão nova só entra quando se fecham os separadores da antiga, para não misturar ficheiros de duas versões.
- **Falhar a rede ao arrancar já não apaga o refresh token** — só o apaga uma recusa da API (400, 401 ou 403). Antes, abrir a aplicação sem rede obrigava a novo login.

### `python manage.py check --deploy` (settings de produção)

Com os valores por omissão do `prod.py` e uma chave longa não há avisos (o CI falha se aparecer algum). Com o `.env.example`, que serve para correr em `http://localhost`, ficam cinco:

- **W004 (HSTS)** — em HTTP local, o HSTS deixaria o browser a recusar `http://localhost`; por omissão são 30 dias.
- **W008 (redirecionar para HTTPS)** — não há certificado em localhost; por omissão está ligado.
- **W009 (`SECRET_KEY` fraca)** — a do exemplo é pública de propósito; num servidor gera-se uma aleatória.
- **W012 (cookie de sessão `Secure`)** — em HTTP o browser não enviaria o cookie e o admin não abria; por omissão está ligado.
- **W016 (cookie CSRF `Secure`)** — a mesma razão do W012.
