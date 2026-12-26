import React from 'react'
import { useTheme } from '@/hooks/useTheme'
import { cn } from '@/utils/cn'

/** A Grafana embed that follows the dashboard theme. `framed` gives a standalone panel a card border. */
export default function GrafanaFrame({ src, title = 'Grafana panel', framed = false, className, ...props }) {
  const { theme } = useTheme()
  const url = `${src.replace(/&theme=\w+/, '')}&theme=${theme}`

  // The key makes a theme change mount a new frame; changing src in place would add a browser history entry.
  return (
    <iframe
      key={theme}
      src={url}
      title={title}
      className={cn('block max-w-full rounded-xl', framed && 'border border-border bg-card shadow-card', className)}
      {...props}
    />
  )
}
