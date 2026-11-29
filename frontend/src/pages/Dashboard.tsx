import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, CardContent, Container, Stack, TextField, Typography, Chip, Divider } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import type { SchedulePayload, ScheduledUpgrade, StartPayload } from '../types';

const initial: StartPayload = {
  resource_group: '', cluster_name: '', target_version: '', subscription_id: '',
  dry_run: true, max_surge: '33%',
};

function localDateTimeAfterHour() {
  const date = new Date(Date.now() + 60 * 60 * 1000);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
}

export default function Dashboard() {
  const nav = useNavigate();
  const [form, setForm] = useState(initial);
  const [scheduledAt, setScheduledAt] = useState(localDateTimeAfterHour());
  const [items, setItems] = useState<ScheduledUpgrade[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadSchedules = useCallback(async () => {
    try { setItems((await api.scheduled()).items); } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load scheduled upgrades.');
    }
  }, []);

  useEffect(() => { loadSchedules(); const timer = window.setInterval(loadSchedules, 15000); return () => window.clearInterval(timer); }, [loadSchedules]);

  async function submitNow() {
    if (loading) return;
    setError(''); setNotice(''); setLoading(true);
    try { const result = await api.start(form); nav(`/workflows/${result.thread_id}`); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to start workflow.'); }
    finally { setLoading(false); }
  }

  async function scheduleUpgrade() {
    if (loading) return;
    setError(''); setNotice(''); setLoading(true);
    try {
      const localDate = new Date(scheduledAt);
      if (Number.isNaN(localDate.getTime()) || localDate.getTime() <= Date.now()) throw new Error('Choose a future date and time.');
      const payload: SchedulePayload = {
        ...form,
        scheduled_at: localDate.toISOString(),
        timezone_name: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
      };
      const result = await api.schedule(payload);
      setNotice(`Upgrade scheduled for ${new Date(result.scheduled_at).toLocaleString()} (${result.timezone_name}).`);
      await loadSchedules();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to schedule upgrade.'); }
    finally { setLoading(false); }
  }

  async function cancel(id: string) {
    setError(''); setNotice('');
    try { await api.cancelSchedule(id); setNotice('Scheduled upgrade cancelled.'); await loadSchedules(); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to cancel schedule.'); }
  }

  return (
    <Container maxWidth="md" sx={{ py: 4 }}>
      <Stack spacing={3}>
        <Card><CardContent>
          <Typography variant="h4">AKS Upgrade Agent</Typography>
          <Typography color="text.secondary" mt={1}>Run an upgrade now or schedule it for a future date and time.</Typography>
          <Stack spacing={2} mt={3}>
            {error && <Alert severity="error">{error}</Alert>}
            {notice && <Alert severity="success">{notice}</Alert>}
            <TextField label="Resource group" value={form.resource_group} onChange={e => setForm({ ...form, resource_group: e.target.value })} />
            <TextField label="AKS cluster" value={form.cluster_name} onChange={e => setForm({ ...form, cluster_name: e.target.value })} />
            <TextField label="Target Kubernetes version" value={form.target_version} onChange={e => setForm({ ...form, target_version: e.target.value })} />
            <TextField label="Subscription ID (optional)" value={form.subscription_id} onChange={e => setForm({ ...form, subscription_id: e.target.value })} />
            <Button onClick={() => setForm({ ...form, dry_run: !form.dry_run })}>{form.dry_run ? 'Dry run enabled' : 'Real upgrade requested'}</Button>
            <Typography variant="body2" color="text.secondary">{form.dry_run ? 'No cluster changes will be applied.' : 'Real upgrade: the normal validation and human approval gates still apply.'}</Typography>
            <TextField label="Max surge" value={form.max_surge} onChange={e => setForm({ ...form, max_surge: e.target.value })} />
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
              <Button fullWidth variant="outlined" onClick={submitNow} disabled={loading}>{loading ? 'Please wait…' : 'Start now'}</Button>
            </Stack>
          </Stack>
        </CardContent></Card>

        <Card><CardContent>
          <Typography variant="h5">Schedule cluster upgrade</Typography>
          <Typography color="text.secondary" mt={1}>The worker checks PostgreSQL for due schedules and starts the existing upgrade workflow. Times are interpreted in your browser's timezone: {Intl.DateTimeFormat().resolvedOptions().timeZone}.</Typography>
          <Stack spacing={2} mt={2}>
            <TextField type="datetime-local" label="Upgrade date and time" value={scheduledAt} onChange={e => setScheduledAt(e.target.value)} InputLabelProps={{ shrink: true }} inputProps={{ min: localDateTimeAfterHour() }} />
            <Button variant="contained" onClick={scheduleUpgrade} disabled={loading}>{loading ? 'Please wait…' : 'Schedule upgrade'}</Button>
          </Stack>
        </CardContent></Card>

        <Card><CardContent>
          <Typography variant="h5">Scheduled upgrades</Typography>
          <Stack spacing={2} mt={2}>
            {items.length === 0 && <Typography color="text.secondary">No scheduled upgrades.</Typography>}
            {items.map(item => <Stack key={item.id} spacing={1}>
              <Stack direction="row" justifyContent="space-between" alignItems="center">
                <Typography fontWeight={600}>{item.payload.cluster_name} → {item.payload.target_version}</Typography>
                <Chip size="small" label={item.status} color={item.status === 'FAILED' ? 'error' : item.status === 'SCHEDULED' ? 'info' : 'default'} />
              </Stack>
              <Typography variant="body2" color="text.secondary">{new Date(item.scheduled_at).toLocaleString()} ({item.timezone_name}) · {item.payload.dry_run ? 'Dry run' : 'Real upgrade'}</Typography>
              {item.workflow_thread_id && <Button size="small" onClick={() => nav(`/workflows/${item.workflow_thread_id}`)}>Open workflow</Button>}
              {item.error && <Alert severity="error">{item.error}</Alert>}
              {item.status === 'SCHEDULED' && <Button size="small" color="error" onClick={() => cancel(item.id)}>Cancel schedule</Button>}
              <Divider />
            </Stack>)}
          </Stack>
        </CardContent></Card>
      </Stack>
    </Container>
  );
}
