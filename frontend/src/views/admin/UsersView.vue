<script setup lang="ts">
/**
 * W-13 · Usuarios (ST-UI-03, HU-26, RF-ADM-08).
 *
 * Búsqueda exacta por correo o código (RF-ADM-05), bloqueo y desbloqueo con confirmación
 * (RN-12: bloquear revoca las sesiones web y cierra el acceso activo) y cambio de rol.
 * Un administrador no puede bloquearse ni quitarse el rol: la pantalla lo impide y la API
 * lo rechaza con 409.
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

type SearchField = 'email' | 'student_code'
type ActionKind = 'block' | 'unblock' | 'make-admin' | 'make-student'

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

const ACTION_TEXT: Record<ActionKind, { title: string; confirm: string; success: string }> = {
  block: {
    title: '¿Bloquear esta cuenta?',
    confirm: 'Bloquear cuenta',
    success: 'La cuenta quedó bloqueada.',
  },
  unblock: {
    title: '¿Desbloquear esta cuenta?',
    confirm: 'Desbloquear cuenta',
    success: 'La cuenta quedó activa de nuevo.',
  },
  'make-admin': {
    title: '¿Dar rol de administrador?',
    confirm: 'Hacer administrador',
    success: 'El usuario ahora es administrador.',
  },
  'make-student': {
    title: '¿Quitar el rol de administrador?',
    confirm: 'Quitar rol',
    success: 'El usuario ahora es estudiante.',
  },
}

const PATCH_BY_ACTION: Record<ActionKind, UserPatch> = {
  block: { status: 'blocked' },
  unblock: { status: 'active' },
  'make-admin': { role: 'admin' },
  'make-student': { role: 'student' },
}

const users = ref<AdminUser[]>([])
const total = ref(0)
const offset = ref(0)
const loading = ref(false)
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

const hasSearch = computed(() => appliedSearch.value !== null)
const firstShown = computed(() => (total.value === 0 ? 0 : offset.value + 1))
const lastShown = computed(() => offset.value + users.value.length)
const canGoBack = computed(() => offset.value > 0 && !loading.value)
const canGoForward = computed(() => offset.value + USERS_PAGE_SIZE < total.value && !loading.value)

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError || error instanceof Error ? error.message : fallback
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'short' })
}

function isSelf(user: AdminUser): boolean {
  return myId.value !== null && user.id === myId.value
}

async function loadUsers(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const search = appliedSearch.value
    const page = await getAdminUsers({
      email: search?.field === 'email' ? search.value : undefined,
      student_code: search?.field === 'student_code' ? search.value : undefined,
      offset: offset.value,
    })
    users.value = page.items
    total.value = page.total
  } catch (error) {
    users.value = []
    total.value = 0
    loadError.value = errorText(error, 'No se pudo cargar la lista de usuarios.')
  } finally {
    loading.value = false
  }
}

async function onSearch(): Promise<void> {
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
  await loadUsers()
}

async function goToPage(direction: 1 | -1): Promise<void> {
  offset.value = Math.max(0, offset.value + direction * USERS_PAGE_SIZE)
  await loadUsers()
}

async function openAction(kind: ActionKind, user: AdminUser): Promise<void> {
  actionError.value = ''
  successMessage.value = ''
  pending.value = { kind, user }
  document.addEventListener('keydown', onDialogKeydown)
  await nextTick()
  dialogRef.value?.focus()
}

function closeAction(): void {
  if (!saving.value) {
    pending.value = null
    document.removeEventListener('keydown', onDialogKeydown)
  }
}

/** Escape cierra el diálogo mientras está abierto (WCAG 2.1.2, sin trampa de teclado). */
function onDialogKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    closeAction()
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
    pending.value = null
    document.removeEventListener('keydown', onDialogKeydown)
  } catch (error) {
    actionError.value = errorText(error, 'No se pudo completar la acción.')
  } finally {
    saving.value = false
  }
}

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onDialogKeydown)
})

onMounted(async () => {
  try {
    myId.value = (await fetchMyProfile()).id
  } catch {
    // Sin el perfil la pantalla sigue funcionando; la API igual rechaza el autobloqueo (409).
    myId.value = null
  }
  await loadUsers()
})
</script>

