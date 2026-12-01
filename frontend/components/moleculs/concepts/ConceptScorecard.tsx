'use client';

import { Box, ButtonBase, Card, CardContent, Chip, LinearProgress, Stack, Tooltip, Typography } from '@mui/material';
import { FormatQuote, ThumbDownAltOutlined, ThumbUpAltOutlined } from '@mui/icons-material';
import { SENTIMENTS, type ConceptDef, type Scorecard, type Theme } from '@/types/concepts';
import { SENTIMENT_HEX } from './SentimentChip';

interface Props {
  card: Scorecard;
  concept?: ConceptDef;
  preferred: boolean;
  onTheme: (card: Scorecard, kind: 'like' | 'dislike', theme: Theme) => void;
}

const WRAP = { overflowWrap: 'anywhere' } as const;

function Themes({ items, kind, card, onTheme }:
  { items: Theme[]; kind: 'like' | 'dislike'; card: Scorecard; onTheme: Props['onTheme'] }) {
  const Icon = kind === 'like' ? ThumbUpAltOutlined : ThumbDownAltOutlined;
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 0.5 }}>
        <Icon sx={{ fontSize: 14 }} /> {kind === 'like' ? 'Top likes' : 'Top dislikes'}
      </Typography>
      {items.length === 0 ? (
        <Typography variant="body2" color="text.disabled">None reported</Typography>
      ) : (
        <Stack spacing={0.75}>
          {items.map((t, i) => (
            <ButtonBase key={i} onClick={() => onTheme(card, kind, t)}
                        sx={{ justifyContent: 'space-between', alignItems: 'flex-start', textAlign: 'left', gap: 1, p: 0.75,
                              borderRadius: 1, border: 1, borderColor: 'divider', '&:hover': { bgcolor: 'action.hover' } }}>
              <Typography variant="body2" sx={{ minWidth: 0, ...WRAP }}>{t.text}</Typography>
              <Tooltip title={`${t.count} participant${t.count === 1 ? '' : 's'} · ${t.citations.length} quote${t.citations.length === 1 ? '' : 's'}`}>
                <Chip size="small" variant="outlined" icon={<FormatQuote />} label={`${t.count}×`} />
              </Tooltip>
            </ButtonBase>
          ))}
        </Stack>
      )}
    </Box>
  );
}

/** One concept: sentiment split, inferred ratings (with n), top likes/dislikes. */
export function ConceptScorecard({ card, concept, preferred, onTheme }: Props) {
  return (
    <Card variant="outlined" sx={{ minWidth: 0, borderColor: preferred ? 'success.main' : undefined, borderWidth: preferred ? 2 : 1 }}>
      <CardContent>
        <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={1}>
          <Typography variant="h6" sx={{ fontWeight: 700, ...WRAP }}>{card.label}</Typography>
          {preferred && <Chip size="small" color="success" label="Preferred" />}
        </Stack>
        {concept?.description && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', ...WRAP }}>{concept.description}</Typography>
        )}
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1, mb: 1.5 }}>
          {card.discussed} of {card.total} participant{card.total === 1 ? '' : 's'} reacted
        </Typography>

        {card.sentiment_n > 0 ? (
          <Box sx={{ mb: 2 }}>
            <Box sx={{ display: 'flex', height: 12, borderRadius: 6, overflow: 'hidden', bgcolor: 'action.hover' }}>
              {SENTIMENTS.filter((s) => card.sentiment_counts[s] > 0).map((s) => (
                <Tooltip key={s} title={`${s}: ${card.sentiment_counts[s]} (${card.sentiment_pct[s]}%)`}>
                  <Box sx={{ flex: card.sentiment_counts[s], bgcolor: SENTIMENT_HEX[s] }} />
                </Tooltip>
              ))}
            </Box>
            <Stack direction="row" spacing={1.5} sx={{ mt: 0.75, flexWrap: 'wrap', rowGap: 0.25 }}>
              {SENTIMENTS.filter((s) => card.sentiment_counts[s] > 0).map((s) => (
                <Typography key={s} variant="caption" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                  <Box component="span" sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: SENTIMENT_HEX[s] }} />
                  {Math.round(card.sentiment_pct[s] ?? 0)}% {s}
                </Typography>
              ))}
              <Typography variant="caption" color="text.secondary">n={card.sentiment_n}</Typography>
            </Stack>
          </Box>
        ) : (
          <Typography variant="caption" color="text.disabled" sx={{ display: 'block', mb: 2 }}>
            No sentiment available{card.discussed ? ' (extractive mode)' : ''}
          </Typography>
        )}

        {card.summary && <Typography variant="body2" sx={{ mb: 2, lineHeight: 1.6, ...WRAP }}>{card.summary}</Typography>}

        {card.ratings.length > 0 && card.discussed > 0 && (
          <Box sx={{ mb: 2 }}>
            <Typography variant="caption" color="text.secondary">Inferred rating (1-5, from what people said)</Typography>
            <Stack spacing={0.75} sx={{ mt: 0.5 }}>
              {card.ratings.map((r) => (
                <Box key={r.dimension_id} sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 90px 92px', alignItems: 'center', columnGap: 1 }}>
                  <Typography variant="body2" noWrap>{r.label}</Typography>
                  <LinearProgress variant="determinate" value={r.avg ? (100 * r.avg) / 5 : 0} sx={{ height: 6, borderRadius: 3 }} />
                  <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right' }}>
                    {r.avg != null ? r.avg.toFixed(1) : '—'} · n={r.n}
                  </Typography>
                </Box>
              ))}
            </Stack>
          </Box>
        )}

        {card.sentiment_n > 0 && (
          <Stack spacing={2}>
            <Themes items={card.top_likes} kind="like" card={card} onTheme={onTheme} />
            <Themes items={card.top_dislikes} kind="dislike" card={card} onTheme={onTheme} />
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
