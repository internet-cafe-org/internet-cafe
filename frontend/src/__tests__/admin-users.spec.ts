/**
 * ST-UI-03 · W-13 Usuarios (HU-26, RF-ADM-08): servicio y pantalla con la API simulada.
 *
 * Los handlers se registran aquí con `server.use` para no modificar los mocks compartidos.
 * Los datos son ficticios.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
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

type Body = Record<string, unknown>

let listQueries: URLSearchParams[]
let patchBodies: { id: string; body: Body }[]

function user(overrides: Partial<AdminUser> = {}): AdminUser {
  return {
    id: STUDENT_ID,
    email: 'ana.perez@test.invalid',
    full_name: 'Ana Pérez',
    student_code_masked: '2021****34',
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
  role: 'admin',
})

/** Registra la API de usuarios: lista, perfil propio y edición. */
function useBackend(
  items: AdminUser[] = [ADMIN, user()],
  options: { total?: number; patchError?: { status: number; code: string; detail: string } } = {},
) {
  server.use(
    http.get(`${API_URL}/api/v1/me`, () =>
      HttpResponse.json({
        id: ADMIN_ID,
        full_name: 'Admin de Prueba',
        email: 'admin@test.invalid',
        student_code_masked: '********',
        role: 'admin',
        status: 'active',
      }),
    ),
    http.get(`${API_URL}/api/v1/admin/users`, ({ request }) => {
      const params = new URL(request.url).searchParams
      listQueries.push(params)
      const email = params.get('email')
      const filtered = email ? items.filter((u) => u.email === email) : items
      return HttpResponse.json({
        items: filtered,
        total: email ? filtered.length : (options.total ?? filtered.length),
        limit: Number(params.get('limit')),
        offset: Number(params.get('offset')),
      })
    }),
    http.patch(`${API_URL}/api/v1/admin/users/:id`, async ({ params, request }) => {
      const body = (await request.json()) as Body
      patchBodies.push({ id: String(params.id), body })
      if (options.patchError) {
        return HttpResponse.json(
          { type: 'about:blank', title: 'Conflicto', ...options.patchError },
          {
            status: options.patchError.status,
            headers: { 'Content-Type': 'application/problem+json' },
          },
        )
      }
      const current = items.find((u) => u.id === params.id) ?? user()
      return HttpResponse.json({ ...current, ...body })
    }),
  )
}

async function open(): Promise<VueWrapper> {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().setUser('Admin de Prueba', 'admin')
  const router = createAppRouter(createMemoryHistory())
  await router.push('/admin/users')
  const wrapper = mount(App, { global: { plugins: [pinia, router] }, attachTo: document.body })
  await flushPromises()
  await vi.waitFor(() => expect(wrapper.find('tbody tr').exists()).toBe(true))
  return wrapper
}

function row(wrapper: VueWrapper, id: string) {
  return wrapper.get(`tr[data-user-id="${id}"]`)
}

/** Parámetros de la última consulta a GET /admin/users. */
function ultimaConsulta(): URLSearchParams {
  const consulta = listQueries[listQueries.length - 1]
  if (!consulta) throw new Error('No hubo ninguna consulta a /admin/users')
  return consulta
}

beforeEach(() => {
  listQueries = []
  patchBodies = []
})

describe('Servicio adminUsers', () => {
  it('busca con el dato exacto recortado y la página por defecto', async () => {
    useBackend()

    await getAdminUsers({ email: '  ana.perez@test.invalid  ' })

    const query = ultimaConsulta()
    expect(query.get('email')).toBe('ana.perez@test.invalid')
    expect(query.has('student_code')).toBe(false)
    expect(query.get('limit')).toBe('20')
    expect(query.get('offset')).toBe('0')
  })

  it('edita enviando solo el campo que cambia', async () => {
    useBackend()

    const updated = await updateAdminUser(STUDENT_ID, { status: 'blocked' })

    expect(patchBodies).toEqual([{ id: STUDENT_ID, body: { status: 'blocked' } }])
    expect(updated.status).toBe('blocked')
  })
})

