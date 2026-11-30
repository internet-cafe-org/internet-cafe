/**
 * ST-UI-03 · W-13 Usuarios (HU-26, RF-ADM-08): servicio y pantalla con la API simulada.
 *
 * Los handlers se registran aquí con `server.use` para no modificar los mocks compartidos.
 * Los datos son ficticios.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { http, HttpResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory } from 'vue-router'

import App from '../App.vue'
import { server } from '../mocks/server'
import { createAppRouter } from '../router'
import { getAdminUsers, updateAdminUser, type AdminUser } from '../services/adminUsers'
import { useSessionStore } from '../stores/session'

const API_URL = 'http://localhost:8000'
const ADMIN_ID = '11111111-1111-4111-8111-111111111111'
const STUDENT_ID = '22222222-2222-4222-8222-222222222222'
const BLOCKED_ID = '33333333-3333-4333-8333-333333333333'
const PENDING_ID = '44444444-4444-4444-8444-444444444444'
const OTHER_ADMIN_ID = '55555555-5555-4555-8555-555555555555'

type Body = Record<string, unknown>
type Problem = { status: number; code: string; detail: string }

/** Usuario simulado con su código completo, que solo usa el mock para buscar. */
type MockUser = AdminUser & { code: string }

let listQueries: URLSearchParams[]
let patchBodies: { id: string; body: Body }[]
let mounted: VueWrapper | null = null

function user(overrides: Partial<MockUser> = {}): MockUser {
  return {
    id: STUDENT_ID,
    email: 'ana.perez@test.invalid',
    full_name: 'Ana Pérez',
    student_code_masked: '2021****34',
    code: '2021001234',
    role: 'student',
    status: 'active',
    created_at: '2026-11-20T15:00:00Z',
    ...overrides,
  }
}

const ADMIN = user({
  id: ADMIN_ID,
  email: 'admin@test.invalid',
  full_name: 'Admin de Prueba',
  student_code_masked: '********',
  code: '',
  role: 'admin',
})
const BLOCKED = user({
  id: BLOCKED_ID,
  email: 'luis.gomez@test.invalid',
  full_name: 'Luis Gómez',
  student_code_masked: '2022****07',
  code: '2022004507',
  status: 'blocked',
})
const PENDING = user({
  id: PENDING_ID,
  email: 'sara.rios@test.invalid',
  full_name: 'Sara Ríos',
  student_code_masked: '2024****51',
  code: '2024007751',
  status: 'pending_verification',
})
const OTHER_ADMIN = user({
  id: OTHER_ADMIN_ID,
  email: 'otro.admin@test.invalid',
  full_name: 'Otro Admin',
  student_code_masked: '********',
  code: '',
  role: 'admin',
})

function publicUser({ code: _code, ...rest }: MockUser): AdminUser {
  void _code
  return rest
}

interface BackendOptions {
  /** Total que informa la API sin filtro (para probar la paginación). */
  total?: number
  /** Error que devuelve el PATCH. */
  patchError?: Problem
  /** Si se define, GET /me falla con ese estado. */
  meStatus?: number
  /** Cuántas veces falla GET /admin/users antes de responder bien. */
  listFailures?: number
}

/** Registra la API de usuarios: lista (filtra por correo o código exactos), perfil y edición. */
function useBackend(initial: MockUser[] = [ADMIN, user()], options: BackendOptions = {}) {
  const items = initial.map((u) => ({ ...u }))
  let failuresLeft = options.listFailures ?? 0
  server.use(
    http.get(`${API_URL}/api/v1/me`, () => {
      if (options.meStatus) {
        return HttpResponse.json(
          { type: 'about:blank', title: 'Error', status: options.meStatus, code: 'INTERNAL_ERROR' },
          { status: options.meStatus },
        )
      }
      return HttpResponse.json({ ...publicUser(ADMIN), id: ADMIN_ID })
    }),
    http.get(`${API_URL}/api/v1/admin/users`, ({ request }) => {
      const params = new URL(request.url).searchParams
      listQueries.push(params)
      if (failuresLeft > 0) {
        failuresLeft -= 1
        return HttpResponse.json(
          {
            type: 'about:blank',
            title: 'Error',
            status: 500,
            code: 'INTERNAL_ERROR',
            detail: 'El servidor no respondió.',
          },
          { status: 500 },
        )
      }
      const email = params.get('email')
      const code = params.get('student_code')
      const filtered = items.filter(
        (u) => (!email || u.email === email) && (!code || u.code === code),
      )
      const offset = Number(params.get('offset'))
      const limit = Number(params.get('limit'))
      const page =
        options.total && !email && !code ? filtered : filtered.slice(offset, offset + limit)
      return HttpResponse.json({
        items: page.map(publicUser),
        total: email || code ? filtered.length : (options.total ?? filtered.length),
        limit,
        offset,
      })
    }),
    http.patch(`${API_URL}/api/v1/admin/users/:id`, async ({ params, request }) => {
      const body = (await request.json()) as Body
      patchBodies.push({ id: String(params.id), body })
      if (options.patchError) {
        return HttpResponse.json(
          { type: 'about:blank', title: 'Conflicto', ...options.patchError },
          { status: options.patchError.status },
        )
      }
      const current = items.find((u) => u.id === params.id)
      if (!current) return HttpResponse.json({}, { status: 404 })
      Object.assign(current, body)
      return HttpResponse.json(publicUser(current))
    }),
  )
}

