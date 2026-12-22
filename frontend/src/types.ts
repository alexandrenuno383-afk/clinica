// Tipos da API: só aliases dos tipos gerados do schema.yaml (npm run gen:api).
// Nenhum tipo da API é escrito à mão: se um campo mudar na API, o type-check falha.
// Readable<> é a forma do objeto numa resposta (sem os campos writeOnly);
// Writable<> é a forma do corpo de um pedido (sem os campos readOnly).
import type { components, Readable, Writable } from '@/api/schema'

type Schemas = components['schemas']

export type Me = Readable<Schemas['Me']>
// 'cliente' | 'veterinario' | 'gestor'
export type Papel = Schemas['PapelEnum']
export type Animal = Readable<Schemas['Animal']>
export type Veterinario = Readable<Schemas['Veterinario']>
export type Servico = Readable<Schemas['Servico']>
export type Utilizador = Readable<Schemas['Utilizador']>
export type EspecieAnimal = Schemas['EspecieEnum']
export type EspecialidadeVeterinaria = Schemas['EspecialidadeEnum']
// total e preços são string ("35.00"): o DRF serializa DecimalField assim para não perder precisão.
export type Consulta = Readable<Schemas['Consulta']>
export type LinhaConsulta = Readable<Schemas['LinhaConsulta']>
export type ConsultaCriar = Writable<Schemas['ConsultaCriar']>
export type ConsultaEstado = Schemas['ConsultaEstadoEnum']
export type Aviso = Readable<Schemas['Aviso']>
export type RegistoClinico = Readable<Schemas['RegistoClinico']>
export type RegistoClinicoEscrita = Writable<Schemas['RegistoClinico']>
export type Horario = Readable<Schemas['Horario']>
export type DiaSemana = Schemas['DiaSemanaEnum']

// O DRF gera um Paginated*List por modelo; esta é a forma comum, genérica.
export type Paginated<T> = Omit<Readable<Schemas['PaginatedConsultaList']>, 'results'> & {
  results: T[]
}

export type Pagamento = Readable<Schemas['Pagamento']>
export type EstadoPagamento = Schemas['PagamentoEstadoEnum']
export type MetodoPagamento = Schemas['MetodoEnum']