describe('UsersView (W-13)', () => {
  it('lista usuarios con el código enmascarado, el rol y el estado', async () => {
    useBackend()
    const wrapper = await open()

    const alumno = row(wrapper, STUDENT_ID)
    expect(alumno.text()).toContain('Ana Pérez')
    expect(alumno.text()).toContain('2021****34')
    expect(alumno.text()).toContain('Estudiante')
    expect(alumno.text()).toContain('Activo')
    expect(wrapper.get('[data-test="pagination"]').text()).toContain('Mostrando 1–2 de 2')
  })

  it('la búsqueda exacta sin resultados muestra el aviso y permite limpiar', async () => {
    useBackend()
    const wrapper = await open()

    await wrapper.get('[data-test="search-text"]').setValue('ana.perez@test')
    await wrapper.get('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.find('[data-test="empty"]').exists()).toBe(true))

    expect(ultimaConsulta().get('email')).toBe('ana.perez@test')
    expect(wrapper.get('[data-test="empty"]').text()).toContain(
      'ningún usuario con ese dato exacto',
    )
  })

  it('busca por código cuando se elige ese campo', async () => {
    useBackend()
    const wrapper = await open()

    await wrapper.get('[data-test="search-field"]').setValue('student_code')
    await wrapper.get('[data-test="search-text"]').setValue('2021001234')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    const query = ultimaConsulta()
    expect(query.get('student_code')).toBe('2021001234')
    expect(query.has('email')).toBe(false)
  })

  it('bloquea solo después de confirmar y avisa que corta el acceso', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    const dialog = wrapper.get('[data-test="dialog"]')
    expect(dialog.text()).toContain('¿Bloquear esta cuenta?')
    expect(dialog.text()).toContain('Se cerrarán sus sesiones web y su acceso activo')
    expect(patchBodies).toEqual([])

    await wrapper.get('[data-test="confirm"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('[data-test="success"]').exists()).toBe(true))

    expect(patchBodies).toEqual([{ id: STUDENT_ID, body: { status: 'blocked' } }])
    expect(row(wrapper, STUDENT_ID).text()).toContain('Bloqueado')
    expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false)
  })

  it('cancelar y la tecla Escape cierran el diálogo sin cambiar nada', async () => {
    useBackend()
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="make-admin"]').trigger('click')
    await wrapper.get('[data-test="cancel"]').trigger('click')
    expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false)

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[data-test="dialog"]').exists()).toBe(false)

    expect(patchBodies).toEqual([])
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

  it('muestra el error de la API dentro del diálogo y no lo cierra', async () => {
    useBackend([ADMIN, user()], {
      patchError: {
        status: 409,
        code: 'CONFLICT',
        detail: 'No puedes quitarte el rol ni desactivar tu propia cuenta.',
      },
    })
    const wrapper = await open()

    await row(wrapper, STUDENT_ID).get('[data-test="block"]').trigger('click')
    await wrapper.get('[data-test="confirm"]').trigger('click')
    await vi.waitFor(() =>
      expect(wrapper.get('[data-test="dialog"]').text()).toContain('No puedes quitarte el rol'),
    )

    expect(row(wrapper, STUDENT_ID).text()).toContain('Activo')
  })

  it('pagina de 20 en 20', async () => {
    useBackend([ADMIN, user()], { total: 45 })
    const wrapper = await open()

    expect(wrapper.get('[data-test="prev"]').attributes('disabled')).toBeDefined()
    await wrapper.get('[data-test="next"]').trigger('click')
    await flushPromises()

    expect(ultimaConsulta().get('offset')).toBe('20')
    expect(wrapper.get('[data-test="prev"]').attributes('disabled')).toBeUndefined()
  })
})
