import {
  Cpu, HardDrive, Network, Server, ScrollText, Layers, Settings, Database, CircuitBoard,
  Activity, RefreshCw, Play, Square, X, Trash2, TrendingUp, Shield, Code, Terminal,
  Zap, Bell, Users,
} from "lucide-react"

export const STEP_DEFS = [
  { num: 1, label: "Basic Info" }, { num: 2, label: "Scope" }, { num: 3, label: "Monitor" },
  { num: 4, label: "Target & Metric" }, { num: 5, label: "Conditions" }, { num: 6, label: "Severity" },
  { num: 7, label: "Actions" }, { num: 8, label: "Safety" }, { num: 9, label: "Retry & Cooldown" },
  { num: 10, label: "Verification" }, { num: 11, label: "Notifications" }, { num: 12, label: "Schedule" }, { num: 13, label: "Review" },
]

export const MONITOR_SOURCES = [
  { id: "cpu", title: "CPU", desc: "Processor metrics", icon: Cpu, cls: "border border-primary/25 bg-primary/10 text-primary" },
  { id: "memory", title: "Memory", desc: "Memory metrics", icon: Database, cls: "border border-accent/25 bg-accent/10 text-accent" },
  { id: "disk", title: "Disk", desc: "Disk & I/O metrics", icon: HardDrive, cls: "border border-warning/25 bg-warning/10 text-warning" },
  { id: "hardware", title: "Hardware", desc: "Hardware health", icon: CircuitBoard, cls: "border border-primary/25 bg-primary/10 text-primary" },
  { id: "network", title: "Network", desc: "Network metrics", icon: Network, cls: "border border-accent/25 bg-accent/10 text-accent" },
  { id: "process", title: "Process", desc: "Process metrics", icon: Activity, cls: "border border-warning/25 bg-warning/10 text-warning" },
  { id: "service", title: "Service", desc: "Service status", icon: Server, cls: "border border-primary/25 bg-primary/10 text-primary" },
  { id: "logs", title: "Logs", desc: "Log patterns", icon: ScrollText, cls: "border border-border bg-muted text-muted-foreground" },
  { id: "ebpf", title: "eBPF / Kernel", desc: "Kernel events", icon: Layers, cls: "border border-accent/25 bg-accent/10 text-accent" },
  { id: "custom", title: "Custom Metric", desc: "External/Custom metrics", icon: Settings, cls: "border border-border bg-muted text-muted-foreground" },
]

