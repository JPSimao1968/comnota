import { SparkleIcon } from '../icons';

const SAMPLES = [
  'What did I write about Lisbon?',
  'Summarize my recent notes',
  'What are my favorite topics?',
];

interface ChatEmptyStateProps {
  onSampleClick: (text: string) => void;
}

export default function ChatEmptyState({ onSampleClick }: ChatEmptyStateProps) {
  return (
    <div className="empty-state">
      <SparkleIcon className="empty-state-icon" width="32" height="32" />
      <h2 className="empty-state-heading">Ask anything about your notes</h2>
      <p className="empty-state-sub">Your notes are indexed and ready to search</p>
      <div className="empty-state-chips">
        {SAMPLES.map((s) => (
          <button
            key={s}
            className="chip chip--sample"
            onClick={() => onSampleClick(s)}
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
