import React, { useEffect, useMemo, useState } from 'react'
import {
  Check,
  ChevronDown,
  CircleUser,
  Copy,
  KeyRound,
  LockKeyhole,
  Monitor,
  Pencil,
  Plus,
  RefreshCw,
  Server,
  ShieldCheck,
  Trash2,
  UserRoundPlus,
} from 'lucide-react'
import { ActionButton, Panel, StatusBadge } from '@/components/kit'
import { createMember, createSystem, getOrganizationMembers, getUserSystems } from '@/services/api'
import { getCurrentUserId } from '@/services/auth'

const tabs = [
  { id: 'profile', label: 'Personal profile' },
  { id: 'systems', label: 'Connected systems' },
  { id: 'members', label: 'Members & access' },
]

const initialSystems = [
  { host: 'prod-api-01', ip: '10.0.1.12', os: 'Ubuntu 24.04 LTS', arch: 'x86_64', environment: 'Production', status: 'Active' },
  { host: 'staging-worker-02', ip: '10.0.2.18', os: 'Debian 12', arch: 'aarch64', environment: 'Staging', status: 'Active' },
]

const initialMembers = [
  { name: 'Alex Morgan', email: 'alex@kernelsentinel.ai', role: 'Owner', key: 'Personal account', systems: ['All systems'] },
  { name: 'Sam Rivera', email: 'sam@kernelsentinel.ai', role: 'Operator', key: 'ks_live_••••••••8c21', systems: ['prod-api-01'] },
]

function generateAccessKey() {
  return `ks_live_${crypto.randomUUID().replaceAll('-', '')}`
}

function maskAccessKey(accessKey) {
  return accessKey ? `ks_live_••••••••${accessKey.slice(-4)}` : 'ks_live_••••••••a9f2'
}

function Field({ label, children, hint }) {
  return (
    <label className="block space-y-1.5">
      <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">{label}</span>
      {children}
      {hint && <span className="block text-[10px] text-muted-foreground">{hint}</span>}
    </label>
  )
}

function TextInput({ className = '', ...props }) {
  return <input {...props} className={`h-10 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground outline-none transition-colors placeholder:text-muted-foreground focus:border-ring ${className}`} />
}

function SelectInput({ children, ...props }) {
  return (
    <div className="relative">
      <select {...props} className="h-10 w-full appearance-none rounded-md border border-input bg-background px-3 pr-9 text-sm text-foreground outline-none focus:border-ring">
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
    </div>
  )
}

function SectionHeader({ icon: Icon, title, description, count, action }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-border px-5 py-4 sm:px-6">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary"><Icon className="size-4" /></div>
        <div>
          <h2 className="font-semibold text-foreground">{title}</h2>
          <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>
        </div>
      </div>
      <div className="flex items-center gap-3">{action}{count && <span className="rounded border border-primary/30 bg-primary/10 px-2 py-1 font-mono text-[10px] uppercase tracking-wider text-primary">{count}</span>}</div>
    </div>
  )
}

