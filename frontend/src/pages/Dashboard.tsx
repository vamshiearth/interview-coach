import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getProgress, getTopics } from "../api";
import type { Progress, TopicSummary } from "../types";

export default function Dashboard() {
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      getTopics(),
      getProgress().catch(() => null),
    ])
      .then(([t, p]) => {
        if (cancelled) return;
        setTopics(t);
        setProgress(p);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load topics.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) return <p className="muted">Loading topics…</p>;
  if (error) return <div className="error-box">{error}</div>;

  const weakest = progress?.weakest_topics ?? [];

  return (
    <div>
      <h1 className="page-title">Practice topics</h1>
      <p className="page-subtitle">
        Pick a topic, answer out loud or in writing, and get scored feedback on what you
        covered and what you missed.
      </p>

      {progress && progress.total_attempts > 0 && weakest.length > 0 && (
        <div className="callout callout-warn">
          <strong>Focus area</strong>
          Your weakest topic{weakest.length > 1 ? "s so far are" : " so far is"}{" "}
          {weakest.join(", ")}. Extra reps there will move your overall average the most.{" "}
          <Link to="/progress">See your progress</Link>
        </div>
      )}

      <div className="topic-grid">
        <div className="card topic-card mixed">
          <h3>Mixed practice</h3>
          <div className="stats">
            A random question from any topic — the closest thing to a real interview.
          </div>
          <Link className="btn" to="/practice?topic=mixed">
            Start mixed practice
          </Link>
        </div>

        {topics.map((t) => (
          <div className="card topic-card" key={t.topic}>
            <h3>{t.topic}</h3>
            <div className="stats">
              {t.question_count} question{t.question_count === 1 ? "" : "s"}
              <br />
              {t.attempts > 0 ? (
                <>
                  Your attempts: {t.attempts} · Average:{" "}
                  {t.average_score !== null ? `${Math.round(t.average_score)}` : "—"}
                </>
              ) : (
                "Not attempted yet"
              )}
            </div>
            <Link
              className="btn"
              to={`/practice?topic=${encodeURIComponent(t.topic)}`}
            >
              Practice {t.topic}
            </Link>
          </div>
        ))}
      </div>

      {topics.length === 0 && (
        <p className="muted" style={{ marginTop: 16 }}>
          No topics are available yet.
        </p>
      )}
    </div>
  );
}
