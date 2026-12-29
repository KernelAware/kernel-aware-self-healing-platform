import test from 'node:test'
import assert from 'node:assert/strict'
import { conditionText, countByCategory, formatAge, isToday, mainDisk, mostUrgent, newestFirst, severityTone } from './overview.js'

test('orders critical incidents before newer, less severe ones', () => {
  const rows = [
    { id: 'new-warning', severity: 'Warning', opened_at: '2026-01-02T00:00:00Z' },
    { id: 'old-critical', severity: 'CRITICAL', opened_at: '2026-01-01T00:00:00Z' },
    { id: 'new-critical', severity: 'critical', opened_at: '2026-01-03T00:00:00Z' },
  ]
  assert.deepEqual(mostUrgent(rows, 2).map(r => r.id), ['new-critical', 'old-critical'])
  assert.equal(severityTone('Warning'), 'warning')
})

test('groups categories, joining service spellings and keeping unknown ones', () => {
  const counts = Object.fromEntries(countByCategory([
    { category: 'Service' }, { category: 'services' }, { category: 'logs' },
  ]).map(c => [c.name, c.count]))
  assert.equal(counts.service, 2)
  assert.equal(counts.logs, 1)
  assert.equal(counts.cpu, 0)
})

test('describes conditions, including a zero value and missing data', () => {
  assert.equal(conditionText({ metric: 'm', detail: { trigger: { currentValue: 0, operator: '<', threshold: 1 } } }), 'm 0 (limit < 1)')
  assert.equal(conditionText({ metric: 'm' }), 'm')
})

test('prefers the root disk and ignores snap images', () => {
  const disk = (mountpoint, filesystem, value) => ({ metric: { mountpoint, filesystem, device: 'x' }, value: [0, value] })
  assert.deepEqual(mainDisk([disk('/snap/a', 'squashfs', '100'), disk('/boot', 'vfat', '70'), disk('/', 'ext4', '40')]), { mount: '/', value: 40 })
  assert.equal(mainDisk([]), null)
})

test('handles missing dates', () => {
  assert.equal(formatAge(null), '—')
  assert.equal(isToday(null), false)
  assert.equal(isToday(new Date()), true)
})

test('lists notifications newest first, with undated ones last', () => {
  const rows = [
    { id: 'undated' },
    { id: 'old', opened_at: '2026-01-01T00:00:00Z' },
    { id: 'new', created_at: '2026-01-02T00:00:00Z' },
  ]
  assert.deepEqual(newestFirst(rows).map(r => r.id), ['new', 'old', 'undated'])
})
