<script setup lang="ts">
/**
 * W-13 · Usuarios (ST-UI-03, HU-26, RF-ADM-08).
 *
 * Búsqueda exacta por correo o código, bloqueo y desbloqueo con confirmación (RN-12:
 * bloquear revoca las sesiones web y cierra el acceso activo), activación manual de cuentas
 * pendientes (RF-AUT-04) y cambio de rol. Un administrador no puede bloquearse ni quitarse
 * el rol: la pantalla lo impide y la API lo rechaza con 409.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import { ApiError } from '@/errors/problem-details'
import {
  USERS_PAGE_SIZE,
  getAdminUsers,
  updateAdminUser,
  type AdminUser,
  type UserPatch,
} from '@/services/adminUsers'
import { fetchMyProfile } from '@/services/me'
import { formatDateTime } from '@/utils/dateTime'

type SearchField = 'email' | 'student_code'
type ActionKind = 'block' | 'unblock' | 'activate' | 'make-admin' | 'make-student'

interface PendingAction {
  kind: ActionKind
  user: AdminUser
}

const ROLE_LABEL: Record<AdminUser['role'], string> = {
  admin: 'Administrador',
  student: 'Estudiante',
}

const STATUS_LABEL: Record<AdminUser['status'], string> = {
  active: 'Activo',
  blocked: 'Bloqueado',
  pending_verification: 'Pendiente de verificación',
}

const ACTION_TEXT: Record<
  ActionKind,
  { button: string; title: string; confirm: string; success: string }
> = {
  block: {
    button: 'Bloquear',
    title: '¿Bloquear esta cuenta?',
    confirm: 'Bloquear cuenta',
    success: 'La cuenta quedó bloqueada.',
  },
  unblock: {
    button: 'Desbloquear',
    title: '¿Desbloquear esta cuenta?',
    confirm: 'Desbloquear cuenta',
    success: 'La cuenta quedó activa de nuevo.',
  },
  activate: {
    button: 'Activar',
    title: '¿Activar esta cuenta?',
    confirm: 'Activar cuenta',
    success: 'La cuenta quedó activa.',
  },
  'make-admin': {
    button: 'Hacer administrador',
    title: '¿Dar rol de administrador?',
    confirm: 'Hacer administrador',
    success: 'El usuario ahora es administrador.',
  },
  'make-student': {
    button: 'Quitar rol',
    title: '¿Quitar el rol de administrador?',
    confirm: 'Quitar rol',
    success: 'El usuario ahora es estudiante.',
  },
}

const PATCH_BY_ACTION: Record<ActionKind, UserPatch> = {
  block: { status: 'blocked' },
  unblock: { status: 'active' },
  activate: { status: 'active' },
  'make-admin': { role: 'admin' },
  'make-student': { role: 'student' },
}

const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled])'

const users = ref<AdminUser[]>([])
const total = ref(0)
const offset = ref(0)
// La primera carga empieza en curso: así no aparece "sin usuarios" antes de tiempo.
const loading = ref(true)
const saving = ref(false)
const loadError = ref('')
const actionError = ref('')
const successMessage = ref('')

const searchField = ref<SearchField>('email')
const searchText = ref('')
const appliedSearch = ref<{ field: SearchField; value: string } | null>(null)

const myId = ref<string | null>(null)
const pending = ref<PendingAction | null>(null)
const dialogRef = ref<HTMLElement | null>(null)

// Cada carga recibe un número; solo la más reciente puede escribir en la tabla.
let requestId = 0
let returnFocusTo: HTMLElement | null = null
let inertElements: Element[] = []

const hasSearch = computed(() => appliedSearch.value !== null)
const firstShown = computed(() => (users.value.length === 0 ? 0 : offset.value + 1))
const lastShown = computed(() => offset.value + users.value.length)
const canGoBack = computed(() => offset.value > 0 && !loading.value)
const canGoForward = computed(() => offset.value + USERS_PAGE_SIZE < total.value && !loading.value)
const showPagination = computed(() => users.value.length > 0 || offset.value > 0)

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError || error instanceof Error ? error.message : fallback
}

/** Fecha en hora de la universidad (America/Bogota); una fecha inválida no rompe la tabla. */
function formatDate(value: string): string {
  return Number.isNaN(Date.parse(value)) ? '—' : formatDateTime(value)
}

