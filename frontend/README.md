# Frontend — SPA Vue 3 + TypeScript

A SPA da clínica sobre a API em `/api/v1/`. Ver as decisões em `../docs/decisions.md` (secção M2).

## Desenvolvimento

```sh
# na raiz: a API em http://localhost:8000 (docker compose up -d; uv run manage.py runserver)
cd frontend
cp .env.example .env      # VITE_API_URL=http://localhost:8000
npm ci
npm run dev               # http://localhost:5173 (a API autoriza esta origem por CORS)
```

## Comandos

| Comando | O quê |
| --- | --- |
| `npm run gen:api` | regenera `src/api/schema.d.ts` a partir de `../schema.yaml` (depois de mudar a API) |
| `npm run type-check` | `vue-tsc` em modo strict |
| `npm run lint` | oxlint + ESLint |
| `npm run test:unit -- --run` | testes Vitest |
| `npm run build` | type-check + build de produção para `dist/` |

## Estrutura

- `src/api/` — cliente tipado (`client.ts`: Bearer, renovação uma vez no 401, `ApiError` RFC 9457) e o `schema.d.ts` gerado.
- `src/stores/auth.ts` — sessão (access em memória, refresh em `localStorage`, papel do `/me/`).
- `src/router/` — uma rota por ecrã; guard privado por omissão, com `meta.papeis`.
- `src/menu.ts` — itens do menu por papel.
- `src/components/` — `StateView` (loading · error/Retry · empty · data), `FormField` (erros da API ao lado do campo), `PaginacaoLista`.
- `src/composables/` — `useFetch`, `useFormErrors`, `useQueryParams` (pesquisa, filtros e página no URL).
