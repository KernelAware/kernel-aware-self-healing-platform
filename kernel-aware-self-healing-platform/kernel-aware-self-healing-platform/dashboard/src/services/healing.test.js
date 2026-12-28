import test from 'node:test'
import assert from 'node:assert/strict'
import { blockReason, buildHistory, buildQueue, historyCsv, readError, readResult, remediationActions } from './healing.js'

const rule = (id, ...types) => ({ rule: { id }, actions: types.map(action_type => ({ action_type })) })
const settings = { enabled: true, allowed_actions: ['kill-process', 'restart-service'] }

test('offers only what the engine would really do', () => {
  assert.deepEqual(remediationActions({ category: 'process' }, rule(1, 'RESTART-SERVICE', 'KILL-PROCESS', 'alert')), ['kill-process'])
  assert.deepEqual(remediationActions({ category: 'service' }, rule(1, 'restart_service', 'send-notification')), ['restart-service'])
  assert.deepEqual(remediationActions({ category: 'disk' }, rule(1, 'restart_service')), [])
})

test('explains why an action is blocked', () => {
  assert.equal(blockReason('kill-process', { category: 'process', detail: { pid: '7' } }, settings), null)
  assert.match(blockReason('kill-process', { category: 'process' }, settings), /no process ID/)
  assert.match(blockReason('restart-service', { category: 'cpu' }, settings), /not cpu/)
  assert.match(blockReason('stop-service', { category: 'service' }, settings), /not allowed/)
  assert.match(blockReason('kill-process', { category: 'process', pid: 7 }, { ...settings, enabled: false }), /turned off/)
})

test('groups repeats and puts runnable work first', () => {
  const queue = buildQueue([
    { id: 'c1', category: 'cpu', rule_id: 1, target: 'host', opened_at: '2026-01-03T00:00:00Z' },
    { id: 'p1', category: 'process', rule_id: 2, target: 'app', pid: 7, opened_at: '2026-01-01T00:00:00Z' },
    { id: 'p2', category: 'process', rule_id: 2, target: 'app', pid: 7, opened_at: '2026-01-02T00:00:00Z' },
    { id: 'x', category: 'cpu', rule_id: 99, target: 'host' },
  ], [rule(1, 'restart_service'), rule(2, 'KILL-PROCESS')], settings)
  assert.deepEqual(queue.map(group => [group.incident.id, group.incidents.length, group.runnable]), [['p2', 2, true], ['c1', 1, false]])
})

test('joins healing requests with the end of the incident', () => {
  const entry = (id, subject, incident_id) => ({ id, action: 'healing_requested', subject, detail: { incident_id }, created_at: '2026-01-01T00:00:00Z' })
  const rows = buildHistory([
    entry(1, 'system 3 / a / b / kill-process', 'I1'),
    entry(2, 'system 3 / nginx / restart-service', 'I2'),
    entry(3, 'system 4 / nginx / restart-service', 'I1'),
    { id: 4, action: 'settings_updated', subject: 'healing' },
  ], [{ id: 'I1', resolved_at: '2026-01-01T00:01:30Z' }, { id: 'I2', resolved_at: null }], '3')
  assert.deepEqual(rows.map(r => [r.target, r.action, r.outcome, r.recoverySeconds]), [['a / b', 'kill-process', 'recovered', 90], ['nginx', 'restart-service', 'open', null]])
  assert.match(historyCsv([{ ...rows[0], target: '=1+"x"' }]), /"'=1\+""x"""/)
})

test('does not call a run without hosts a success', () => {
  const reply = execution => ({ healing_result: { execution } })
  assert.equal(readResult(reply({ success: true, stdout: 'ok' })).state, 'success')
  assert.equal(readResult(reply({ success: true, stdout: 'skipping: no hosts matched' })).state, 'failed')
  assert.equal(readResult(reply({ success: false, reason: 'PID is required' })).message, 'PID is required')
  assert.equal(readError(new Error('Healing engine request failed: timed out')).state, 'unknown')
  assert.equal(readError(new Error('Try again in 5 seconds.')).state, 'failed')
})
