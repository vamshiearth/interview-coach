import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getProgress } from "../api";
import type { Progress as ProgressData } from "../types";

export default function Progress() {
  const [progress, setProgress] = useState<ProgressData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getProgress()
      .then((p) => {
        if (!cancelled) setProgress(p);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load your progress.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) return <p className="muted">Loading progress…</p>;
  if (error) return <div className="error-box">{error}</div>;
  if (!progress) return null;

  const weakest = new Set(progress.weakest_topics);

  return (
    <div>
      <h1 className="page-title">Progress</h1>
      <p className="page-subtitle">How your answers are scoring, topic by topic.</p>

      <div className="stat-grid">
        <div className="card stat-card">
          <div className="stat-value">{progress.total_attempts}</div>
          <div className="stat-label">Total attempts</div>
        </div>
        <div className="card stat-card">
          <div className="stat-value">
            {progress.overall_average !== null ? Math.round(progress.overall_average) : "—"}
          </div>
          <div className="stat-label">Overall average score</div>
        </div>
        <div className="card stat-card">
          <div className="stat-value">{progress.topics.length}</div>
          <div className="stat-label">Topics practiced</div>
        </div>
      </div>

      {progress.total_attempts === 0 ? (
        <div className="card">
          <p style={{ margin: 0 }}>
            No attempts yet — your per-topic progress will appear here once you{" "}
            <Link to="/">answer a question</Link>.
          </p>
        </div>
      ) : (
        <div className="card">
          {progress.topics.map((t) => {
            const avg = t.average_score !== null ? Math.round(t.average_score) : null;
            const isWeak = weakest.has(t.topic);
            return (
              <div className="progress-row" key={t.topic}>
                <div className="progress-row-head">
                  <span className="topic-name">
                    {t.topic}{" "}
                    {isWeak && <span className="weak-tag">⚠ weakest — needs practice</span>}
                  </span>
                  <span className="topic-stats">
                    {t.attempts} attempt{t.attempts === 1 ? "" : "s"} · Average:{" "}
                    {avg !== null ? avg : "—"} · Best:{" "}
                    {t.best_score !== null ? t.best_score : "—"}
                  </span>
                </div>
                <div className="bar-track">
                  <div
                    className={`bar-fill${isWeak ? " weak" : ""}`}
                    style={{ width: `${avg ?? 0}%` }}
                  />
                </div>
              </div>
            );
          })}

          {progress.weakest_topics.length > 0 && (
            <p className="small muted" style={{ marginBottom: 0 }}>
              Weakest topics: {progress.weakest_topics.join(", ")}.{" "}
              <Link
                to={`/practice?topic=${encodeURIComponent(progress.weakest_topics[0])}`}
              >
                Practice {progress.weakest_topics[0]} now
              </Link>
            </p>
          )}
        </div>
      )}
    </div>
  );
}
