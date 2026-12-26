import test from 'node:test'
import assert from 'node:assert/strict'
import { auditLines, errorText, fromLocalInput, toLocalInput, windowState } from './settingsFormat.js'

test('explains validation errors by field', () => {
  assert.equal(
    errorText({ detail: [{ loc: ['quiet_hours', 'timezone'], msg: 'Value error, Unknown timezone' }] }, 422),
    'quiet hours › timezone: Unknown timezone',
  )
  assert.equal(errorText({ detail: 'No' }, 403), 'No')
  assert.equal(errorText(null, 500), 'Request failed (500)')
})

test('converts local input times both ways', () => {
  const iso = '2026-03-04T05:06:00.000Z'
  assert.equal(fromLocalInput(toLocalInput(iso)), iso)
  assert.equal(toLocalInput(''), '')
  assert.equal(fromLocalInput(''), '')
})

test('reports the state of a maintenance window', () => {
  const window = { starts_at: '2026-01-01T10:00:00Z', ends_at: '2026-01-01T11:00:00Z' }
  const at = time => windowState(window, Date.parse(`2026-01-01T${time}:00Z`))
  assert.deepEqual([at('09:59'), at('10:00'), at('11:00')], ['Scheduled', 'Active now', 'Ended'])
})

test('describes audit entries', () => {
  assert.deepEqual(
    auditLines({ action: 'settings_updated', detail: { enabled: { from: true, to: false }, allowed_actions: { from: ['a'], to: [] } } }),
    ['enabled: on → off', 'allowed actions: a → none'],
  )
  assert.deepEqual(auditLines({ action: 'healing_requested', detail: { incident_id: 'INC-1' } }), ['Incident INC-1'])
})
