interface LoadingSkeletonProps {
  rows?: number
  cards?: number
}

export function LoadingSkeleton({ rows = 4, cards = 0 }: LoadingSkeletonProps) {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading content">
      {cards > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: cards }).map((_, idx) => (
            <div
              key={idx}
              className="h-28 animate-pulse rounded-2xl border border-slate-800/80 bg-[#0B1124]"
            />
          ))}
        </div>
      )}
      <div className="space-y-3">
        {Array.from({ length: rows }).map((_, idx) => (
          <div
            key={idx}
            className="h-16 animate-pulse rounded-2xl border border-slate-800/80 bg-[#0B1124]"
          />
        ))}
      </div>
    </div>
  )
}
