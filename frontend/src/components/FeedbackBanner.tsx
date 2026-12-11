import { AlertCircle, CheckCircle2, X } from 'lucide-react'

interface FeedbackBannerProps {
  type: 'success' | 'error'
  message: string
  actionLabel?: string
  onAction?: () => void
  onDismiss?: () => void
}

export function FeedbackBanner({
  type,
  message,
  actionLabel,
  onAction,
  onDismiss,
}: FeedbackBannerProps) {
  const isError = type === 'error'
  return (
    <div
      role={isError ? 'alert' : 'status'}
      className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${
        isError
          ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
          : 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200'
      }`}
    >
      <div className="flex items-start gap-2.5">
        {isError ? (
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
        ) : (
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
        )}
        <p className="leading-relaxed">{message}</p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {actionLabel && onAction && (
          <button
            type="button"
            onClick={onAction}
            className="rounded-lg border border-current/40 px-2.5 py-1 text-xs font-medium hover:bg-white/10"
          >
            {actionLabel}
          </button>
        )}
        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            className="rounded-lg p-1 opacity-75 transition hover:bg-white/10 hover:opacity-100"
            aria-label="Dismiss message"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  )
}
