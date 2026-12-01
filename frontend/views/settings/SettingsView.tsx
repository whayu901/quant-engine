'use client';

import { Alert, Box, Snackbar, Stack, Typography } from '@mui/material';
import { ConnectionsCard } from '@/components/moleculs/integrations/ConnectionsCard';
import { useSettings } from './logic/useSettings';

export function SettingsView() {
  const vm = useSettings();
  return (
    <Box>
      <Typography variant="h4" sx={{ fontWeight: 700, mb: 1 }}>Settings</Typography>
      <Typography variant="body1" color="text.secondary" sx={{ mb: 4 }}>
        Manage your account and application preferences
      </Typography>

      <Stack spacing={3}>
        <ConnectionsCard items={vm.integrations} loading={vm.loading} error={vm.error}
                         busyProvider={vm.busyProvider} onConnect={vm.connect} onDisconnect={vm.disconnect} />
      </Stack>

      <Snackbar open={!!vm.toast} autoHideDuration={6000} onClose={vm.closeToast}
                anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {vm.toast ? <Alert severity={vm.toast.severity} onClose={vm.closeToast} variant="filled">{vm.toast.message}</Alert> : undefined}
      </Snackbar>
    </Box>
  );
}
