import React, { useEffect, useState } from 'react'
import { Download, RefreshCw, Radio, Wifi, WifiOff } from 'lucide-react'
import { PageHeader, ActionButton, Panel, PanelHeader, StatusBadge } from '@/components/kit'
import NetworkSpeedDisplay from '@/components/network/NetworkSpeedDisplay'
import NetworkTrafficGraph from '@/components/network/NetworkTrafficGraph'
import ConnectionsTable from '@/components/network/ConnectionsTable'
import { getNetworkInterfaces } from '@/services/api'

export default function NetworkPage() {
  const [networkInterfaces, setNetworkInterfaces] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let isMounted = true

    async function loadNetworkInterfaces() {
      try {
        setLoading(true)
        setError('')

        const response = await getNetworkInterfaces()

        if (isMounted) {
          setNetworkInterfaces(
            Array.isArray(response?.network_interfaces)
              ? response.network_interfaces
              : []
          )
        }

      } catch (err) {
        if (isMounted) {
          setError(err.message || 'Failed to load network interfaces')
        }

      } finally {
        if (isMounted) {
          setLoading(false)
        }
      }
    }

    loadNetworkInterfaces()

    return () => {
      isMounted = false
    }
  }, [])
  return (
    <>
      <PageHeader
        title="Network Telemetry"
        description="Real-time kernel-level traffic analysis across all active interfaces. Monitoring packet integrity and autonomous healing of routing bottlenecks."
        actions={
          <>
            <ActionButton variant="primary" icon={RefreshCw}>Reboot Interface</ActionButton>
            <ActionButton icon={Download}>Export PCAP</ActionButton>
          </>
        }
      />

      <div className="space-y-4">
        <NetworkSpeedDisplay />

        <NetworkTrafficGraph />

        {/* Change the grid wrapper or the ConnectionsTable container */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Left Panel takes 1 column */}
          <Panel>
            <PanelHeader title="Interface Diagnostics" icon={Radio} />

            <div className="flex max-h-96 flex-col gap-3 overflow-y-auto p-4 pt-0">

              {loading && (
                <p className="py-4 text-center text-sm text-muted-foreground">
                  Loading network interfaces...
                </p>
              )}

              {!loading && error && (
                <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3">
                  <p className="text-sm text-destructive">
                    {error}
                  </p>
                </div>
              )}

              {!loading && !error && networkInterfaces.length === 0 && (
                <p className="py-4 text-center text-sm text-muted-foreground">
                  No network interfaces found for this system.
                </p>
              )}

              {!loading && !error && networkInterfaces.map((networkInterface) => {
                const status = String(
                  networkInterface.operational_status || 'UNKNOWN'
                ).toUpperCase()

                const isUp = status === 'UP'
                const isDown = status === 'DOWN'

                const isWifi =
                  networkInterface.interface_type === 'Wi-Fi'

                const InterfaceIcon = isWifi
                  ? (isUp ? Wifi : WifiOff)
                  : Radio

                return (
                  <div
                    key={networkInterface.id}
                    className={`rounded-md border border-l-4 p-3 transition-colors ${
                      isUp
                        ? 'border-emerald-500/40 border-l-emerald-500 bg-emerald-500/5'
                        : isDown
                          ? 'border-rose-500/40 border-l-rose-500 bg-rose-500/5'
                          : 'border-border border-l-muted-foreground bg-secondary/30'
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-2 font-mono text-sm">
                      <InterfaceIcon
                        className={`size-4 shrink-0 ${
                          isUp
                            ? 'text-primary'
                            : 'text-muted-foreground'
                        }`}
                      />

                      <div className="flex min-w-0 flex-col">
                        <span className="truncate font-medium">
                          {networkInterface.interface_name}
                        </span>

                        <span className="text-xs text-muted-foreground">
                          {networkInterface.interface_type || 'Unknown'}
                        </span>
                      </div>

                      <div className="ml-auto shrink-0">
                        <span
                          className={`rounded-md border px-2 py-1 text-[10px] font-semibold tracking-wide ${
                            isUp
                              ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-400'
                              : isDown
                                ? 'border-rose-500/40 bg-rose-500/15 text-rose-400'
                                : 'border-border bg-secondary text-muted-foreground'
                          }`}
                        >
                          {status}
                        </span>
                      </div>
                    </div>

                    <div className="mt-3 grid grid-cols-1 gap-2 font-mono text-[11px]">
                      <div className="flex justify-between gap-2">
                        <span className="text-muted-foreground">
                          IP ADDRESS
                        </span>

                        <span className="break-all text-foreground text-right">
                          {networkInterface.ip_address || 'Not assigned'}
                        </span>
                      </div>

                      <div className="flex justify-between gap-2">
                        <span className="text-muted-foreground">
                          MAC ADDRESS
                        </span>

                        <span className="break-all text-foreground text-right">
                          {networkInterface.mac_address || 'Unavailable'}
                        </span>
                      </div>
                    </div>
                  </div>
                )
              })}

            </div>
          </Panel>

          {/* Right Panel spans the remaining 2 columns */}
          <div className="lg:col-span-2">
            <ConnectionsTable />
          </div>
        </div>
      </div>
    </>
  )
}
