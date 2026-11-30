/**
 * Simulación de la gestión de usuarios para ver W-13 en desarrollo (ST-UI-03).
 *
 * Solo se activa con `VITE_MOCK_ADMIN=true` (ver `mocks/browser.ts`): entra como un
 * administrador ficticio y responde `GET` y `PATCH /admin/users'. Sin esa variable el modo
 * desarrollo no cambia. Las pruebas no la usan: registran sus propios handlers.
 * Todos los datos son ficticios.
 */
import { http, HttpResponse } from 'msw'
import type { components } from '@/api/schema'

type AdminUser = components['schemas']['AdminUser']

const ADMIN_ID = '0192f0c4-0000-7000-8000-0000000000ad'
const CUENTA_PROTEGIDA_ID = '0192f0c4-0000-7000-8000-000000000409'

/** Base64url de un texto UTF-8, como lo espera `decodeJwtPayload`. */
function base64url(texto: string): string {
  const bytes = new TextEncoder().encode(texto)
  const binario = Array.from(bytes, (b) => String.fromCharCode(b)).join('')
  return btoa(binario).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

/** Token sin firma real: la web solo lee el rol y el nombre del payload. */
const TOKEN_ADMIN = [
  base64url(JSON.stringify({ alg: 'none', typ: 'JWT' })),
  base64url(JSON.stringify({ sub: ADMIN_ID, role: 'admin', full_name: 'Admin de Prueba' })),
  'mock',
].join('.')

interface UsuarioSimulado extends AdminUser {
  /** Código completo, solo para la búsqueda exacta; la API nunca lo devuelve. */
  codigo: string
}

const usuarios: UsuarioSimulado[] = [
  {
    id: ADMIN_ID,
    email: 'admin@universidad.edu.co',
    full_name: 'Admin de Prueba',
    student_code_masked: '********',
    codigo: '',
    role: 'admin',
    status: 'active',
    created_at: '2026-11-02T14:00:00Z',
  },
  {
    id: '0192f0c4-0000-7000-8000-000000000001',
    email: 'ana.perez@universidad.edu.co',
    full_name: 'Ana Pérez',
    student_code_masked: '2021****34',
    codigo: '2021001234',
    role: 'student',
    status: 'active',
    created_at: '2026-11-20T15:00:00Z',
  },
  {
    id: '0192f0c4-0000-7000-8000-000000000002',
    email: 'luis.gomez@universidad.edu.co',
    full_name: 'Luis Gómez',
    student_code_masked: '2022****07',
    codigo: '2022004507',
    role: 'student',
    status: 'blocked',
    created_at: '2026-11-18T10:30:00Z',
  },
  {
    id: '0192f0c4-0000-7000-8000-000000000003',
    email: 'sara.rios@universidad.edu.co',
    full_name: 'Sara Ríos',
    student_code_masked: '2024****51',
    codigo: '2024007751',
    role: 'student',
    status: 'pending_verification',
    created_at: '2026-11-27T09:10:00Z',
  },
  {
    // Cualquier cambio sobre esta cuenta responde 409, para ver el error en el diálogo.
    id: CUENTA_PROTEGIDA_ID,
    email: 'protegida@universidad.edu.co',
    full_name: 'Cuenta protegida',
    student_code_masked: '2020****99',
    codigo: '2020000099',
    role: 'student',
    status: 'active',
    created_at: '2026-11-01T08:00:00Z',
  },
]

/** Buscar este correo simula una caída de la API, para ver el error de carga. */
const CORREO_ERROR = 'error@universidad.edu.co'

/** Lo que devuelve la API: sin el código completo. */
function publico(usuario: UsuarioSimulado): AdminUser {
  return {
    id: usuario.id,
    email: usuario.email,
    full_name: usuario.full_name,
    student_code_masked: usuario.student_code_masked,
    role: usuario.role,
    status: usuario.status,
    created_at: usuario.created_at,
  }
}

export const adminUsersHandlers = [
  http.post('*/api/v1/auth/refresh', () =>
    HttpResponse.json(
      { access_token: TOKEN_ADMIN, token_type: 'bearer', expires_in: 600 },
      { headers: { 'Cache-Control': 'no-store' } },
    ),
  ),

  http.get('*/api/v1/me', () => HttpResponse.json(publico(usuarios[0]!))),

  http.get('*/api/v1/admin/users', ({ request }) => {
    const url = new URL(request.url)
    const email = url.searchParams.get('email')?.trim().toLowerCase()
    const codigo = url.searchParams.get('student_code')?.trim()
    if (email === CORREO_ERROR) {
      return HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Error interno',
          status: 500,
          code: 'INTERNAL_ERROR',
          detail: 'Inténtalo de nuevo en unos minutos.',
        },
        { status: 500 },
      )
    }
    const limit = Number(url.searchParams.get('limit') ?? 20)
    const offset = Number(url.searchParams.get('offset') ?? 0)
    const filtrados = usuarios.filter(
      (u) => (!email || u.email === email) && (!codigo || u.codigo === codigo),
    )
    return HttpResponse.json({
      items: filtrados.slice(offset, offset + limit).map(publico),
      total: filtrados.length,
      limit,
      offset,
    })
  }),

  http.patch('*/api/v1/admin/users/:id', async ({ params, request }) => {
    const usuario = usuarios.find((u) => u.id === params.id)
    if (!usuario) {
      return HttpResponse.json(
        {
          type: 'about:blank',
          title: 'No encontrado',
          status: 404,
          code: 'NOT_FOUND',
          detail: 'El usuario no existe.',
        },
        { status: 404 },
      )
    }
    const cambios = (await request.json()) as components['schemas']['UserPatch']
    const autocambio =
      usuario.id === ADMIN_ID &&
      ((cambios.role && cambios.role !== 'admin') ||
        (cambios.status && cambios.status !== 'active'))
    if (autocambio || usuario.id === CUENTA_PROTEGIDA_ID) {
      return HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Conflicto',
          status: 409,
          code: 'CONFLICT',
          detail: 'No puedes quitarte el rol ni desactivar tu propia cuenta.',
        },
        { status: 409 },
      )
    }
    Object.assign(usuario, cambios)
    return HttpResponse.json(publico(usuario))
  }),
]