async function open(): Promise<VueWrapper> {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().setUser('Admin de Prueba', 'admin')
  const router = createAppRouter(createMemoryHistory())
  await router.push('/admin/users')
  mounted = mount(App, { global: { plugins: [pinia, router] }, attachTo: document.body })
  await flushPromises()
  await vi.waitFor(() => expect(mounted!.find('[data-test="loading"]').exists()).toBe(false))
  return mounted
}

const get = (wrapper: VueWrapper, name: string) => wrapper.get(`[data-test="${name}"]`)
const row = (wrapper: VueWrapper, id: string) => wrapper.get(`tr[data-user-id="${id}"]`)

/** Parámetros de la última consulta a GET /admin/users. */
function lastQuery(): URLSearchParams {
  const query = listQueries[listQueries.length - 1]
  if (!query) throw new Error('No hubo ninguna consulta a /admin/users')
  return query
}

async function confirm(wrapper: VueWrapper) {
  await get(wrapper, 'confirm').trigger('click')
  await vi.waitFor(() => expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false))
}

beforeEach(() => {
  listQueries = []
  patchBodies = []
})

afterEach(() => {
  mounted?.unmount()
  mounted = null
})

describe('Servicio adminUsers', () => {
  it('busca con el dato exacto recortado y la página por defecto', async () => {
    useBackend()

    await getAdminUsers({ email: '  ana.perez@test.invalid  ' })

    expect(lastQuery().get('email')).toBe('ana.perez@test.invalid')
    expect(lastQuery().has('student_code')).toBe(false)
    expect(lastQuery().get('limit')).toBe('20')
    expect(lastQuery().get('offset')).toBe('0')
  })

  it('edita enviando solo el campo que cambia', async () => {
    useBackend()

    const updated = await updateAdminUser(STUDENT_ID, { status: 'blocked' })

    expect(patchBodies).toEqual([{ id: STUDENT_ID, body: { status: 'blocked' } }])
    expect(updated.status).toBe('blocked')
  })
})

