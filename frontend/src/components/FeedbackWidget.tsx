import React, { useState } from 'react';
import { ThumbsUp, ThumbsDown, Send, CheckCircle } from 'lucide-react';
import type { FeedbackSubmission } from '../types';

interface FeedbackWidgetProps {
  investigationId: string;
  onSubmit: (feedback: FeedbackSubmission) => Promise<void>;
}

export const FeedbackWidget: React.FC<FeedbackWidgetProps> = ({ investigationId, onSubmit }) => {
  const [thumbsUp, setThumbsUp] = useState<boolean | null>(null);
  const [reason, setReason] = useState<string>('');
  const [commentary, setCommentary] = useState<string>('');
  const [submitted, setSubmitted] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);

  const handleRating = async (up: boolean) => {
    setThumbsUp(up);
    if (up) {
      // Direct submit for thumbs up
      setSubmitting(true);
      await onSubmit({
        investigation_id: investigationId,
        rating: 5,
        thumbs_up: true
      });
      setSubmitting(false);
      setSubmitted(true);
    }
  };

  const handleNegativeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (thumbsUp === false) {
      setSubmitting(true);
      await onSubmit({
        investigation_id: investigationId,
        rating: 1,
        thumbs_up: false,
        reason,
        commentary
      });
      setSubmitting(false);
      setSubmitted(true);
    }
  };

  if (submitted) {
    return (
      <div className="card" style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--accent-emerald)', padding: '0.85rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--accent-emerald)', fontSize: '0.85rem', fontWeight: 600 }}>
          <CheckCircle size={16} />
          Feedback recorded for Investigation: {investigationId}
        </div>
      </div>
    );
  }

  return (
    <div className="card" style={{ backgroundColor: 'var(--bg-secondary)', padding: '1rem', marginTop: '1rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
          INVESTIGATION EVALUATION ({investigationId})
        </span>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '0.35rem 0.65rem', color: thumbsUp === true ? 'var(--accent-emerald)' : 'var(--text-primary)' }}
            onClick={() => handleRating(true)}
            disabled={submitting}
          >
            <ThumbsUp size={14} /> Correct
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '0.35rem 0.65rem', color: thumbsUp === false ? 'var(--accent-rose)' : 'var(--text-primary)' }}
            onClick={() => handleRating(false)}
            disabled={submitting}
          >
            <ThumbsDown size={14} /> Incorrect
          </button>
        </div>
      </div>

      {thumbsUp === false && (
        <form onSubmit={handleNegativeSubmit} style={{ marginTop: '0.85rem', paddingTop: '0.85rem', borderTop: '1px solid var(--border-color)' }}>
          <div style={{ marginBottom: '0.65rem' }}>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.25rem', fontFamily: 'var(--font-mono)' }}>
              REASON FOR NEGATIVE FEEDBACK
            </label>
            <select
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required
              style={{
                width: '100%',
                backgroundColor: 'var(--bg-input)',
                color: 'var(--text-primary)',
                border: '1px solid var(--border-color)',
                padding: '0.4rem',
                borderRadius: '4px',
                fontSize: '0.82rem'
              }}
            >
              <option value="">Select reason...</option>
              <option value="hallucination">Hallucinated facts or numbers</option>
              <option value="unsupported_tool">Failed tool or invalid arguments</option>
              <option value="wrong_baseline">Incorrect baseline comparison</option>
              <option value="unhelpful">Vague or redundant response</option>
            </select>
          </div>

          <div style={{ marginBottom: '0.65rem' }}>
            <label style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '0.25rem', fontFamily: 'var(--font-mono)' }}>
              ENGINEERING COMMENTARY (OPTIONAL)
            </label>
            <textarea
              rows={2}
              value={commentary}
              onChange={(e) => setCommentary(e.target.value)}
              placeholder="Detail what was missing or incorrect..."
              style={{
                width: '100%',
                backgroundColor: 'var(--bg-input)',
                color: 'var(--text-primary)',
                border: '1px solid var(--border-color)',
                padding: '0.4rem',
                borderRadius: '4px',
                fontSize: '0.82rem',
                fontFamily: 'var(--font-sans)'
              }}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting} style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}>
            <Send size={12} /> Submit Negative Feedback
          </button>
        </form>
      )}
    </div>
  );
};