function isSelf(user: AdminUser): boolean {
  return myId.value !== null && user.id === myId.value
}

function actionLabel(kind: ActionKind, user: AdminUser): string {
  return `${ACTION_TEXT[kind].button} a ${user.full_name}`
}

async function loadUsers(): Promise<void> {
  const current = ++requestId
  loading.value = true
  loadError.value = ''
  try {
    const search = appliedSearch.value
    const page = await getAdminUsers({
      email: search?.field === 'email' ? search.value : undefined,
      student_code: search?.field === 'student_code' ? search.value : undefined,
      offset: offset.value,
    })
    if (current !== requestId) return
    users.value = page.items
    total.value = page.total
  } catch (error) {
    if (current !== requestId) return
    users.value = []
    total.value = 0
    loadError.value = errorText(error, 'No se pudo cargar la lista de usuarios.')
  } finally {
    if (current === requestId) {
      loading.value = false
    }
  }
}

async function onSearch(): Promise<void> {
  if (loading.value) return
  const value = searchText.value.trim()
  appliedSearch.value = value ? { field: searchField.value, value } : null
  offset.value = 0
  successMessage.value = ''
  await loadUsers()
}

async function onClear(): Promise<void> {
  searchText.value = ''
  appliedSearch.value = null
  offset.value = 0
  successMessage.value = ''
  await loadUsers()
}

async function goToPage(direction: 1 | -1): Promise<void> {
  offset.value = Math.max(0, offset.value + direction * USERS_PAGE_SIZE)
  await loadUsers()
}

/**
 * Aísla el fondo mientras el diálogo está abierto (lectores de pantalla y teclado): marca
 * `inert` a todo lo que está fuera del diálogo, subiendo por sus ancestros hasta `<body>`.
 * El diálogo no se mueve a `<body>` porque los colores del tema viven en `.app-layout`.
 */
function setBackgroundInert(value: boolean): void {
  if (!value) {
    inertElements.forEach((el) => el.removeAttribute('inert'))
    inertElements = []
    return
  }
  let node: Element | null = dialogRef.value?.closest('.overlay') ?? null
  while (node?.parentElement && node !== document.body) {
    for (const sibling of Array.from(node.parentElement.children)) {
      if (sibling !== node && !sibling.hasAttribute('inert')) {
        sibling.setAttribute('inert', '')
        inertElements.push(sibling)
      }
    }
    node = node.parentElement
  }
}

async function openAction(kind: ActionKind, user: AdminUser, event: Event): Promise<void> {
  actionError.value = ''
  successMessage.value = ''
  returnFocusTo = event.currentTarget instanceof HTMLElement ? event.currentTarget : null
  pending.value = { kind, user }
  document.addEventListener('keydown', onDialogKeydown)
  await nextTick()
  setBackgroundInert(true)
  // El foco inicial va a "Cancelar": la opción segura en un diálogo de confirmación.
  dialogRef.value?.querySelector<HTMLElement>('[data-test="cancel"]')?.focus()
}

async function finishAction(userId: string): Promise<void> {
  pending.value = null
  document.removeEventListener('keydown', onDialogKeydown)
  setBackgroundInert(false)
  await nextTick()
  // El botón original puede haber cambiado (Bloquear → Desbloquear): se vuelve a su fila.
  const target =
    returnFocusTo?.isConnected === true
      ? returnFocusTo
      : document.querySelector<HTMLElement>(`tr[data-user-id="${userId}"] button:not([disabled])`)
  target?.focus()
  returnFocusTo = null
}

function closeAction(): void {
  if (pending.value && !saving.value) {
    void finishAction(pending.value.user.id)
  }
}

/** Escape cierra el diálogo y Tab no sale de él (WCAG 2.1.2 y 2.4.3). */
function onDialogKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.preventDefault()
    closeAction()
    return
  }
  if (event.key !== 'Tab' || !dialogRef.value) return
  const focusables = Array.from(dialogRef.value.querySelectorAll<HTMLElement>(FOCUSABLE))
  const first = focusables[0]
  const last = focusables[focusables.length - 1]
  if (!first || !last) return
  const active = document.activeElement
  if (event.shiftKey && (active === first || !dialogRef.value.contains(active))) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && (active === last || !dialogRef.value.contains(active))) {
    event.preventDefault()
    first.focus()
  }
}