describe('UsersView (W-13): lista y búsqueda', () => {
  it('lista usuarios con el código enmascarado, el rol, el estado y la fecha en hora de Bogotá', async () => {
    useBackend()
    const wrapper = await open()

    const alumno = row(wrapper, STUDENT_ID)
    expect(alumno.text()).toContain('Ana Pérez')
    expect(alumno.text()).toContain('2021****34')
    expect(alumno.text()).toContain('Estudiante')
    expect(alumno.text()).toContain('Activo')
    // 15:00 UTC = 10:00 en Bogotá
    expect(alumno.text()).toContain('20/11/2026, 10:00')
    expect(get(wrapper, 'pagination').text()).toContain('Mostrando 1–2 de 2')
  })

  it('no repite la miga de pan del layout', async () => {
    useBackend()
    const wrapper = await open()

    expect(wrapper.find('.users-page .breadcrumb').exists()).toBe(false)
  })

  it('muestra el estado vacío cuando no hay usuarios, sin pasar por "sin usuarios" mientras carga', async () => {
    useBackend([])
    const wrapper = await open()

    expect(get(wrapper, 'empty').text()).toContain('Todavía no hay usuarios registrados.')
    expect(wrapper.find('[data-test="clear-search"]').exists()).toBe(false)
  })

  it('acepta un correo incompleto (sin @) y busca sin que el navegador lo bloquee', async () => {
    useBackend()
    const wrapper = await open()

    expect(wrapper.get('form').attributes('novalidate')).toBeDefined()
    await get(wrapper, 'search-text').setValue('ana.perez')
    await wrapper.get('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.find('[data-test="empty"]').exists()).toBe(true))

    expect(lastQuery().get('email')).toBe('ana.perez')
    expect(get(wrapper, 'empty').text()).toContain('ningún usuario con ese dato exacto')
  })

  it('"Limpiar búsqueda" vuelve a cargar la lista completa', async () => {
    useBackend()
    const wrapper = await open()
    await get(wrapper, 'search-text').setValue('nadie@test.invalid')
    await wrapper.get('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.find('[data-test="clear-search"]').exists()).toBe(true))

    await get(wrapper, 'clear-search').trigger('click')
    await vi.waitFor(() =>
      expect(wrapper.find(`tr[data-user-id="${STUDENT_ID}"]`).exists()).toBe(true),
    )

    expect(lastQuery().has('email')).toBe(false)
    expect((get(wrapper, 'search-text').element as HTMLInputElement).value).toBe('')
  })

  it('busca por código cuando se elige ese campo', async () => {
    useBackend([ADMIN, user(), BLOCKED])
    const wrapper = await open()

    await get(wrapper, 'search-field').setValue('student_code')
    await get(wrapper, 'search-text').setValue('2022004507')
    await wrapper.get('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.findAll('tbody tr')).toHaveLength(1))

    expect(lastQuery().get('student_code')).toBe('2022004507')
    expect(lastQuery().has('email')).toBe(false)
    expect(row(wrapper, BLOCKED_ID).text()).toContain('Luis Gómez')
  })

  it('muestra el error de carga y "Reintentar" vuelve a pedir la lista', async () => {
    useBackend([ADMIN, user()], { listFailures: 1 })
    const wrapper = await open()

    expect(get(wrapper, 'load-error').text()).toContain('El servidor no respondió.')
    await get(wrapper, 'retry').trigger('click')
    await vi.waitFor(() =>
      expect(wrapper.find(`tr[data-user-id="${STUDENT_ID}"]`).exists()).toBe(true),
    )

    expect(wrapper.find('[data-test="load-error"]').exists()).toBe(false)
  })

  it('pagina de 20 en 20: Siguiente, Anterior, última página y reinicio al buscar', async () => {
    useBackend([ADMIN, user()], { total: 45 })
    const wrapper = await open()

    expect(get(wrapper, 'prev').attributes('disabled')).toBeDefined()
    await get(wrapper, 'next').trigger('click')
    await flushPromises()
    expect(lastQuery().get('offset')).toBe('20')

    await get(wrapper, 'next').trigger('click')
    await flushPromises()
    expect(lastQuery().get('offset')).toBe('40')
    expect(get(wrapper, 'next').attributes('disabled')).toBeDefined()

    await get(wrapper, 'prev').trigger('click')
    await flushPromises()
    expect(lastQuery().get('offset')).toBe('20')

    await get(wrapper, 'search-text').setValue('ana.perez@test.invalid')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(lastQuery().get('offset')).toBe('0')
  })
})

describe('UsersView (W-13): acciones', () => {
  it('bloquea solo después de confirmar y avisa que corta el acceso', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    const dialog = get(wrapper, 'dialog')
    expect(dialog.text()).toContain('¿Bloquear esta cuenta?')
    expect(dialog.text()).toContain('Se cerrarán sus sesiones web y su acceso activo')
    expect(dialog.text()).toContain('Acción auditada. Esc o «Cancelar» cierran sin cambios.')
    expect(patchBodies).toEqual([])

    await confirm(wrapper)

    expect(patchBodies).toEqual([{ id: STUDENT_ID, body: { status: 'blocked' } }])
    expect(row(wrapper, STUDENT_ID).text()).toContain('Bloqueado')
    expect(get(wrapper, 'success').text()).toContain('La cuenta quedó bloqueada.')
  })

  it('desbloquea una cuenta bloqueada', async () => {
    useBackend([ADMIN, BLOCKED])
    const wrapper = await open()

    await row(wrapper, BLOCKED_ID).get('[data-test="unblock"]').trigger('click')
    await confirm(wrapper)

    expect(patchBodies).toEqual([{ id: BLOCKED_ID, body: { status: 'active' } }])
    expect(row(wrapper, BLOCKED_ID).text()).toContain('Activo')
  })

  it('activa a mano una cuenta pendiente de verificación (RF-AUT-04)', async () => {
    useBackend([ADMIN, PENDING])
    const wrapper = await open()

    await row(wrapper, PENDING_ID).get('[data-test="activate"]').trigger('click')
    expect(get(wrapper, 'dialog').text()).toContain('activación manual')
    await confirm(wrapper)

    expect(patchBodies).toEqual([{ id: PENDING_ID, body: { status: 'active' } }])
    expect(row(wrapper, PENDING_ID).text()).toContain('Activo')
    expect(row(wrapper, PENDING_ID).find('[data-test="activate"]').exists()).toBe(false)
  })

  it('da el rol de administrador a un estudiante', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="make-admin"]').trigger('click')
    await confirm(wrapper)

    expect(patchBodies).toEqual([{ id: STUDENT_ID, body: { role: 'admin' } }])
    expect(row(wrapper, STUDENT_ID).text()).toContain('Administrador')
  })

  it('quita el rol a otro administrador', async () => {
    useBackend([ADMIN, OTHER_ADMIN])
    const wrapper = await open()

    await row(wrapper, OTHER_ADMIN_ID).get('[data-test="make-student"]').trigger('click')
    await confirm(wrapper)

    expect(patchBodies).toEqual([{ id: OTHER_ADMIN_ID, body: { role: 'student' } }])
    expect(row(wrapper, OTHER_ADMIN_ID).text()).toContain('Estudiante')
  })

  it('los botones de fila nombran al usuario para el lector de pantalla', async () => {
    useBackend([ADMIN, user(), PENDING])
    const wrapper = await open()

    expect(row(wrapper, STUDENT_ID).get('[data-test="block"]').attributes('aria-label')).toBe(
      'Bloquear a Ana Pérez',
    )
    expect(row(wrapper, STUDENT_ID).get('[data-test="make-admin"]').attributes('aria-label')).toBe(
      'Hacer administrador a Ana Pérez',
    )
    expect(row(wrapper, PENDING_ID).get('[data-test="activate"]').attributes('aria-label')).toBe(
      'Activar a Sara Ríos',
    )
  })

  it('no deja que el administrador se bloquee ni se quite el rol', async () => {
    useBackend()
    const wrapper = await open()

    const propio = row(wrapper, ADMIN_ID)
    expect(propio.text()).toContain('Tu cuenta')
    expect(propio.get('[data-test="block"]').attributes('disabled')).toBeDefined()
    expect(propio.get('[data-test="make-student"]').attributes('disabled')).toBeDefined()
    expect(
      row(wrapper, STUDENT_ID).get('[data-test="block"]').attributes('disabled'),
    ).toBeUndefined()
  })

  it('si GET /me falla, la fila propia queda habilitada y el 409 de la API se muestra en el diálogo', async () => {
    useBackend([ADMIN, user()], {
      meStatus: 500,
      patchError: {
        status: 409,
        code: 'CONFLICT',
        detail: 'No puedes quitarte el rol ni desactivar tu propia cuenta.',
      },
    })
    const wrapper = await open()

    const bloquear = row(wrapper, ADMIN_ID).get('[data-test="block"]')
    expect(bloquear.attributes('disabled')).toBeUndefined()
    await bloquear.trigger('click')
    await get(wrapper, 'confirm').trigger('click')
    await vi.waitFor(() =>
      expect(get(wrapper, 'dialog').text()).toContain('No puedes quitarte el rol'),
    )

    expect(row(wrapper, ADMIN_ID).text()).toContain('Activo')
  })
})

