# Decisões · Decisions

PT: uma linha por decisão — o quê, porquê, alternativa rejeitada. Cresce ficha a ficha; o M1/M2/M3 avaliam este ficheiro.
EN: one line per decision — what, why, rejected alternative. Grows ficha by ficha; M1/M2/M3 grade this file.

## Esqueleto · Skeleton

- **`AUTH_USER_MODEL = "accounts.User"` desde o dia zero** — trocar depois da primeira migração obriga a reescrever o histórico; um `AbstractUser` vazio não custa nada. · Declared on day zero; swapping later means rewriting migration history; an empty `AbstractUser` is free.
- **Settings por ambiente (`base/dev/test/prod`) com `django-environ`** — o mesmo código em todos os ambientes, só as variáveis mudam (12-factor); segredos fora do git. · Same code everywhere, only env vars change; secrets stay out of git.
- **`/api/health/` devolve 503, não 500, com a base de dados em baixo** — é o código que um load balancer lê como "tira esta instância de rotação". · 503 is what a load balancer reads as "take this instance out of rotation".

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
