/**
 * Gestión de usuarios del panel (ST-UI-03, HU-26, RF-ADM-08).
 *
 * Usa el cliente `api` tipado desde el contrato (`GET /admin/users` y `PATCH /admin/users/{id}`),
 * con refresh de token y errores RFC 9457: los fallos llegan como ApiError.
 */
import { api } from '@/api/client'
import type { components } from '@/api/schema'

export type AdminUser = components['schemas']['AdminUser']
export type AdminUsersPage = components['schemas']['AdminUsersPage']
export type UserPatch = components['schemas']['UserPatch']
export type UserRole = AdminUser['role']
export type UserStatus = AdminUser['status']

/** Tamaño de página por defecto: el mismo de la API. */
export const USERS_PAGE_SIZE = 20

export interface AdminUsersQuery {
  /** Correo exacto. La API lo recorta y lo pasa a minúsculas. */
  email?: string
  /** Código estudiantil exacto. */
  student_code?: string
  limit?: number
  offset?: number
}

/** Lista usuarios; con correo o código hace una búsqueda exacta (RF-ADM-08). */
export async function getAdminUsers(query: AdminUsersQuery = {}): Promise<AdminUsersPage> {
  const { data } = await api.GET('/api/v1/admin/users', {
    params: {
      query: {
        email: query.email?.trim() || undefined,
        student_code: query.student_code?.trim() || undefined,
        limit: query.limit ?? USERS_PAGE_SIZE,
        offset: query.offset ?? 0,
      },
    },
  })
  if (!data) {
    throw new Error('No se recibió la lista de usuarios.')
  }
  return data
}

/**
 * Cambia el rol o el estado de un usuario. Bloquear revoca sus sesiones web y cierra su
 * acceso activo (RN-12); activar una cuenta pendiente es la activación manual (RF-AUT-04).
 * La API rechaza con 409 que un administrador se cambie a sí mismo.
 */
export async function updateAdminUser(userId: string, patch: UserPatch): Promise<AdminUser> {
  const { data } = await api.PATCH('/api/v1/admin/users/{id}', {
    params: { path: { id: userId } },
    body: patch,
  })
  if (!data) {
    throw new Error('No se recibió el usuario actualizado.')
  }
  return data
}
