/// <reference types="vite/client" />

interface ImportMetaEnv {
  /**
   * Origem da API Django, sem barra final (ex.: http://localhost:8000).
   * Vazio ou ausente = a mesma origem da SPA (produção, atrás do Nginx).
   */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
