import { useEffect } from "react"
import { AlertTriangle, Lock } from "lucide-react"
import { Panel } from "@/components/kit"
import { SelectBox } from "../wizardComponents"

// --------------------------------------------------
// APPROVED HARDWARE METRICS
// --------------------------------------------------
// Operator labels match the values accepted by the payload builder
// (passed through unchanged) and the Analytics threshold evaluator.

const OPERATOR_SYMBOLS = {
  "Greater Than (>)": ">",
  "Greater Than or Equal (>=)": ">=",
  "Less Than (<)": "<",
  "Less Than or Equal (<=)": "<=",
}

const HARDWARE_METRICS = {
  hardware_cpu_average_temperature_celsius: {
    label: "CPU Average Temperature",
    category: "CPU Temperature",
    unit: "°C",
    operators: [
      "Greater Than (>)",
      "Greater Than or Equal (>=)",
      "Less Than (<)",
      "Less Than or Equal (<=)",
    ],
    defaultOperator: "Greater Than (>)",
  },

  hardware_cpu_max_temperature_celsius: {
    label: "CPU Maximum Core Temperature",
    category: "CPU Temperature",
    unit: "°C",
    operators: [
      "Greater Than (>)",
      "Greater Than or Equal (>=)",
      "Less Than (<)",
      "Less Than or Equal (<=)",
    ],
    defaultOperator: "Greater Than (>)",
  },

  hardware_fan_speed_rpm: {
    label: "Fan Speed",
    category: "Cooling",
    unit: "RPM",
    operators: [
      "Less Than (<)",
      "Less Than or Equal (<=)",
      "Greater Than (>)",
      "Greater Than or Equal (>=)",
    ],
    // A failing or stalled fan is detected by a low RPM reading.
    defaultOperator: "Less Than (<)",
  },

  hardware_disk_temperature_celsius: {
    label: "Disk Temperature",
    category: "Disk Hardware Health",
    unit: "°C",
    operators: [
      "Greater Than (>)",
      "Greater Than or Equal (>=)",
      "Less Than (<)",
      "Less Than or Equal (<=)",
    ],
    defaultOperator: "Greater Than (>)",
  },

  hardware_disk_power_on_hours: {
    label: "Disk Power-On Hours",
    category: "Disk Hardware Health",
    unit: "Hours",
    // Power-on hours only increase; an upper-bound check is the meaningful rule.
    operators: [
      "Greater Than (>)",
      "Greater Than or Equal (>=)",
    ],
    defaultOperator: "Greater Than (>)",
  },
}

const DURATION_UNITS = ["Seconds", "Minutes", "Hours"]
const DEFAULT_DURATION_UNIT = "Minutes"

const EVALUATION_FREQUENCIES = [
  "Every 15 seconds",
  "Every 30 seconds",
  "Every 1 minute",
  "Every 5 minutes",
]
const DEFAULT_EVALUATION_FREQUENCY = "Every 30 seconds"

const inputClass =
  "rounded-md border border-border bg-card px-3 py-2.5 font-mono text-xs text-foreground focus:border-ring focus:outline-none"

// --------------------------------------------------
// COMPONENT
// --------------------------------------------------

