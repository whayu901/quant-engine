'use client';

import {
  Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Divider, Stack, Typography,
} from '@mui/material';
import { Link as LinkIcon } from '@mui/icons-material';
import { PROVIDER_LABEL, type IntegrationProvider, type IntegrationStatus } from '@/types/integrations';

interface Props {
  items: IntegrationStatus[];
  loading: boolean;
  error?: string | null;
  busyProvider?: IntegrationProvider | null;
  onConnect: (p: IntegrationProvider) => void;
  onDisconnect: (p: IntegrationProvider) => void;
}

/** Settings card: connect Google Meet / Zoom so recordings can be imported into a project. */
export function ConnectionsCard({ items, loading, error, busyProvider, onConnect, onDisconnect }: Props) {
  return (
    <Card>
      <CardContent>
        <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.5 }}>
          <LinkIcon color="primary" />
          <Typography variant="h6" sx={{ fontWeight: 600 }}>Connections</Typography>
        </Stack>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Connect the tools you record interviews in, then import a recording or its transcript into any project.
        </Typography>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        {loading ? <CircularProgress size={24} /> : items.map((it, i) => (
          <Box key={it.provider}>
            {i > 0 && <Divider sx={{ my: 1.5 }} />}
            <Stack direction="row" alignItems="center" spacing={2}>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography sx={{ fontWeight: 600 }}>{PROVIDER_LABEL[it.provider] ?? it.label}</Typography>
                <Typography variant="body2" color="text.secondary" noWrap>
                  {it.connected
                    ? `Connected${it.account ? ` as ${it.account}` : ''}`
                    : it.configured ? 'Not connected'
                      : 'Not set up yet — see integrations-setup (an admin adds the app credentials).'}
                </Typography>
              </Box>
              {it.connected && <Chip size="small" color="success" label="Connected" />}
              {!it.configured && !it.connected && <Chip size="small" label="Not set up" />}
              {it.connected ? (
                <Button size="small" color="inherit" disabled={busyProvider === it.provider}
                        onClick={() => onDisconnect(it.provider)}>Disconnect</Button>
              ) : (
                <Button size="small" variant="contained" disabled={!it.configured || busyProvider === it.provider}
                        onClick={() => onConnect(it.provider)}>Connect</Button>
              )}
            </Stack>
          </Box>
        ))}
      </CardContent>
    </Card>
  );
}
