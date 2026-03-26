"use client"

import { X } from "lucide-react"
import { useState } from "react"

const isDev =
  process.env.NODE_ENV === "development" ||
  process.env.NEXT_PUBLIC_ENVIRONMENT === "staging"

const envLabel =
  process.env.NODE_ENV === "development" ? "localhost" : "staging api"

export function DevBanner() {
  const [dismissed, setDismissed] = useState(false)

  if (!isDev || dismissed) return null

  return (
    <div className="relative flex items-center justify-center bg-amber-400 px-4 py-1 text-xs font-semibold text-black">
      <span className="mr-1.5">⚠</span>
      <span className="font-bold tracking-wide">DEV ENVIRONMENT</span>
      <span className="ml-2 font-normal opacity-60">· {envLabel}</span>
      <button
        onClick={() => setDismissed(true)}
        className="absolute right-3 p-0.5 opacity-50 transition-opacity hover:opacity-100"
        aria-label="Fechar banner de ambiente"
      >
        <X size={14} />
      </button>
    </div>
  )
}
