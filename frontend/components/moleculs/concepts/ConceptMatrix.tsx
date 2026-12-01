'use client';

import {
  ButtonBase, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography,
} from '@mui/material';
import { FormatQuote } from '@mui/icons-material';
import type { Participant } from '@/types/analysis';
import type { ConceptCell, ConceptDef } from '@/types/concepts';
import { SentimentChip } from './SentimentChip';

const COL_WIDTH = 280;

interface Props {
  concepts: ConceptDef[];
  participants: Participant[];
  cellFor: (p: Participant, conceptId: string) => ConceptCell | undefined;
  busy: boolean;
  onCell: (p: Participant, concept: ConceptDef, cell: ConceptCell) => void;
}

/** Participants x concepts. Each reacted cell: sentiment chip, summary, "N quotes" -> evidence drawer. */
export function ConceptMatrix({ concepts, participants, cellFor, busy, onCell }: Props) {
  return (
    <TableContainer component={Paper} variant="outlined" sx={{ maxHeight: '70vh' }}>
      <Table stickyHeader size="small" sx={{ tableLayout: 'fixed', minWidth: 220 + COL_WIDTH * concepts.length }}>
        <TableHead>
          <TableRow>
            <TableCell sx={{ width: 220, position: 'sticky', left: 0, zIndex: 3, bgcolor: 'background.paper' }}>Participant</TableCell>
            {concepts.map((c) => (
              <TableCell key={c.id} sx={{ width: COL_WIDTH, verticalAlign: 'bottom' }}>
                <Typography variant="body2" sx={{ fontWeight: 700, overflowWrap: 'anywhere' }}>{c.label}</Typography>
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {participants.length === 0 && (
            <TableRow><TableCell colSpan={concepts.length + 1}>
              <Typography color="text.secondary" sx={{ py: 3, textAlign: 'center' }}>
                {busy ? 'Results appear when the run finishes.' : 'No participant turns found in these interviews.'}
              </Typography>
            </TableCell></TableRow>
          )}
          {participants.map((p) => (
            <TableRow key={p.id}>
              <TableCell sx={{ position: 'sticky', left: 0, zIndex: 1, bgcolor: 'background.paper', verticalAlign: 'top' }}>
                <Typography variant="body2" sx={{ fontWeight: 700 }}>{p.label}</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ overflowWrap: 'anywhere' }}>{p.transcript_title}</Typography>
              </TableCell>
              {concepts.map((c) => {
                const cell = cellFor(p, c.id);
                if (!cell || !cell.discussed) {
                  return (
                    <TableCell key={c.id} sx={{ verticalAlign: 'top' }}>
                      <Typography variant="caption" color="text.disabled">Not discussed</Typography>
                    </TableCell>
                  );
                }
                return (
                  <TableCell key={c.id} sx={{ verticalAlign: 'top', p: 0 }}>
                    <ButtonBase onClick={() => onCell(p, c, cell)}
                                sx={{ display: 'block', textAlign: 'left', width: '100%', p: 1.5, borderRadius: 1,
                                      '&:hover': { bgcolor: 'action.hover' } }}>
                      <SentimentChip sentiment={cell.sentiment} />
                      <Typography variant="body2" sx={{ mt: cell.sentiment ? 0.75 : 0, overflowWrap: 'anywhere', display: '-webkit-box',
                                                        WebkitLineClamp: 4, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                        {cell.summary}
                      </Typography>
                      <Typography variant="caption" color="primary" sx={{ display: 'inline-flex', alignItems: 'center', mt: 0.5 }}>
                        <FormatQuote sx={{ fontSize: 14, mr: 0.25 }} />
                        {cell.citations.length} quote{cell.citations.length === 1 ? '' : 's'}
                      </Typography>
                    </ButtonBase>
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
