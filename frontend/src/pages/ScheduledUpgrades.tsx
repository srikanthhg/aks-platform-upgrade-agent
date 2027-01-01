import { useEffect, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, Chip, Container, Divider, Grid, Stack, TextField, Typography } from '@mui/material';
import { api } from '../api';
import type { RecurringSchedule, RecurringSchedulePayload, RecurringScheduleRun } from '../types';

const initial: RecurringSchedulePayload = {
  resource_group: '',
  cluster_name: '',
  subscription_id: '',
  target_version_policy: 'latest',
  target_version: '',
  dry_run: true,
  max_surge: '33%',
  cron_expression: '0 18 * * 1-5',
  timezone_name: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
};

export default function ScheduledUpgrades() {
  const [form, setForm] = useState(initial);
  const [items, setItems] = useState<RecurringSchedule[]>([]);
  const [runHistory, setRunHistory] = useState<Record<string, RecurringScheduleRun[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  async function refresh() {
    try { const result = await api.scheduled(); setItems(result.items); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to load schedules.'); }
  }

  useEffect(() => { void refresh(); }, []);

  async function create() {
    setLoading(true); setError(''); setMessage('');
    try {
      await api.createSchedule({ ...form, target_version: form.target_version_policy === 'specific' ? form.target_version : undefined });
      setMessage('Recurring schedule created. Each occurrence queues the guarded workflow and requires operator approval for a real upgrade.');
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to create schedule.'); }
    finally { setLoading(false); }
  }

  async function cancel(id: string) {
    setLoading(true); setError('');
    try { await api.cancelSchedule(id); await refresh(); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to cancel schedule.'); }
    finally { setLoading(false); }
  }

  async function changeStatus(id: string, action: 'pause' | 'resume') {
    setLoading(true); setError('');
    try {
      if (action === 'pause') await api.pauseSchedule(id);
      else await api.resumeSchedule(id);
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to update schedule.'); }
    finally { setLoading(false); }
  }

  async function showRuns(id: string) {
    setLoading(true); setError('');
    try {
      const result = await api.scheduleRuns(id);
      setRunHistory(current => ({ ...current, [id]: result.items }));
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to load schedule history.'); }
    finally { setLoading(false); }
  }

  const update = (key: keyof RecurringSchedulePayload, value: string | boolean) => setForm(current => ({ ...current, [key]: value } as RecurringSchedulePayload));

  return (
    <Container maxWidth="lg" sx={{ py: 5 }}>
      <Stack spacing={3}>
        <Box>
          <Typography variant="h4" fontWeight={800}>Recurring AKS upgrades</Typography>
          <Typography color="text.secondary" sx={{ mt: 1 }}>Configure a per-cluster cron schedule. A schedule firing only creates a workflow; it never directly runs an Azure upgrade command.</Typography>
        </Box>
        {error && <Alert severity="error">{error}</Alert>}
        {message && <Alert severity="success">{message}</Alert>}
        <Card><CardContent>
          <Stack spacing={2}>
            <Typography variant="h6">Create schedule</Typography>
            <Grid container spacing={2}>
              <Grid item xs={12} sm={6}><TextField fullWidth label="Resource group" value={form.resource_group} onChange={e => update('resource_group', e.target.value)} /></Grid>
              <Grid item xs={12} sm={6}><TextField fullWidth label="AKS cluster" value={form.cluster_name} onChange={e => update('cluster_name', e.target.value)} /></Grid>
              <Grid item xs={12}><TextField fullWidth label="Subscription ID (optional)" value={form.subscription_id} onChange={e => update('subscription_id', e.target.value)} /></Grid>
              <Grid item xs={12} sm={6}><TextField fullWidth label="Cron expression" value={form.cron_expression} onChange={e => update('cron_expression', e.target.value)} helperText="Five fields: minute hour day-of-month month day-of-week. Example: 0 18 * * 1-5" /></Grid>
              <Grid item xs={12} sm={6}><TextField fullWidth label="IANA timezone" value={form.timezone_name} onChange={e => update('timezone_name', e.target.value)} helperText="Example: Asia/Kolkata" /></Grid>
              <Grid item xs={12} sm={6}><TextField fullWidth select SelectProps={{ native: true }} label="Target version policy" value={form.target_version_policy} onChange={e => update('target_version_policy', e.target.value)}>
                <option value="latest">Latest Azure-supported upgrade</option>
                <option value="specific">Specific version</option>
              </TextField></Grid>
              {form.target_version_policy === 'specific' && <Grid item xs={12} sm={6}><TextField fullWidth label="Target Kubernetes version" value={form.target_version} onChange={e => update('target_version', e.target.value)} placeholder="1.32.7" /></Grid>}
              <Grid item xs={12} sm={6}><TextField fullWidth label="Max surge" value={form.max_surge} onChange={e => update('max_surge', e.target.value)} /></Grid>
            </Grid>
            <Alert severity="info">Default is dry-run. Real upgrades remain disabled unless backend policy explicitly enables them, and every real upgrade pauses for authenticated human approval.</Alert>
            <Button variant="contained" onClick={create} disabled={loading || !form.resource_group || !form.cluster_name || !form.cron_expression || (form.target_version_policy === 'specific' && !form.target_version)}>{loading ? 'Saving…' : 'Create recurring schedule'}</Button>
          </Stack>
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Configured schedules</Typography>
          <Stack spacing={2} sx={{ mt: 2 }}>
            {items.length === 0 && <Typography color="text.secondary">No recurring schedules configured.</Typography>}
            {items.map(item => <Box key={item.id}>
              <Stack direction="row" justifyContent="space-between" alignItems="center" gap={2}>
                <Box>
                  <Typography fontWeight={700}>{item.payload.cluster_name} · {item.payload.resource_group}</Typography>
                  <Typography variant="body2" color="text.secondary">{item.cron_expression ? `${item.cron_expression} (${item.timezone_name})` : `Legacy one-time schedule (${item.timezone_name})`} · Next: {new Date(item.next_run_at).toLocaleString()}</Typography>
                  <Typography variant="body2" color="text.secondary">Target: {item.payload.target_version || (item.payload.target_version_policy === 'specific' ? 'Specific version not set' : 'Latest Azure-supported')} · {item.payload.dry_run ? 'Dry run' : 'Real upgrade request'}</Typography>
                  {item.last_workflow_thread_id && <Typography variant="caption">Last workflow: {item.last_workflow_thread_id}</Typography>}
                  {item.error && <Alert severity="error" sx={{ mt: 1 }}>{item.error}</Alert>}
                </Box>
                <Stack alignItems="flex-end" spacing={1}>
                  <Chip size="small" label={item.status} color={item.status === 'ACTIVE' ? 'success' : 'default'} />
                  {item.status === 'ACTIVE' && <Button size="small" onClick={() => void changeStatus(item.id, 'pause')} disabled={loading}>Pause</Button>}
                  {item.status === 'PAUSED' && <Button size="small" onClick={() => void changeStatus(item.id, 'resume')} disabled={loading}>Resume</Button>}
                  {['ACTIVE', 'PAUSED', 'SCHEDULED'].includes(item.status) && <Button size="small" color="error" onClick={() => void cancel(item.id)} disabled={loading}>Cancel</Button>}
                  <Button size="small" onClick={() => void showRuns(item.id)} disabled={loading}>Run history</Button>
                </Stack>
              </Stack>
              {runHistory[item.id] && <Box sx={{ mt: 1, pl: 1 }}>
                {runHistory[item.id].length === 0 && <Typography variant="caption" color="text.secondary">No recurring occurrences recorded yet.</Typography>}
                {runHistory[item.id].map(run => <Typography key={run.id} variant="caption" display="block" color="text.secondary">
                  {new Date(run.scheduled_for).toLocaleString()} · {run.status} · {run.current_version || 'unknown'} → {run.target_version || 'no target'}{run.workflow_thread_id ? ` · workflow ${run.workflow_thread_id}` : ''}
                  {run.error ? ` · ${run.error}` : ''}
                </Typography>)}
              </Box>}
              <Divider sx={{ mt: 2 }} />
            </Box>)}
          </Stack>
        </CardContent></Card>
      </Stack>
    </Container>
  );
}