function ProfileTab() {
  const [form, setForm] = useState({ name: 'Alex Morgan', email: 'alex@kernelsentinel.ai', title: 'Platform engineer', timezone: 'UTC +05:30 · Kolkata' })
  const [saved, setSaved] = useState(false)
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))

  const save = () => {
    setSaved(true)
    window.setTimeout(() => setSaved(false), 2500)
  }

  return (
    <Panel className="overflow-hidden">
      <SectionHeader icon={CircleUser} title="Personal profile" description="Manage your account details, preferences, and security." count="01 / profile" />
      <div className="grid gap-6 p-5 sm:p-6 lg:grid-cols-[1fr_250px]">
        <div className="space-y-6">
          <div className="flex items-center gap-4">
            <div className="flex size-16 items-center justify-center rounded-full border border-primary/40 bg-primary/10 text-xl font-semibold text-primary shadow-glow-primary">AM</div>
            <div>
              <p className="font-semibold text-foreground">Alex Morgan</p>
              <p className="text-xs text-muted-foreground">Workspace owner · Platform engineering</p>
              <button className="mt-2 inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-primary hover:underline"><Pencil className="size-3" /> Change photo</button>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name"><TextInput value={form.name} onChange={update('name')} /></Field>
            <Field label="Email address"><TextInput type="email" value={form.email} onChange={update('email')} /></Field>
            <Field label="Job title"><TextInput value={form.title} onChange={update('title')} /></Field>
            <Field label="Time zone"><SelectInput value={form.timezone} onChange={update('timezone')}><option>UTC +05:30 · Kolkata</option><option>UTC +00:00 · London</option><option>UTC -05:00 · New York</option></SelectInput></Field>
          </div>
          <div className="flex flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-muted-foreground">Your email is verified. Account details are private.</p>
            <div className="flex gap-2"><ActionButton onClick={() => setForm({ name: 'Alex Morgan', email: 'alex@kernelsentinel.ai', title: 'Platform engineer', timezone: 'UTC +05:30 · Kolkata' })}>Discard changes</ActionButton><ActionButton variant="primary" onClick={save}>{saved ? 'Saved' : 'Save changes'}</ActionButton></div>
          </div>
        </div>

        <div className="rounded-md border border-border bg-background/70 p-4">
          <div className="flex items-center justify-between"><h3 className="text-sm font-semibold">Account security</h3><ShieldCheck className="size-4 text-primary" /></div>
          <StatusBadge tone="success" className="mt-4">2FA enabled</StatusBadge>
          <p className="mt-3 text-xs leading-5 text-muted-foreground">An authenticator app protects your account and connected systems.</p>
          <ActionButton className="mt-4 w-full justify-center" icon={LockKeyhole}>Change password</ActionButton>
          <p className="mt-4 font-mono text-[9px] uppercase tracking-wider text-muted-foreground">Last sign-in: Today, 09:24 UTC</p>
        </div>
      </div>
    </Panel>
  )
}

