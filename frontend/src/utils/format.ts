export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) {
    return '—'
  }
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return iso
  }
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatDuration(startedAt: string, endedAt: string | null): string {
  const startMs = new Date(startedAt).getTime()
  if (Number.isNaN(startMs)) {
    return '—'
  }
  if (!endedAt) {
    return 'In progress'
  }
  const endMs = new Date(endedAt).getTime()
  if (Number.isNaN(endMs) || endMs < startMs) {
    return '—'
  }
  const totalSeconds = Math.round((endMs - startMs) / 1000)
  if (totalSeconds < 60) {
    return `${totalSeconds}s`
  }
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  if (minutes < 60) {
    return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`
  }
  const hours = Math.floor(minutes / 60)
  const remMinutes = minutes % 60
  return remMinutes > 0 ? `${hours}h ${remMinutes}m` : `${hours}h`
}

export function formatLabel(value: string | null | undefined): string {
  if (!value) {
    return '—'
  }
  if (value === 'core_cs') {
    return 'Core CS'
  }
  if (value === 'dsa') {
    return 'DSA'
  }
  return value
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

export function clampPercentage(value: number): number {
  if (!Number.isFinite(value)) {
    return 0
  }
  return Math.max(0, Math.min(100, Math.round(value)))
}