describe('UsersView (W-13): diálogo accesible', () => {
  it('describe el diálogo, pone el foco en "Cancelar" e inhabilita el fondo', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    await flushPromises()

    const dialog = get(wrapper, 'dialog')
    expect(dialog.attributes('aria-describedby')).toBe('user-dialog-user user-dialog-detail')
    expect(document.getElementById('user-dialog-detail')?.textContent).toContain(
      'Se cerrarán sus sesiones web',
    )
    expect(document.activeElement).toBe(get(wrapper, 'cancel').element)
    expect(wrapper.get('.table-card').attributes('inert')).toBeDefined()
  })

  it('Tab y Shift+Tab no salen del diálogo', async () => {
    useBackend()
    const wrapper = await open()
    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    await flushPromises()
    const cancel = get(wrapper, 'cancel').element as HTMLElement
    const confirmButton = get(wrapper, 'confirm').element as HTMLElement

    confirmButton.focus()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', cancelable: true }))
    expect(document.activeElement).toBe(cancel)

    cancel.focus()
    document.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, cancelable: true }),
    )
    expect(document.activeElement).toBe(confirmButton)
  })

  it('Cancelar y Escape cierran sin cambios, devuelven el foco al botón y liberan el fondo', async () => {
    useBackend()
    const wrapper = await open()
    const makeAdmin = row(wrapper, STUDENT_ID).get('[data-test="make-admin"]')
    const block = row(wrapper, STUDENT_ID).get('[data-test="block"]')

    await makeAdmin.trigger('click')
    await get(wrapper, 'cancel').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false)
    expect(document.activeElement).toBe(makeAdmin.element)

    await block.trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false)
    expect(document.activeElement).toBe(block.element)
    expect(wrapper.get('.table-card').attributes('inert')).toBeUndefined()

    expect(patchBodies).toEqual([])
  })

  it('tras confirmar el bloqueo, el foco vuelve a la fila (el botón cambió a "Desbloquear")', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    await confirm(wrapper)
    await flushPromises()

    const fila = row(wrapper, STUDENT_ID).element
    expect(fila.contains(document.activeElement)).toBe(true)
  })
})