export const ACTION_TYPES = [
  { id: "alert", title: "Alert", desc: "Create incident and notify.", bg: "border border-emerald-600/20 bg-emerald-500/10 text-emerald-700 dark:border-emerald-400/25 dark:text-emerald-300", icon: Shield },
  { id: "restart-service", title: "Restart Service", desc: "Restart a system service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: RefreshCw },
  { id: "start-service", title: "Start Service", desc: "Start a stopped service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: Play },
  { id: "stop-service", title: "Stop Service", desc: "Stop a running service managed by the system.", bg: "border border-orange-600/20 bg-orange-500/10 text-orange-700 dark:border-orange-400/25 dark:text-orange-300", icon: Square },
  { id: "kill-process", title: "Kill Process", desc: "Terminate a misbehaving process.", bg: "border border-red-600/20 bg-red-500/10 text-red-700 dark:border-red-400/25 dark:text-red-300", icon: X },
  { id: "clear-cache", title: "Clear Cache / Logs", desc: "Clear system cache or log files.", bg: "border border-rose-600/20 bg-rose-500/10 text-rose-700 dark:border-rose-400/25 dark:text-rose-300", icon: Trash2 },
  { id: "free-disk", title: "Free Disk Space", desc: "Free up disk space using system cleanup tasks.", bg: "border border-teal-600/20 bg-teal-500/10 text-teal-700 dark:border-teal-400/25 dark:text-teal-300", icon: HardDrive },
  { id: "scale-resources", title: "Scale Resources", desc: "Scale infrastructure resources (compute / storage / network).", bg: "border border-yellow-600/20 bg-yellow-500/10 text-yellow-700 dark:border-yellow-400/25 dark:text-yellow-300", icon: TrendingUp },
  { id: "isolate-node", title: "Isolate Node", desc: "Isolate the affected node from the cluster.", bg: "border border-purple-600/20 bg-purple-500/10 text-purple-700 dark:border-purple-400/25 dark:text-purple-300", icon: Shield },
  { id: "run-automation", title: "Run Automation", desc: "Execute a predefined automation script.", bg: "border border-indigo-600/20 bg-indigo-500/10 text-indigo-700 dark:border-indigo-400/25 dark:text-indigo-300", icon: Code },
  { id: "run-command", title: "Run Command", desc: "Execute a system command on the target host.", bg: "border border-slate-600/20 bg-slate-500/10 text-slate-700 dark:border-slate-400/25 dark:text-slate-300", icon: Terminal },
  { id: "trigger-webhook", title: "Trigger Webhook", desc: "Trigger an external webhook integration.", bg: "border border-pink-600/20 bg-pink-500/10 text-pink-700 dark:border-pink-400/25 dark:text-pink-300", icon: Zap },
  { id: "send-notification", title: "Send Notification", desc: "Send alert/notification to configured channels.", bg: "border border-amber-600/20 bg-amber-500/10 text-amber-700 dark:border-amber-400/25 dark:text-amber-300", icon: Bell },
  { id: "create-incident", title: "Create Incident", desc: "Create an incident for tracking and manual investigation.", bg: "border border-sky-600/20 bg-sky-500/10 text-sky-700 dark:border-sky-400/25 dark:text-sky-300", icon: Shield },
  { id: "require-approval", title: "Require Approval", desc: "Pause execution and wait for manual approval.", bg: "border border-slate-600/20 bg-slate-500/10 text-slate-700 dark:border-slate-400/25 dark:text-slate-300", icon: Users },
]

export const ACTION_TYPES_PROCESSES = [
  { id: "alert", title: "Alert", desc: "Create incident and notify.", bg: "border border-emerald-600/20 bg-emerald-500/10 text-emerald-700 dark:border-emerald-400/25 dark:text-emerald-300", icon: Shield },
  { id: "restart-service", title: "Restart Service / process", desc: "Restart a system service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: RefreshCw },
  { id: "start-service", title: "Start Service / process", desc: "Start a stopped service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: Play },
  { id: "stop-service", title: "Stop Service / process", desc: "Stop a running service managed by the system.", bg: "border border-orange-600/20 bg-orange-500/10 text-orange-700 dark:border-orange-400/25 dark:text-orange-300", icon: Square },
  { id: "kill-process", title: "Kill Process / process", desc: "Terminate a misbehaving process.", bg: "border border-red-600/20 bg-red-500/10 text-red-700 dark:border-red-400/25 dark:text-red-300", icon: X },
  { id: "run-automation", title: "Run Automation", desc: "Execute a predefined automation script.", bg: "border border-indigo-600/20 bg-indigo-500/10 text-indigo-700 dark:border-indigo-400/25 dark:text-indigo-300", icon: Code },
  { id: "run-command", title: "Run Command", desc: "Execute a system command on the target host.", bg: "border border-slate-600/20 bg-slate-500/10 text-slate-700 dark:border-slate-400/25 dark:text-slate-300", icon: Terminal },
  { id: "send-notification", title: "Send Notification", desc: "Send alert/notification to configured channels.", bg: "border border-amber-600/20 bg-amber-500/10 text-amber-700 dark:border-amber-400/25 dark:text-amber-300", icon: Bell },
  { id: "create-incident", title: "Create Incident", desc: "Create an incident for tracking and manual investigation.", bg: "border border-sky-600/20 bg-sky-500/10 text-sky-700 dark:border-sky-400/25 dark:text-sky-300", icon: Shield },
]

export const ACTION_TYPES_NETWORK = [
  { id: "alert", title: "Alert", desc: "Create incident and notify.", bg: "border border-emerald-600/20 bg-emerald-500/10 text-emerald-700 dark:border-emerald-400/25 dark:text-emerald-300", icon: Shield },
  { id: "restart-service", title: "Restart Service", desc: "Restart a system service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: RefreshCw },
  { id: "start-service", title: "Start Service", desc: "Start a stopped service managed by the system.", bg: "border border-blue-600/20 bg-blue-500/10 text-blue-700 dark:border-blue-400/25 dark:text-blue-300", icon: Play },
  { id: "stop-service", title: "Stop Service", desc: "Stop a running service managed by the system.", bg: "border border-orange-600/20 bg-orange-500/10 text-orange-700 dark:border-orange-400/25 dark:text-orange-300", icon: Square },
  { id: "scale-resources", title: "Scale Resources", desc: "Scale infrastructure resources (compute / storage / network).", bg: "border border-yellow-600/20 bg-yellow-500/10 text-yellow-700 dark:border-yellow-400/25 dark:text-yellow-300", icon: TrendingUp },
  { id: "isolate-node", title: "Isolate Node", desc: "Isolate the affected node from the cluster.", bg: "border border-purple-600/20 bg-purple-500/10 text-purple-700 dark:border-purple-400/25 dark:text-purple-300", icon: Shield },
  { id: "run-automation", title: "Run Automation", desc: "Execute a predefined automation script.", bg: "border border-indigo-600/20 bg-indigo-500/10 text-indigo-700 dark:border-indigo-400/25 dark:text-indigo-300", icon: Code },
  { id: "run-command", title: "Run Command", desc: "Execute a system command on the target host.", bg: "border border-slate-600/20 bg-slate-500/10 text-slate-700 dark:border-slate-400/25 dark:text-slate-300", icon: Terminal },
  { id: "trigger-webhook", title: "Trigger Webhook", desc: "Trigger an external webhook integration.", bg: "border border-pink-600/20 bg-pink-500/10 text-pink-700 dark:border-pink-400/25 dark:text-pink-300", icon: Zap },
  { id: "send-notification", title: "Send Notification", desc: "Send alert/notification to configured channels.", bg: "border border-amber-600/20 bg-amber-500/10 text-amber-700 dark:border-amber-400/25 dark:text-amber-300", icon: Bell },
  { id: "create-incident", title: "Create Incident", desc: "Create an incident for tracking and manual investigation.", bg: "border border-sky-600/20 bg-sky-500/10 text-sky-700 dark:border-sky-400/25 dark:text-sky-300", icon: Shield },
  { id: "require-approval", title: "Require Approval", desc: "Pause execution and wait for manual approval.", bg: "border border-slate-600/20 bg-slate-500/10 text-slate-700 dark:border-slate-400/25 dark:text-slate-300", icon: Users },
]


export const INITIAL_FORM = {
  ruleName: "",
  enabled: false,
  priority: "Medium",
  owner: "Admin",
  environment: "Production",
  region: "US-East-1",
  applyTo: "",
  monitorSource: "",
  targets: [],

  /*
   targets: [
      {
        type: "process",
        name: "nginx",
        host: "web-01.prod.local",
        metrics: [
          name:cpu_usage,
          conditions: [
            {
              metric: "process_cpu_percent",
              operator: ">",
              threshold: 90,
              duration: 300,
              evaluationFrequency: 30,
              requiredOccurrences: 5
            }
          ]
        ]
      }
    ]
  */

  severity: "Warning",
  actions: [],
  /*
    Example:

    actions: [
      {
        type: "RESTART_SERVICE"
        action_script:null
      }
    ]
  */
  safety: {
    autoExec: false,
    approvalRequired: "always",
    allowedDuring: "Always",
  },

  retry: {
    maxAttempts: 0,
    cooldownMinutes: 0,
    suppressDuplicates: true,
  },

  recovery: {
    required: true,
    metric: []
  },

  /*
  {
        metrics: [
          {
            name: "cpu_usage",
            conditions: [
              {
                metric: "process_cpu_percent",
                operator: ">",
                threshold: 90,
                duration: 300
              }
            ]
          }
        ]
      }

   */

  notifications: {
    events: [],
    channels: [],
    recipients: [],
  },

  schedule: {
    activation: "Always Active",
    timezone: "UTC",
    days: [],
    startTime: "",
    endTime: "",
  },
}