function SystemsTab() {
  const [systems, setSystems] = useState([])
  const [loadingSystems, setLoadingSystems] = useState(true)
  const [showSystemForm, setShowSystemForm] = useState(false)
  const [form, setForm] = useState({ host: '', ip: '', os: 'Ubuntu', version: '24.04 LTS', arch: 'x86_64', environment: 'Production', status: 'Active' })
  const [editingHost, setEditingHost] = useState(null)
  const [saving, setSaving] = useState(false)
  const [systemError, setSystemError] = useState('')
  useEffect(() => {
    const userId = getCurrentUserId()
    if (!userId) {
      setSystemError('Your operator identity is not available. Sign in again to load your systems.')
      setLoadingSystems(false)
      return
    }

    getUserSystems(userId)
      .then((storedSystems) => {
        setSystems(storedSystems.map((system) => ({
          id: system.id,
          host: system.hostname,
          ip: system.ip_address,
          os: `${system.os_name} ${system.os_version}`,
          arch: system.architecture,
          environment: system.environment,
          status: system.status,
        })))
      })
      .catch((error) => setSystemError(error.message || 'Failed to load your systems.'))
      .finally(() => setLoadingSystems(false))
  }, [])
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const resetForm = () => {
    setForm({ host: '', ip: '', os: 'Ubuntu', version: '24.04 LTS', arch: 'x86_64', environment: 'Production', status: 'Active' })
    setEditingHost(null)
    setShowSystemForm(false)
  }
  const editSystem = (system) => {
    const [os, ...versionParts] = system.os.split(' ')
    setForm({ host: system.host, ip: system.ip, os, version: versionParts.join(' '), arch: system.arch, environment: system.environment, status: system.status })
    setEditingHost(system.host)
    setShowSystemForm(true)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  const saveSystem = async (event) => {
    event.preventDefault()
    if (!form.host || !form.ip) return
    setSystemError('')
    const nextSystem = { host: form.host, ip: form.ip, os: `${form.os} ${form.version}`, arch: form.arch, environment: form.environment, status: form.status }
    if (editingHost) {
      setSystems((current) => current.map((system) => system.host === editingHost ? nextSystem : system))
      resetForm()
      return
    }

    const userId = getCurrentUserId()
    if (!userId) {
      setSystemError('Your operator identity is not available. Sign in again before creating a system.')
      return
    }

    setSaving(true)
    try {
      const storedSystem = await createSystem({
        user_id: userId,
        hostname: nextSystem.host,
        ip_address: nextSystem.ip,
        os_name: form.os,
        os_version: form.version,
        architecture: nextSystem.arch,
        environment: nextSystem.environment,
        status: nextSystem.status,
      })
      setSystems((current) => [...current, {
        id: storedSystem.id,
        host: storedSystem.hostname,
        ip: storedSystem.ip_address,
        os: `${storedSystem.os_name} ${storedSystem.os_version}`,
        arch: storedSystem.architecture,
        environment: storedSystem.environment,
        status: storedSystem.status,
      }])
      resetForm()
    } catch (error) {
      setSystemError(error.message || 'Failed to create system.')
    } finally {
      setSaving(false)
    }
  }
  const startNewSystem = () => {
    setForm({ host: '', ip: '', os: 'Ubuntu', version: '24.04 LTS', arch: 'x86_64', environment: 'Production', status: 'Active' })
    setEditingHost(null)
    setShowSystemForm(true)
    window.setTimeout(() => {
      document.getElementById('new-system-form')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      document.getElementById('system-host')?.focus()
    }, 0)
  }

  return (
    <Panel className="overflow-hidden">
      <SectionHeader icon={Server} title="Connected systems" description="Register hosts to start monitoring their health and performance." action={<ActionButton type="button" variant="primary" icon={Plus} onClick={startNewSystem}>Add new system</ActionButton>} count={`${String(systems.length).padStart(2, '0')} / systems`} />
      {showSystemForm && <form id="new-system-form" onSubmit={saveSystem} className="m-5 rounded-md border border-border bg-background/45 p-4 sm:m-6">
        <div className="mb-4 flex items-center justify-between"><h3 className="text-sm font-semibold">{editingHost ? 'Edit system' : 'Create a new system'}</h3><span className="font-mono text-[10px] text-muted-foreground">All fields are required</span></div>
        {systemError && <p role="alert" className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{systemError}</p>}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Host name"><TextInput id="system-host" required value={form.host} onChange={update('host')} placeholder="prod-api-03" /></Field>
          <Field label="IP address"><TextInput required value={form.ip} onChange={update('ip')} placeholder="10.0.1.24" /></Field>
          <Field label="OS name"><SelectInput value={form.os} onChange={update('os')}><option>Ubuntu</option><option>Debian</option><option>Amazon Linux</option><option>Windows Server</option></SelectInput></Field>
          <Field label="OS version"><SelectInput value={form.version} onChange={update('version')}><option>24.04 LTS</option><option>22.04 LTS</option><option>12</option><option>2022</option></SelectInput></Field>
          <Field label="Architecture"><SelectInput value={form.arch} onChange={update('arch')}><option>x86_64</option><option>aarch64</option></SelectInput></Field>
          <Field label="Environment"><SelectInput value={form.environment} onChange={update('environment')}><option>Production</option><option>Staging</option><option>Development</option></SelectInput></Field>
          <Field label="Status"><SelectInput value={form.status} onChange={update('status')}><option>Active</option><option>Pending</option><option>Maintenance</option></SelectInput></Field>
          <div className="flex items-end gap-2"><ActionButton type="submit" disabled={saving} variant="primary" icon={editingHost ? Check : undefined} className="flex-1 justify-center">{saving ? 'Saving...' : editingHost ? 'Save changes' : 'Create system'}</ActionButton>{editingHost && <ActionButton type="button" onClick={resetForm}>Cancel</ActionButton>}</div>
        </div>
      </form>}
      <div className="px-5 pb-5 sm:px-6 sm:pb-6">
        <div className="mb-3 flex items-center justify-between"><h3 className="font-mono text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">Registered systems</h3><span className="text-xs text-muted-foreground">{systems.length} systems</span></div>
        <div className="overflow-x-auto rounded-md border border-border"><table className="w-full min-w-[720px] text-left"><thead className="bg-secondary/50"><tr className="font-mono text-[9px] uppercase tracking-wider text-muted-foreground"><th className="px-3 py-3">Host / IP</th><th className="px-3 py-3">Operating system</th><th className="px-3 py-3">Architecture</th><th className="px-3 py-3">Environment</th><th className="px-3 py-3">Status</th><th className="w-[220px] px-3 py-3">Action</th></tr></thead><tbody>{loadingSystems ? <tr><td colSpan="6" className="px-3 py-8 text-center font-mono text-xs text-muted-foreground">Loading your systems...</td></tr> : systems.length === 0 ? <tr><td colSpan="6" className="px-3 py-8 text-center font-mono text-xs text-muted-foreground">No systems are assigned to this user.</td></tr> : systems.map((system) => <tr key={`${system.id || system.host}-${system.ip}`} className="border-t border-border text-xs"><td className="px-3 py-3"><p className="font-medium text-foreground">{system.host}</p><p className="mt-1 font-mono text-[10px] text-muted-foreground">{system.ip}</p></td><td className="px-3 py-3 text-muted-foreground">{system.os}</td><td className="px-3 py-3 font-mono text-[10px] text-muted-foreground">{system.arch}</td><td className="px-3 py-3 text-muted-foreground">{system.environment}</td><td className="px-3 py-3"><StatusBadge tone={system.status === 'active' || system.status === 'Active' ? 'success' : 'warning'}>{system.status}</StatusBadge></td><td className="w-[220px] px-3 py-3"><div className="flex w-full items-center justify-between gap-3"><button type="button" onClick={() => editSystem(system)} className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline"><Pencil className="size-3.5" /> Edit</button><button type="button" onClick={() => setSystems((current) => current.filter((item) => item !== system))} className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-destructive"><Trash2 className="size-3.5" /> Remove</button></div></td></tr>)}</tbody></table></div>
      </div>
    </Panel>
  )
}

function MembersTab() {
  const [members, setMembers] = useState([])
  const [availableSystems, setAvailableSystems] = useState(initialSystems)
  const [memberError, setMemberError] = useState('')
  const [showMemberForm, setShowMemberForm] = useState(false)
  const [form, setForm] = useState({ name: '', email: '', role: 'Operator', key: '', systems: [] })
  const [editingEmail, setEditingEmail] = useState(null)
  const [copied, setCopied] = useState(false)
  useEffect(() => {
    const userId = getCurrentUserId()
    if (!userId) {
      setMemberError('Your operator identity is not available. Sign in again to load members.')
      return
    }

    getOrganizationMembers(userId)
      .then((storedMembers) => setMembers(storedMembers.map((member) => ({
        id: member.member_id,
        name: member.name,
        email: member.email,
        role: member.role,
        key: member.access_key || 'Access key stored securely',
        systems: member.systems,
      }))))
      .catch((error) => setMemberError(error.message || 'Failed to load members.'))

    getUserSystems(userId)
      .then((storedSystems) => setAvailableSystems(storedSystems.map((system) => ({
        host: system.hostname,
        id: system.id,
      }))))
      .catch(() => {})
  }, [])
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))
  const toggleSystem = (system) => setForm((current) => ({ ...current, systems: current.systems.includes(system) ? current.systems.filter((item) => item !== system) : [...current.systems, system] }))
  const resetMemberForm = () => {
    setForm({ name: '', email: '', role: 'Operator', key: '', systems: [] })
    setEditingEmail(null)
    setShowMemberForm(false)
  }
  const editMember = (member) => {
    setForm({ name: member.name, email: member.email, role: member.role, key: member.key === 'Personal account' ? '' : member.key, systems: member.systems.filter((system) => system !== 'No systems allocated' && system !== 'All systems') })
    setEditingEmail(member.email)
    setShowMemberForm(true)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  const saveMember = async (event) => {
    event.preventDefault()
    if (!form.name || !form.email) return
    if (editingEmail) {
      const nextMember = { ...form, key: form.key || 'Access key stored securely', systems: form.systems.length ? form.systems : ['No systems allocated'] }
      setMembers((current) => current.map((member) => member.email === editingEmail ? nextMember : member))
      resetMemberForm()
      return
    }

    const organizationId = getCurrentUserId()
    if (!organizationId) {
      setMemberError('Your operator identity is not available. Sign in again before creating a member.')
      return
    }

    setMemberError('')
    const accessKey = form.key || generateAccessKey()
    try {
      const storedMember = await createMember(organizationId, {
        name: form.name,
        email: form.email,
        role: form.role,
        access_key: accessKey,
        systems: form.systems,
      })
      setMembers((current) => [...current, {
        id: storedMember.member_id,
        name: storedMember.name,
        email: storedMember.email,
        role: storedMember.role,
        key: storedMember.access_key || 'Access key stored securely',
        systems: storedMember.systems,
      }])
      if (!storedMember.email_sent) {
        setMemberError('Member created, but the invitation email could not be sent. Check the SMTP configuration.')
      }
      resetMemberForm()
    } catch (error) {
      setMemberError(error.message || 'Failed to create member.')
    }
  }
  const copyKey = () => { navigator.clipboard?.writeText(form.key); setCopied(true); window.setTimeout(() => setCopied(false), 1800) }
  const startNewMember = () => {
    setForm({ name: '', email: '', role: 'Operator', key: generateAccessKey(), systems: [] })
    setEditingEmail(null)
    setShowMemberForm(true)
    window.setTimeout(() => {
      document.getElementById('new-member-form')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      document.getElementById('member-name')?.focus()
    }, 0)
  }
  return (
    <Panel className="overflow-hidden">
      <SectionHeader icon={UserRoundPlus} title="Members & access" description="Create member accounts and control workspace access." action={<ActionButton type="button" variant="primary" icon={Plus} onClick={startNewMember}>Add new member</ActionButton>} count={`${String(members.length).padStart(2, '0')} / members`} />
      {memberError && <p role="alert" className="mx-5 mt-5 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive sm:mx-6">{memberError}</p>}
      {showMemberForm && <form id="new-member-form" onSubmit={saveMember} className="m-5 rounded-md border border-border bg-background/45 p-4 sm:m-6">
        <div className="mb-4 flex items-center justify-between"><h3 className="text-sm font-semibold">{editingEmail ? 'Edit member' : 'Create a member'}</h3><span className="font-mono text-[10px] text-muted-foreground">Invite an operator to this workspace</span></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Member name"><TextInput id="member-name" required value={form.name} onChange={update('name')} placeholder="Jordan Lee" /></Field>
          <Field label="Email address"><TextInput required type="email" value={form.email} onChange={update('email')} placeholder="jordan@kernelsentinel.ai" /></Field>
          <Field label="Operator role"><SelectInput value={form.role} onChange={update('role')}><option>Operator</option><option>Viewer</option><option>Administrator</option></SelectInput></Field>
          <Field label="Access key" hint="Generated securely. Share only with this member."><div className="flex gap-2"><TextInput value={maskAccessKey(form.key)} readOnly className="font-mono text-xs" /><button type="button" onClick={copyKey} className="flex size-10 shrink-0 items-center justify-center rounded-md border border-border text-muted-foreground hover:bg-secondary hover:text-foreground" title="Copy access key">{copied ? <Check className="size-4 text-primary" /> : <Copy className="size-4" />}</button></div></Field>
        </div>
        <div className="mt-4 border-t border-border pt-4"><p className="mb-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Allocated systems</p><div className="flex flex-wrap gap-2">{availableSystems.map((system) => <button type="button" key={system.host} onClick={() => toggleSystem(system.host)} className={`inline-flex items-center gap-2 rounded-md border px-3 py-2 text-xs transition-colors ${form.systems.includes(system.host) ? 'border-primary/50 bg-primary/10 text-primary' : 'border-border text-muted-foreground hover:bg-secondary'}`}><span className={`flex size-3.5 items-center justify-center rounded border ${form.systems.includes(system.host) ? 'border-primary bg-primary text-primary-foreground' : 'border-muted-foreground/50'}`}>{form.systems.includes(system.host) && <Check className="size-2.5" />}</span>{system.host}</button>)}</div></div>
        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"><p className="text-xs text-muted-foreground">Operators can monitor systems and run recovery actions.</p><div className="flex gap-2"><ActionButton type="button" icon={RefreshCw} onClick={() => setForm((current) => ({ ...current, key: generateAccessKey() }))}>Regenerate key</ActionButton><ActionButton type="submit" variant="primary" icon={editingEmail ? Check : undefined}>{editingEmail ? 'Save changes' : 'Create member'}</ActionButton>{editingEmail && <ActionButton type="button" onClick={resetMemberForm}>Cancel</ActionButton>}</div></div>
      </form>}
      <div className="px-5 pb-5 sm:px-6 sm:pb-6"><div className="mb-3 flex items-center justify-between"><h3 className="font-mono text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">Workspace members</h3><span className="text-xs text-muted-foreground">{members.length} members</span></div><div className="overflow-x-auto rounded-md border border-border"><table className="w-full min-w-[760px] text-left"><thead className="bg-secondary/50"><tr className="font-mono text-[9px] uppercase tracking-wider text-muted-foreground"><th className="px-3 py-3">Member</th><th className="px-3 py-3">Role</th><th className="px-3 py-3">Access key</th><th className="px-3 py-3">Allocated systems</th><th className="w-[220px] px-3 py-3">Action</th></tr></thead><tbody>{members.map((member) => <tr key={member.email} className="border-t border-border text-xs"><td className="px-3 py-3"><p className="font-medium text-foreground">{member.name}</p><p className="mt-1 text-[10px] text-muted-foreground">{member.email}</p></td><td className="px-3 py-3"><StatusBadge tone={member.role === 'Owner' ? 'info' : 'muted'}>{member.role}</StatusBadge></td><td className="px-3 py-3 font-mono text-[10px] text-muted-foreground">{member.key.startsWith('ks_live_') ? maskAccessKey(member.key) : member.key}</td><td className="max-w-[240px] px-3 py-3 text-xs text-muted-foreground">{member.systems.join(', ')}</td><td className="w-[220px] px-3 py-3"><div className="flex w-full items-center justify-between gap-3"><button type="button" onClick={() => editMember(member)} className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline"><Pencil className="size-3.5" /> Edit</button><button type="button" onClick={() => setMembers((current) => current.filter((item) => item !== member))} className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-destructive"><Trash2 className="size-3.5" /> Remove</button></div></td></tr>)}</tbody></table></div></div>
    </Panel>
  )
}