async function confirmAction(): Promise<void> {
  if (!pending.value) return
  const { kind, user } = pending.value
  saving.value = true
  actionError.value = ''
  try {
    const updated = await updateAdminUser(user.id, PATCH_BY_ACTION[kind])
    users.value = users.value.map((item) => (item.id === updated.id ? updated : item))
    successMessage.value = ACTION_TEXT[kind].success
    saving.value = false
    await finishAction(user.id)
  } catch (error) {
    actionError.value = errorText(error, 'No se pudo completar la acción.')
  } finally {
    saving.value = false
  }
}

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onDialogKeydown)
  setBackgroundInert(false)
})

onMounted(async () => {
  const profile = fetchMyProfile()
    .then((me) => {
      myId.value = me.id
    })
    .catch(() => {
      // Sin el perfil la pantalla sigue funcionando; la API igual rechaza el autobloqueo (409).
      myId.value = null
    })
  await Promise.all([profile, loadUsers()])
})
</script>

<template>
  <main class="users-page">
    <header class="page-header">
      <div>
        <h1>Usuarios</h1>
        <p>Busca cuentas, bloquéalas o desbloquéalas, actívalas y cambia su rol.</p>
      </div>
    </header>

    <div v-if="successMessage" class="message success-message" role="status" data-test="success">
      <i aria-hidden="true" class="pi pi-check-circle"></i>
      <div>
        <strong>Cambios guardados</strong>
        <p>{{ successMessage }}</p>
      </div>
    </div>

    <section class="table-card" aria-labelledby="users-search-title">
      <h2 id="users-search-title">Buscar usuario</h2>
      <form class="filters" novalidate @submit.prevent="onSearch">
        <label>
          Buscar por
          <select v-model="searchField" name="search-field" data-test="search-field">
            <option value="email">Correo</option>
            <option value="student_code">Código estudiantil</option>
          </select>
        </label>
        <label class="filters__text">
          {{ searchField === 'email' ? 'Correo exacto' : 'Código exacto' }}
          <input
            v-model="searchText"
            name="search-text"
            data-test="search-text"
            type="text"
            :inputmode="searchField === 'email' ? 'email' : 'text'"
            :placeholder="searchField === 'email' ? 'ana.perez@universidad.edu' : '2021001234'"
            autocomplete="off"
            aria-describedby="search-hint"
          />
        </label>
        <div class="filters__actions">
          <button class="primary-button" type="submit" :disabled="loading">
            <i aria-hidden="true" class="pi pi-search"></i>
            Buscar
          </button>
          <button class="secondary-button" type="button" :disabled="loading" @click="onClear">
            Limpiar
          </button>
        </div>
      </form>
      <p id="search-hint" class="hint">
        La búsqueda es exacta: escribe el correo o el código completo. Una parte no encuentra
        resultados.
      </p>

      <div v-if="loadError" class="message error-message" role="alert" data-test="load-error">
        <i aria-hidden="true" class="pi pi-exclamation-circle"></i>
        <div>
          <strong>No se pudo cargar la lista</strong>
          <p>{{ loadError }}</p>
        </div>
        <button class="secondary-button" type="button" data-test="retry" @click="loadUsers">
          Reintentar
        </button>
      </div>

      <p v-else-if="loading" class="state" role="status" data-test="loading">Cargando usuarios…</p>

      <div
        v-else-if="users.length === 0 && offset === 0"
        class="state"
        role="status"
        data-test="empty"
      >
        <i aria-hidden="true" class="pi pi-users"></i>
        <p>
          {{
            hasSearch
              ? 'No hay ningún usuario con ese dato exacto.'
              : 'Todavía no hay usuarios registrados.'
          }}
        </p>
        <button
          v-if="hasSearch"
          class="secondary-button"
          type="button"
          data-test="clear-search"
          @click="onClear"
        >
          Limpiar búsqueda
        </button>
      </div>

      <div v-else-if="users.length > 0" class="table-wrapper">
        <table>
          <caption class="sr-only">
            Usuarios registrados
          </caption>
          <thead>
            <tr>
              <th scope="col">Usuario</th>
              <th scope="col">Código</th>
              <th scope="col">Rol</th>
              <th scope="col">Estado</th>
              <th scope="col">Creado</th>
              <th scope="col">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id" :data-user-id="user.id">
              <td>
                <strong>{{ user.full_name }}</strong>
                <span class="table-subinfo">{{ user.email }}</span>
                <span v-if="isSelf(user)" class="table-subinfo">Tu cuenta</span>
              </td>
              <td>{{ user.student_code_masked }}</td>
              <td>
                <span class="tag" :class="`tag--${user.role}`">{{ ROLE_LABEL[user.role] }}</span>
              </td>
              <td>
                <span class="tag" :class="`tag--${user.status}`">
                  {{ STATUS_LABEL[user.status] }}
                </span>
              </td>
              <td>{{ formatDate(user.created_at) }}</td>
              <td class="actions">
                <button
                  v-if="user.status === 'pending_verification'"
                  class="secondary-button"
                  type="button"
                  data-test="activate"
                  :aria-label="actionLabel('activate', user)"
                  @click="openAction('activate', user, $event)"
                >
                  Activar
                </button>
                <button
                  v-if="user.status !== 'blocked'"
                  class="danger-button"
                  type="button"
                  data-test="block"
                  :disabled="isSelf(user)"
                  :aria-label="actionLabel('block', user)"
                  :title="isSelf(user) ? 'No puedes bloquear tu propia cuenta' : undefined"
                  @click="openAction('block', user, $event)"
                >
                  Bloquear
                </button>
                <button
                  v-else
                  class="secondary-button"
                  type="button"
                  data-test="unblock"
                  :aria-label="actionLabel('unblock', user)"
                  @click="openAction('unblock', user, $event)"
                >
                  Desbloquear
                </button>
                <button
                  v-if="user.role === 'student'"
                  class="secondary-button"
                  type="button"
                  data-test="make-admin"
                  :aria-label="actionLabel('make-admin', user)"
                  @click="openAction('make-admin', user, $event)"
                >
                  Hacer administrador
                </button>
                <button
                  v-else
                  class="secondary-button"
                  type="button"
                  data-test="make-student"
                  :disabled="isSelf(user)"
                  :aria-label="actionLabel('make-student', user)"
                  :title="isSelf(user) ? 'No puedes quitarte el rol de administrador' : undefined"
                  @click="openAction('make-student', user, $event)"
                >
                  Quitar rol
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer v-if="showPagination && !loadError" class="pagination" data-test="pagination">
        <span v-if="users.length > 0"
          >Mostrando {{ firstShown }}–{{ lastShown }} de {{ total }}</span
        >
        <span v-else>No hay usuarios en esta página.</span>
        <div>
          <button
            class="secondary-button"
            type="button"
            data-test="prev"
            :disabled="!canGoBack"
            @click="goToPage(-1)"
          >
            Anterior
          </button>
          <button
            class="secondary-button"
            type="button"
            data-test="next"
            :disabled="!canGoForward"
            @click="goToPage(1)"
          >
            Siguiente
          </button>
        </div>
      </footer>
    </section>

    <div v-if="pending" class="overlay">
      <section
        ref="dialogRef"
        class="dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="user-dialog-title"
        aria-describedby="user-dialog-user user-dialog-detail"
        data-test="dialog"
      >
        <h2 id="user-dialog-title" :class="{ 'dialog__title--danger': pending.kind === 'block' }">
          {{ ACTION_TEXT[pending.kind].title }}
        </h2>
        <p id="user-dialog-user" class="dialog__user">
          <strong>{{ pending.user.full_name }}</strong>
          <span>{{ pending.user.email }}</span>
        </p>

        <div v-if="pending.kind === 'block'" id="user-dialog-detail" class="message error-message">
          <i aria-hidden="true" class="pi pi-exclamation-triangle"></i>
          <div>
            <strong>Esta acción corta el acceso de inmediato</strong>
            <p>
              Se cerrarán sus sesiones web y su acceso activo en un computador, y no podrá iniciar
              sesión hasta que lo desbloquees.
            </p>
          </div>
        </div>
        <p v-else-if="pending.kind === 'unblock'" id="user-dialog-detail">
          Podrá volver a iniciar sesión. Sus sesiones anteriores siguen cerradas.
        </p>
        <p v-else-if="pending.kind === 'activate'" id="user-dialog-detail">
          La cuenta quedará activa sin verificar el correo (activación manual).
        </p>
        <p v-else-if="pending.kind === 'make-admin'" id="user-dialog-detail">
          Tendrá acceso completo al panel de administración.
        </p>
        <p v-else id="user-dialog-detail">Perderá el acceso al panel de administración.</p>

        <p class="dialog__note">Acción auditada. Esc o «Cancelar» cierran sin cambios.</p>

        <div v-if="actionError" class="message error-message" role="alert">
          <i aria-hidden="true" class="pi pi-exclamation-circle"></i>
          <div>
            <strong>No se pudo completar la acción</strong>
            <p>{{ actionError }}</p>
          </div>
        </div>

        <div class="dialog__actions">
          <button
            class="secondary-button"
            type="button"
            :disabled="saving"
            data-test="cancel"
            @click="closeAction"
          >
            Cancelar
          </button>
          <button
            :class="pending.kind === 'block' ? 'danger-button' : 'primary-button'"
            type="button"
            :disabled="saving"
            data-test="confirm"
            @click="confirmAction"
          >
            {{ saving ? 'Guardando…' : ACTION_TEXT[pending.kind].confirm }}
          </button>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.users-page {
  display: flex;
  flex-direction: column;
  gap: 22px;
  color: var(--text);
}

