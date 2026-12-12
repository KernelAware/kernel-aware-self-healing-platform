import { Panel } from "@/components/kit"
import { cn } from "@/utils/cn"
import { Radio } from "./wizardComponents"
import { MONITOR_SOURCES } from "./wizardConstants"

export default function Step3({ form, setForm }) {

          console.log(
    "CURRENT FORM - form 3:\n",
    JSON.stringify(form, null, 2)
  )

  return (
    <Panel className="p-6">
      <div className="mb-6"><p className="font-mono text-[10px] uppercase tracking-widest text-primary font-bold">3. Monitor (Data Source)</p><p className="text-xs text-muted-foreground mt-0.5">What do you want to monitor?</p></div>
      <div className="grid grid-cols-2 gap-3">
        {MONITOR_SOURCES.map(src => { const Icon = src.icon; const sel = form.monitorSource === src.id; return (
          <label key={src.id} onClick={() => setForm(f => {
              if (f.monitorSource === src.id) return f;
              const base = {
                ...f,
                monitorSource: src.id,
                targets: [],
                recovery: {
                  required: f.recovery?.required ?? true,
                  metric: [],
                },
                recoveryThreshold: "",
                recoveryDuration: "",
                condOperatorMetric: "",
              };
              if (src.id === "network") {
                return { ...base, metric: "", targetType: "", aggregation: "Average (60s)", condMetric: "Error Rate (errors/sec)", condThreshold: "", recoveryThreshold: "", condInterval: "Every 20 seconds", actionType: "alert" };
              } else if (src.id === "disk") {
                const targets = Array.isArray(f.targets)
                  ? f.targets.filter(target => !["host", "disk", "filesystem", "partition", "process"].includes(String(target?.type || "").toLowerCase()))
                  : [];
                return {
                  ...base,
                  targets,
                  selectionType: "",
                  processId: "",
                  processName: "",
                  partitionDevice: "",
                  metric: "",
                  targetType: "Partition (Mount Point)",
                  aggregation: "Average (60s)",
                  condMetric: "",
                  condThreshold: "",
                  recoveryThreshold: "",
                  condInterval: "Every 30 seconds",
                  actionType: "alert",
                  diskMetricCategory: "Disk",
                  mountPoint: "",
                };
              } else if (src.id === "memory") {
                return { ...base, metric: "system_memory_usage_percent", targetType: "Host", aggregation: "Latest", condMetric: "system_memory_usage_percent",condOperator: "Greater Than (>)", condThreshold: "",condDurationUnit: "Minutes", recoveryThreshold: "", condInterval: "Every 30 seconds", actionType: "alert", memoryCategory: "ram", memoryMetric: "system_memory_usage_percent" };
              } else if (src.id === "hardware") {
                return { ...base, metric: "hardware_cpu_average_temperature_celsius", targetType: "Host", aggregation: "Average (Avg)", condMetric: "hardware_cpu_average_temperature_celsius", condOperator: "Greater Than (>)", condThreshold: "", condDuration: "", condDurationUnit: "Minutes", recoveryThreshold: "", condInterval: "Every 30 seconds", actionType: "alert", hardwareCategory: "CPU Temperature", hardwareMetric: "hardware_cpu_average_temperature_celsius" };
              } else if (src.id === "cpu") {
                return { ...base, metric: "cpu_usage_percent", targetType: "host", condMetric: "cpu_usage_percent", condOperator: "Greater Than (>)", condThreshold: "", condDuration: "5", condDurationUnit: "Minutes", actionType: "create-incident" };
              }else if (src.id === "process"){

              }
              return base;
            })}
            className={cn("flex items-center gap-3 rounded-md border p-3 cursor-pointer transition-colors", sel ? "border-primary bg-primary/5" : "border-border hover:border-primary/30")}>
            <div className={cn("flex size-9 shrink-0 items-center justify-center rounded-md", src.cls)}><Icon className="size-4" /></div>
            <div className="flex-1 min-w-0"><p className="font-mono text-xs font-semibold text-foreground">{src.title}</p><p className="font-mono text-[10px] text-muted-foreground">{src.desc}</p></div>
            <Radio checked={sel} />
          </label>
        )})}
      </div>
    </Panel>
  )
}