export default function Step5Hardware({ form, setForm }) {
  // The metric is owned by Step 4 and is read-only here.
  const selectedMetric = form.hardwareMetric
  const metricInfo = HARDWARE_METRICS[selectedMetric]

  const operator =
    metricInfo && metricInfo.operators.includes(form.condOperator)
      ? form.condOperator
      : metricInfo?.defaultOperator

  const durationUnit = DURATION_UNITS.includes(form.condDurationUnit)
    ? form.condDurationUnit
    : DEFAULT_DURATION_UNIT

  const evaluationFrequency = EVALUATION_FREQUENCIES.includes(form.condInterval)
    ? form.condInterval
    : DEFAULT_EVALUATION_FREQUENCY

  // Keep the shared wizard fields aligned with what this step displays.
  // condOperatorMetric records which metric the operator was chosen for, so a
  // metric change in Step 4 applies that metric's default operator (for
  // example, Less Than (<) for fan speed) without overriding a user's choice.
  useEffect(() => {
    if (!metricInfo) return

    const operatorIsCurrent =
      form.condOperatorMetric === selectedMetric &&
      metricInfo.operators.includes(form.condOperator)

    const updates = {}

    if (!operatorIsCurrent) {
      updates.condOperator = metricInfo.defaultOperator
      updates.condOperatorMetric = selectedMetric
    }

    if (form.condDurationUnit !== durationUnit) {
      updates.condDurationUnit = durationUnit
    }

    if (form.condInterval !== evaluationFrequency) {
      updates.condInterval = evaluationFrequency
    }

    if (Object.keys(updates).length > 0) {
      setForm(f => ({ ...f, ...updates }))
    }
  }, [
    metricInfo,
    selectedMetric,
    form.condOperator,
    form.condOperatorMetric,
    form.condDurationUnit,
    form.condInterval,
    durationUnit,
    evaluationFrequency,
    setForm,
  ])

  const setField = (field, value) =>
    setForm(f => ({ ...f, [field]: value }))

  // --------------------------------------------------
  // UNSUPPORTED / MISSING METRIC
  // --------------------------------------------------

  if (!metricInfo) {
    return (
      <Panel className="p-6">
        <div className="mb-6">
          <p className="font-mono text-[10px] uppercase tracking-widest text-primary font-bold">
            5. Conditions (When)
          </p>
          <p className="text-xs text-muted-foreground mt-0.5">
            Define when this hardware monitoring rule should trigger.
          </p>
        </div>

        <div className="flex gap-2 rounded-md border border-destructive/30 bg-destructive/10 p-3">
          <AlertTriangle className="size-4 text-destructive shrink-0 mt-0.5" />
          <p className="font-mono text-[11px] text-destructive">
            No supported hardware metric is selected. Return to Step 4 and
            choose a hardware metric before configuring conditions.
          </p>
        </div>
      </Panel>
    )
  }

  // --------------------------------------------------
  // UI
  // --------------------------------------------------

  return (
    <Panel className="p-6">

      {/* Header */}
      <div className="mb-6">
        <p className="font-mono text-[10px] uppercase tracking-widest text-primary font-bold">
          5. Conditions (When)
        </p>
        <p className="text-xs text-muted-foreground mt-0.5">
          Define when this hardware monitoring rule should trigger.
        </p>
      </div>

      <div className="space-y-5">

        {/* Selected Metric - Read Only (from Step 4) */}
        <div>
          <label className="block font-mono text-[11px] text-foreground mb-1.5">
            Selected Metric
          </label>

          <div className="relative rounded-md border border-border bg-secondary/40 px-3 py-3 pr-9">
            <div className="flex items-center gap-2">
              <p className="font-mono text-xs text-foreground">
                {metricInfo.label}
              </p>
              <span className="rounded border border-primary/30 bg-primary/10 px-1.5 py-0.5 font-mono text-[10px] text-primary">
                {metricInfo.category}
              </span>
            </div>

            <p className="font-mono text-[10px] text-primary mt-1 break-all">
              {selectedMetric}
            </p>

            <Lock className="absolute right-3 top-3.5 size-3.5 text-muted-foreground" />
          </div>

          <p className="mt-1 font-mono text-[10px] text-muted-foreground">
            Read-only — change the metric in Step 4 (Target &amp; Metric).
          </p>
        </div>

        {/* Operator + Threshold */}
        <div className="grid grid-cols-2 gap-5">
          <div>
            <label className="block font-mono text-[11px] text-foreground mb-1.5">
              Operator <span className="text-destructive">*</span>
            </label>

            <SelectBox
              value={operator}
              options={metricInfo.operators}
              onChange={v =>
                setForm(f => ({
                  ...f,
                  condOperator: v,
                  condOperatorMetric: selectedMetric,
                }))
              }
            />
          </div>

          <div>
            <label className="block font-mono text-[11px] text-foreground mb-1.5">
              Threshold <span className="text-destructive">*</span>
            </label>

            <div className="flex items-center gap-2">
              <input
                type="number"
                step="any"
                min="0"
                value={form.condThreshold ?? ""}
                onChange={e => setField("condThreshold", e.target.value)}
                placeholder="Enter value"
                className={`w-full ${inputClass}`}
              />

              <span className="font-mono text-[11px] text-muted-foreground shrink-0">
                {metricInfo.unit}
              </span>
            </div>
          </div>
        </div>

        {/* Duration */}
        <div>
          <label className="block font-mono text-[11px] text-foreground mb-1.5">
            Duration (How long the condition must persist)
          </label>

          <div className="flex items-center gap-2">
            <input
              type="number"
              min="1"
              step="1"
              value={form.condDuration ?? ""}
              onChange={e => setField("condDuration", e.target.value)}
              className={`w-24 text-center ${inputClass}`}
            />

            <SelectBox
              value={durationUnit}
              options={DURATION_UNITS}
              onChange={v => setField("condDurationUnit", v)}
              className="w-32"
            />
          </div>
        </div>

        {/* Evaluation Frequency */}
        <div>
          <label className="block font-mono text-[11px] text-foreground mb-1.5">
            Evaluation Frequency <span className="text-destructive">*</span>
          </label>

          <SelectBox
            value={evaluationFrequency}
            options={EVALUATION_FREQUENCIES}
            onChange={v => setField("condInterval", v)}
            className="w-48"
          />
        </div>

        {/* Condition Preview (reflects the shared form values) */}
        <div className="rounded-md border border-primary/20 bg-primary/5 p-3 space-y-1">
          <p className="font-mono text-[10px] uppercase tracking-wider text-primary font-bold">
            Condition Preview
          </p>

          <p className="font-mono text-xs text-foreground">
            {metricInfo.label}{" "}
            {OPERATOR_SYMBOLS[operator] || operator}{" "}
            {form.condThreshold !== "" && form.condThreshold != null
              ? form.condThreshold
              : "—"}{" "}
            {metricInfo.unit}{" "}
            for {form.condDuration || "—"}{" "}
            {durationUnit.toLowerCase()}
          </p>

          <p className="font-mono text-[10px] text-muted-foreground">
            Evaluated {evaluationFrequency.toLowerCase()}
          </p>

          <p className="font-mono text-[10px] text-muted-foreground">
            Prometheus:{" "}
            <span className="text-primary">{selectedMetric}</span>
          </p>
        </div>
      </div>
    </Panel>
  )
}