<template>
  <main class="users-page">
    <header class="page-header">
      <div>
        <nav class="breadcrumb" aria-label="Miga de pan">
          <span>Administración</span>
          <span aria-hidden="true">/</span>
          <span>Usuarios</span>
        </nav>
        <h1>Usuarios</h1>
        <p>Busca cuentas, bloquéalas o desbloquéalas y cambia su rol.</p>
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
      <form class="filters" @submit.prevent="onSearch">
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
            :type="searchField === 'email' ? 'email' : 'text'"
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
        <button class="secondary-button" type="button" @click="loadUsers">Reintentar</button>
      </div>

      <p v-else-if="loading" class="state" role="status">Cargando usuarios…</p>

      <div v-else-if="users.length === 0" class="state" role="status" data-test="empty">
        <i aria-hidden="true" class="pi pi-users"></i>
        <p>
          {{
            hasSearch
              ? 'No hay ningún usuario con ese dato exacto.'
              : 'Todavía no hay usuarios registrados.'
          }}
        </p>
        <button v-if="hasSearch" class="secondary-button" type="button" @click="onClear">
          Limpiar búsqueda
        </button>
      </div>

      <template v-else>
        <div class="table-wrapper">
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
                    v-if="user.status !== 'blocked'"
                    class="danger-button"
                    type="button"
                    :disabled="isSelf(user)"
                    :title="isSelf(user) ? 'No puedes bloquear tu propia cuenta' : undefined"
                    data-test="block"
                    @click="openAction('block', user)"
                  >
                    Bloquear
                  </button>
                  <button
                    v-else
                    class="secondary-button"
                    type="button"
                    data-test="unblock"
                    @click="openAction('unblock', user)"
                  >
                    Desbloquear
                  </button>
                  <button
                    v-if="user.role === 'student'"
                    class="secondary-button"
                    type="button"
                    data-test="make-admin"
                    @click="openAction('make-admin', user)"
                  >
                    Hacer administrador
                  </button>
                  <button
                    v-else
                    class="secondary-button"
                    type="button"
                    :disabled="isSelf(user)"
                    :title="isSelf(user) ? 'No puedes quitarte el rol de administrador' : undefined"
                    data-test="make-student"
                    @click="openAction('make-student', user)"
                  >
                    Quitar rol
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="pagination" data-test="pagination">
          <span>Mostrando {{ firstShown }}–{{ lastShown }} de {{ total }}</span>
          <div>
            <button
              class="secondary-button"
              type="button"
              :disabled="!canGoBack"
              data-test="prev"
              @click="goToPage(-1)"
            >
              Anterior
            </button>
            <button
              class="secondary-button"
              type="button"
              :disabled="!canGoForward"
              data-test="next"
              @click="goToPage(1)"
            >
              Siguiente
            </button>
          </div>
        </footer>
      </template>
    </section>

    <div v-if="pending" class="overlay">
      <section
        ref="dialogRef"
        class="dialog"
        role="dialog"
        data-test="dialog"
        aria-modal="true"
        aria-labelledby="user-dialog-title"
        tabindex="-1"
      >
        <h2 id="user-dialog-title">{{ ACTION_TEXT[pending.kind].title }}</h2>
        <p class="dialog__user">
          <strong>{{ pending.user.full_name }}</strong>
          <span>{{ pending.user.email }}</span>
        </p>

        <div v-if="pending.kind === 'block'" class="message error-message">
          <i aria-hidden="true" class="pi pi-exclamation-triangle"></i>
          <div>
            <strong>Esta acción corta el acceso de inmediato</strong>
            <p>
              Se cerrarán sus sesiones web y su acceso activo en un computador, y no podrá iniciar
              sesión hasta que lo desbloquees.
            </p>
          </div>
        </div>
        <p v-else-if="pending.kind === 'unblock'">
          Podrá volver a iniciar sesión. Sus sesiones anteriores siguen cerradas.
        </p>
        <p v-else-if="pending.kind === 'make-admin'">
          Tendrá acceso completo al panel de administración.
        </p>
        <p v-else>Perderá el acceso al panel de administración.</p>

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

.breadcrumb {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  color: var(--muted);
  font-size: 12px;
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
button:focus-visible,
.dialog:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.filters__actions,
.actions,
.dialog__actions,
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
  height: 36px;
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
  background: rgb(0 0 0 / 45%);
}

.dialog {
  display: flex;
  flex-direction: column;
  gap: 14px;
  width: min(480px, 100%);
  padding: 24px;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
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

.dialog__actions {
  justify-content: flex-end;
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
}
</style>
