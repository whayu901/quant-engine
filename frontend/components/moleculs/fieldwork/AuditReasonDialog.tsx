'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, TextField,
} from '@mui/material';

/** Asks the reviewer for a written reason (required when dismissing a critical flag). */
export function AuditReasonDialog({ open, title, description, confirmLabel = 'Dismiss flag',
                                    error, busy, onCancel, onSubmit }: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  error?: string | null;
  busy?: boolean;
  onCancel: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  useEffect(() => { if (open) setReason(''); }, [open]);
  const valid = reason.trim().length > 0;

  return (
    <Dialog open={open} onClose={busy ? undefined : onCancel} fullWidth maxWidth="sm">
      <DialogTitle>{title}</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ mb: 2 }}>{description}</DialogContentText>
        <TextField autoFocus fullWidth multiline minRows={2} label="Reason (kept in the audit trail)"
                   value={reason} onChange={(e) => setReason(e.target.value)} />
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} disabled={busy}>Cancel</Button>
        <Button variant="contained" color="warning" disabled={!valid || busy}
                onClick={() => onSubmit(reason.trim())}>{confirmLabel}</Button>
      </DialogActions>
    </Dialog>
  );
}