h1 {
  margin: 0 0 5px;
  font-size: 27px;
  line-height: 1.2;
}

h2 {
  margin: 0;
  font-size: 18px;
  line-height: 26px;
}

.page-header p {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 13px;
}

button {
  cursor: pointer;
}

button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.table-card {
  padding: 20px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 14px;
  margin: 16px 0 8px;
}

.filters label {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 200px;
  color: var(--text);
  font-size: 12px;
  font-weight: 600;
}

.filters .filters__text {
  flex: 1;
  min-width: 220px;
}

.filters select,
.filters input {
  height: 40px;
  padding: 0 12px;
  color: var(--text);
  background: var(--inner);
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 14px;
}

.filters select:focus-visible,
.filters input:focus-visible,
button:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.filters__actions,
.actions,
.pagination div {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.hint {
  margin: 0 0 16px;
  color: var(--muted);
  font-size: 12px;
}

.primary-button,
.secondary-button,
.danger-button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 0 14px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
}

.primary-button {
  color: #fff;
  background: var(--primary-solid, var(--primary));
  border: 1px solid var(--primary-solid, var(--primary));
}

.secondary-button {
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
}

.danger-button {
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger);
}

.message {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 8px;
  font-size: 13px;
}

.message p {
  margin: 2px 0 0;
  color: var(--text);
}

