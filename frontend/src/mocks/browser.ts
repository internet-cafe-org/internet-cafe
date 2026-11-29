import { setupWorker } from 'msw/browser'
import { apiHandlers } from './handlers/api'
import { authHandlers } from './handlers/auth'
import { adminUsersHandlers } from './handlers/adminUsers'

export const worker = setupWorker(
  ...(import.meta.env.VITE_MOCK_ADMIN === 'true' ? adminUsersHandlers : []),
  ...apiHandlers,
  ...authHandlers,
)
