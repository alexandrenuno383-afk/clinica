import type { RouteLocationRaw } from 'vue-router'
import type { Papel } from '@/types'

export interface ItemMenu {
  label: string
  to: RouteLocationRaw
  /** Papéis que veem o item; sem a lista, todos os que têm sessão. */
  papeis?: Papel[]
}

/**
 * Itens do menu, por ordem. Cada ecrã novo acrescenta aqui a sua linha (e a rota
 * em router/index.ts com os mesmos `papeis` no meta, para o guard também recusar).
 */
export const MENU: ItemMenu[] = [
  { label: 'Início', to: { name: 'inicio' } },
  // N1 (Nuno): consulta de animais, serviços e veterinários.
  { label: 'Animais', to: { name: 'animais' } },
  { label: 'Serviços', to: { name: 'servicos' } },
  { label: 'Veterinários', to: { name: 'veterinarios' } },
  // F1 (Tiago): consultas
  { label: 'Consultas', to: { name: 'consultas' } },
  { label: 'Assistente IA', to: { name: 'assistente' } },
  { label: 'Nova consulta', to: { name: 'consulta-nova' }, papeis: ['cliente', 'gestor'] },
  // N2 (Nuno): leitura para os papéis aceites pela API; gestão só para o gestor.
  { label: 'Pagamentos', to: { name: 'pagamentos' } },
  { label: 'Gerir pagamentos', to: { name: 'pagamentos-gestao' }, papeis: ['gestor'] },
  // Ecrã do Tiago: registos clínicos (o veterinário escreve; o dono e o gestor leem)
  { label: 'Registos clínicos', to: { name: 'registos' } },
  // N5 (Nuno): todos consultam; só veterinário e gestor alteram horários.
  { label: 'Horários', to: { name: 'horarios' } },
]

/** Os itens que um papel vê. A interface esconde; quem recusa é sempre a API. */
export function menuPara(papel: Papel | null): ItemMenu[] {
  if (!papel) return []
  return MENU.filter((item) => !item.papeis || item.papeis.includes(papel))
}