.error-message {
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger);
}

.success-message {
  color: var(--success);
  background: var(--success-bg);
  border: 1px solid var(--success);
}

.state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 32px 0;
  color: var(--muted);
  font-size: 14px;
}

.table-wrapper {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

th {
  padding: 10px 12px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  border-bottom: 1px solid var(--border);
}

td {
  padding: 12px;
  vertical-align: top;
  border-bottom: 1px solid var(--border);
}

tbody tr:hover {
  background: var(--hover);
}

td strong {
  display: block;
}

.table-subinfo {
  display: block;
  color: var(--muted);
  font-size: 12px;
}

.tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

.tag--active,
.tag--admin {
  color: var(--primary);
  background: var(--inner);
}

.tag--student {
  color: var(--muted);
  background: var(--inner);
}

.tag--blocked {
  color: var(--danger);
  background: var(--danger-bg);
}

.tag--pending_verification {
  color: var(--warning);
  background: var(--warning-bg);
}

.pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
  color: var(--muted);
  font-size: 12px;
}

.overlay {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: var(--overlay, rgb(15 23 41 / 50%));
}

.dialog {
  display: flex;
  flex-direction: column;
  gap: 14px;
  width: min(480px, 100%);
  max-height: calc(100vh - 32px);
  overflow-y: auto;
  padding: 24px;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
}

.dialog__title--danger {
  color: var(--danger);
}

.dialog p {
  margin: 0;
  font-size: 14px;
}

.dialog__user span {
  display: block;
  color: var(--muted);
  font-size: 13px;
}

.dialog .dialog__note {
  color: var(--muted);
  font-size: 12px;
}

.dialog__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

@media (width <= 720px) {
  .filters label {
    width: 100%;
  }

  .dialog__actions button {
    flex: 1;
    justify-content: center;
  }
}
</style>
