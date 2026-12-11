import '@testing-library/jest-dom/vitest'
import { afterEach, vi } from 'vitest'
import { clearInflightRequests } from '../api/client'

afterEach(() => {
  clearInflightRequests()
  vi.restoreAllMocks()
})