export default function ProfilePage() {
  const [activeTab, setActiveTab] = useState('profile')
  const activeLabel = useMemo(() => tabs.find((tab) => tab.id === activeTab)?.label, [activeTab])
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><p className="mb-1 font-mono text-[10px] uppercase tracking-widest text-primary">Account / workspace</p><h1 className="text-3xl font-bold tracking-tight">{activeLabel}</h1><p className="mt-1.5 max-w-2xl text-sm text-muted-foreground">Manage your profile, connected infrastructure, and workspace access.</p></div><StatusBadge tone="success">Workspace owner</StatusBadge></div>
      <nav aria-label="Profile workspace sections" className="flex gap-5 overflow-x-auto border-b border-border">{tabs.map((tab) => <button key={tab.id} onClick={() => setActiveTab(tab.id)} className={`shrink-0 border-b-2 px-1 pb-3 pt-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${activeTab === tab.id ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:border-primary/40 hover:text-foreground'}`}>{tab.label}</button>)}</nav>
      {activeTab === 'profile' && <ProfileTab />}
      {activeTab === 'systems' && <SystemsTab />}
      {activeTab === 'members' && <MembersTab />}
      <div className="flex items-center justify-between font-mono text-[9px] uppercase tracking-wider text-muted-foreground"><span>KernelSentinel AI · Workspace settings</span><span className="text-primary">All changes are audit logged</span></div>
    </div>
  )
}
