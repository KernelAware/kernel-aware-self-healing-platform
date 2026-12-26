import { ChevronDown, ArrowRight } from "lucide-react"
import { Panel } from "@/components/kit"
import { cn } from "@/utils/cn"
import { Toggle, TagPill } from "./wizardComponents"

export default function Step1({ form, setForm, onNext, onCancel }) {
  const addTag = v => { const t = v.trim().toLowerCase(); if (t && !form.tags.includes(t)) setForm(f => ({ ...f, tags: [...f.tags, t] })); setForm(f => ({ ...f, tagInput: "" })) }
  const removeTag = t => setForm(f => ({ ...f, tags: f.tags.filter(x => x !== t) }))
  const PMAP = { Critical: "bg-destructive", High: "bg-destructive", Medium: "bg-accent", Low: "bg-muted-foreground" }
  return (
    <div className="flex gap-6 items-start">
      <div className="flex-1 min-w-0">
        <Panel className="p-6">
          <div className="mb-6"><p className="font-mono text-xs uppercase tracking-widest text-primary font-bold">1. BASIC INFORMATION</p><p className="text-xs text-muted-foreground mt-0.5">Define the basic details for your rule.</p></div>
          <div className="space-y-6">
            <div>
              <label className="block text-[11px] text-foreground mb-1.5">Rule Name <span className="text-destructive">*</span></label>
              <input type="text" value={form.ruleName} maxLength={100} onChange={e => setForm(f => ({ ...f, ruleName: e.target.value }))}
                className="w-full rounded-md border border-input bg-field px-3 py-2.5 font-mono text-xs text-foreground focus:border-ring focus:outline-none" placeholder="e.g. High Host CPU" />
              <div className="flex justify-between mt-1">
                <span className="font-mono text-[11px] text-muted-foreground">A human-readable name for this rule.</span>
                <span className="font-mono text-[11px] text-muted-foreground">{form.ruleName.length} / 100</span>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-5">
              <div>
                <label className="block text-[11px] text-foreground mb-1.5">Status</label>
                <div className="flex items-center gap-2.5 rounded-md border border-border bg-card px-3 h-[42px]">
                  <Toggle checked={form.enabled} onChange={v => setForm(f => ({ ...f, enabled: v }))} />
                  <span className="text-xs text-foreground">{form.enabled ? "Enabled" : "Disabled"}</span>
                </div>
                <p className="mt-1 text-[11px] text-muted-foreground">Enable or disable this rule.</p>
              </div>
              <div>
                <label className="block text-[11px] text-foreground mb-1.5">Priority <span className="text-destructive">*</span></label>
                <div className="relative">
                  <span className={cn("pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 inline-block size-2 rounded-full", PMAP[form.priority] || "bg-muted-foreground")} />
                  <select value={form.priority} onChange={e => setForm(f => ({ ...f, priority: e.target.value }))}
                    className="w-full appearance-none rounded-md border border-input bg-field pl-8 pr-8 py-2.5 text-xs text-foreground focus:border-ring focus:outline-none cursor-pointer h-[42px]">
                    {["Critical","High","Medium","Low"].map(p => <option key={p} className="bg-card">{p}</option>)}
                  </select>
                  <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 size-3.5 text-muted-foreground" />
                </div>
                <p className="mt-1 text-[11px] text-muted-foreground">Select the rule priority.</p>
              </div>
              <div>
                <label className="block text-[11px] text-foreground mb-1.5">Rule Owner <span className="text-destructive">*</span></label>
                <div className="relative">
                  <select value={form.owner} onChange={e => setForm(f => ({ ...f, owner: e.target.value }))}
                    className="w-full appearance-none rounded-md border border-input bg-field px-3 pr-8 py-2.5 text-xs text-foreground focus:border-ring focus:outline-none cursor-pointer h-[42px]">
                    {["Admin","DevOps","SRE Team","Security"].map(o => <option key={o} className="bg-card">{o}</option>)}
                  </select>
                  <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 size-3.5 text-muted-foreground" />
                </div>
                <p className="mt-1 text-[11px] text-muted-foreground">Who owns this rule.</p>
              </div>
            </div>
          </div>
          <div className="mt-8 border-t border-border pt-6 flex items-center justify-between">
            <button onClick={onCancel} className="h-9 rounded-md border border-border bg-card px-5 text-xs font-semibold text-foreground hover:bg-secondary transition-colors cursor-pointer">Cancel</button>
            <button onClick={onNext} className="inline-flex h-9 items-center gap-2 rounded-md bg-brand px-5 text-xs font-semibold text-primary-foreground hover:brightness-110 shadow-glow-primary transition-colors cursor-pointer">Next <ArrowRight className="size-3.5" /></button>
          </div>
        </Panel>
      </div>
    </div>
  )
}
