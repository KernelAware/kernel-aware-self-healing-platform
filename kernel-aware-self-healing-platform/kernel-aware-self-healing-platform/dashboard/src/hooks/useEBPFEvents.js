import { useEffect, useState } from "react"
import { fetchIncidentEBPFEvents } from "@/services/ebpfEvents"

const REFRESH_MS = 5000

function isFinal(response) {
  // With a reason, the backend ran no search and caught_up stays null.
  return Boolean(response.reason) || !response.applicable || (response.window_complete && response.caught_up)
}

export function useEBPFEvents(incident) {
  const incidentId = incident?.id
  const [state, setState] = useState({ incidentId: null, response: null, error: null, refreshing: false })

  useEffect(() => {
    if (!incidentId) return undefined
    const controller = new AbortController()
    let timer

    async function load() {
      let done = false
      try {
        const response = await fetchIncidentEBPFEvents(incidentId, { signal: controller.signal })
        if (controller.signal.aborted) return
        done = isFinal(response)
        setState({ incidentId, response, error: null, refreshing: !done })
      } catch (error) {
        if (controller.signal.aborted) return
        // Keep the events already shown, and try again.
        setState(previous => ({
          incidentId,
          response: previous.incidentId === incidentId ? previous.response : null,
          error: error.message,
          refreshing: false,
        }))
      }
      // Scheduled after the response, so requests never overlap.
      if (!done) timer = setTimeout(load, REFRESH_MS)
    }

    load()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [incidentId])

  // Never show the previous alert's events under a newly selected alert.
  const current = Boolean(incidentId) && state.incidentId === incidentId
  return {
    response: current ? state.response : null,
    error: current ? state.error : null,
    refreshing: current && state.refreshing,
  }
}
