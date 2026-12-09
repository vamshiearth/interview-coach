import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { getAttempt, getAttempts, getQuestion } from "../api";
import type { AttemptDetail, AttemptListItem, Question } from "../types";
import { ResultView, scoreClass } from "./Practice";

function formatDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function AttemptDetailView({ id }: { id: number }) {
  const navigate = useNavigate();
  const [attempt, setAttempt] = useState<AttemptDetail | null>(null);
  const [question, setQuestion] = useState<Question | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getAttempt(id)
      .then(async (a) => {
        if (cancelled) return;
        setAttempt(a);
        // Fill in prompt/topic/difficulty from the question when the
        // attempt payload doesn't carry them.
        if (!a.question_prompt) {
          try {
            const q = await getQuestion(a.question_id);
            if (!cancelled) setQuestion(q);
          } catch {
            // Header just shows less detail.
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load this attempt.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (error) return <div className="error-box">{error}</div>;
  if (!attempt) return <p className="muted">Loading attempt…</p>;

  const prompt = attempt.question_prompt ?? question?.prompt;
  const topic = attempt.topic ?? question?.topic;
  const difficulty = attempt.difficulty ?? question?.difficulty;

  return (
    <div>
      <button type="button" className="btn btn-ghost" onClick={() => navigate("/history")}>
        ← Back to history
      </button>
      <h1 className="page-title" style={{ marginTop: 8 }}>
        Attempt detail
      </h1>
      <p className="page-subtitle">{formatDate(attempt.created_at)}</p>
      <ResultView
        score={attempt.score}
        scoringMode={attempt.scoring_mode}
        hitPoints={attempt.hit_points}
        missedPoints={attempt.missed_points}
        feedback={attempt.feedback}
        modelAnswer={attempt.model_answer}
        answerText={attempt.answer_text}
        header={
          <div>
            <div className="question-head">
              {topic && <span className="badge">{topic}</span>}
              {difficulty && (
                <span className={`badge badge-${difficulty}`}>{difficulty}</span>
              )}
            </div>
            {prompt && <p className="question-prompt">{prompt}</p>}
          </div>
        }
        actions={
          <>
            <button type="button" className="btn" onClick={() => navigate("/practice?topic=mixed")}>
              Practice again
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate("/history")}
            >
              Back to history
            </button>
          </>
        }
      />
    </div>
  );
}

export default function History() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [attempts, setAttempts] = useState<AttemptListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (id) return;
    let cancelled = false;
    getAttempts()
      .then((list) => {
        if (!cancelled) setAttempts(list);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load your history.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (id) {
    const numericId = Number(id);
    if (Number.isNaN(numericId)) {
      return <div className="error-box">That attempt link isn't valid.</div>;
    }
    return <AttemptDetailView id={numericId} />;
  }

  return (
    <div>
      <h1 className="page-title">History</h1>
      <p className="page-subtitle">Every answer you've submitted, newest first.</p>

      {error && <div className="error-box">{error}</div>}
      {loading ? (
        <p className="muted">Loading history…</p>
      ) : attempts.length === 0 ? (
        <div className="card">
          <p style={{ margin: 0 }}>
            No attempts yet. <a href="/">Pick a topic</a> and answer your first question.
          </p>
        </div>
      ) : (
        <div className="attempt-list">
          {attempts.map((a) => (
            <button
              type="button"
              key={a.id}
              className="attempt-item"
              onClick={() => navigate(`/history/${a.id}`)}
            >
              <span className="prompt" title={a.question_prompt}>
                {a.question_prompt}
              </span>
              <span className="meta">
                <span className="badge badge-gray">{a.topic}</span>
                <span className={`badge badge-${a.difficulty}`}>{a.difficulty}</span>
                <span className={`score-badge ${scoreClass(a.score)}`}>{a.score}</span>
              </span>
              <span className="date">{formatDate(a.created_at)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
