'use client';

import {
  Alert, Box, Breadcrumbs, Button, Chip, CircularProgress, IconButton, Link as MuiLink, List, ListItemButton,
  ListItemText, Paper, Stack, TextField, Tooltip, Typography,
} from '@mui/material';
import { Add, AutoAwesome, DeleteOutline, Send, TextSnippet } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { EvidenceDrawer } from '@/components/moleculs/analysis/EvidenceDrawer';
import { MessageBubble } from '@/components/moleculs/chat/MessageBubble';
import { STARTER_QUESTIONS, useChatView } from './logic/useChatView';

export function ChatView() {
  const vm = useChatView();
  if (vm.chatsLoading) return <AppShell><PageLoader /></AppShell>;
  const messages = vm.chat?.messages ?? [];
  const empty = messages.length === 0 && !vm.pendingQuestion;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProject}>{vm.projectName}</MuiLink>
        <Typography color="text.primary">Chat</Typography>
      </Breadcrumbs>

      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
        <Typography variant="h4" sx={{ fontWeight: 700 }}>Chat with your interviews</Typography>
        {vm.chat?.mode === 'claude' && <Chip size="small" variant="outlined" icon={<AutoAwesome />} label="AI" />}
        {vm.chat?.mode === 'extractive' && (
          <Tooltip title="No AI available: answers list the most relevant passages instead">
            <Chip size="small" variant="outlined" icon={<TextSnippet />} label="Extractive" />
          </Tooltip>
        )}
      </Stack>

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '260px 1fr' }, gap: 3, alignItems: 'start' }}>
        {/* Sessions */}
        <Paper variant="outlined" sx={{ p: 1 }}>
          <Button fullWidth startIcon={<Add />} onClick={vm.newChat} sx={{ justifyContent: 'flex-start', mb: 0.5 }}>
            New chat
          </Button>
          <List dense disablePadding sx={{ maxHeight: { md: '60vh' }, overflow: 'auto' }}>
            {vm.chats.map((c) => (
              <ListItemButton key={c.id} selected={c.id === vm.chatId} onClick={() => vm.select(c.id)}
                              sx={{ borderRadius: 1.5, pr: 5 }}>
                <ListItemText primary={c.title} primaryTypographyProps={{ noWrap: true, variant: 'body2' }}
                              secondary={`${c.message_count / 2} question${c.message_count === 2 ? '' : 's'}`} />
                <IconButton size="small" edge="end" aria-label="Delete chat" sx={{ position: 'absolute', right: 8 }}
                            onClick={(e) => { e.stopPropagation(); vm.removeChat(c.id); }}>
                  <DeleteOutline fontSize="small" />
                </IconButton>
              </ListItemButton>
            ))}
            {vm.chats.length === 0 && (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', p: 1.5 }}>
                No chats yet. Ask a question below.
              </Typography>
            )}
          </List>
        </Paper>

        {/* Conversation */}
        <Paper variant="outlined" sx={{ display: 'flex', flexDirection: 'column', minHeight: '60vh' }}>
          <Box sx={{ flex: 1, p: { xs: 2, md: 3 }, overflow: 'auto', maxHeight: '65vh' }}>
            {vm.chatLoading ? <PageLoader /> : empty ? (
              <Box sx={{ textAlign: 'center', py: 6 }}>
                <Typography variant="h6" gutterBottom>Ask anything about this project&apos;s interviews</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
                  Answers come only from the transcripts, with numbered sources you can open.
                </Typography>
                <Stack spacing={1} alignItems="center">
                  {STARTER_QUESTIONS.map((q) => (
                    <Button key={q} variant="outlined" size="small" onClick={() => vm.ask(q)} sx={{ textTransform: 'none' }}>
                      {q}
                    </Button>
                  ))}
                </Stack>
              </Box>
            ) : (
              <Stack spacing={2}>
                {messages.map((m) => (
                  <MessageBubble key={m.id} role={m.role} content={m.content} citations={m.citations}
                                 onCite={vm.showSource} />
                ))}
                {vm.pendingQuestion && (
                  <>
                    <MessageBubble role="user" content={vm.pendingQuestion} pending />
                    <Stack direction="row" spacing={1} alignItems="center" sx={{ color: 'text.secondary', pl: 1 }}>
                      <CircularProgress size={16} />
                      <Typography variant="body2">Reading the interviews…</Typography>
                    </Stack>
                  </>
                )}
                <div ref={vm.endRef} />
              </Stack>
            )}
          </Box>

          <Box sx={{ borderTop: '1px solid', borderColor: 'divider', p: 2 }}>
            {vm.sendError && <Alert severity="error" sx={{ mb: 1.5 }}>{vm.sendError}</Alert>}
            <Stack direction="row" spacing={1} alignItems="flex-end">
              <TextField fullWidth multiline maxRows={5} size="small" value={vm.draft} disabled={vm.sending}
                         placeholder="Ask a question… (Enter to send, Shift+Enter for a new line)"
                         onChange={(e) => vm.setDraft(e.target.value)}
                         onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void vm.ask(); } }} />
              <IconButton color="primary" onClick={() => vm.ask()} disabled={vm.sending || !vm.draft.trim()}
                          aria-label="Send question">
                {vm.sending ? <CircularProgress size={22} /> : <Send />}
              </IconButton>
            </Stack>
          </Box>
        </Paper>
      </Box>

      <EvidenceDrawer evidence={vm.evidence} projectId={vm.projectId} onClose={vm.closeEvidence} />
    </AppShell>
  );
}
