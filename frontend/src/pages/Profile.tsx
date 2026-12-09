import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { deleteResume, getProfileSummary, getResumeStatus, uploadResume } from "../api";
import type { ProfileSummary, ResumeStatus } from "../types";
import { scoreClass } from "./Practice";

function formatDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export default function Profile() {
  const [profile, setProfile] = useState<ProfileSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [resumeStatus, setResumeStatus] = useState<ResumeStatus | null>(null);
  const [resumeLoading, setResumeLoading] = useState(true);
  const [resumeError, setResumeError] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    getProfileSummary()
      .then((p) => {
        if (!cancelled) setProfile(p);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load your profile.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    getResumeStatus()
      .then((status) => {
        if (!cancelled) setResumeStatus(status);
      })
      .catch((err) => {
        if (!cancelled) {
          setResumeError(
            err instanceof Error ? err.message : "Could not load your resume status.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setResumeLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const onUploadResume = async () => {
    if (!selectedFile || uploading) return;
    setUploading(true);
    setResumeError(null);
    try {
      const status = await uploadResume(selectedFile);
      setResumeStatus(status);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "Could not upload your resume.",
      );
    } finally {
      setUploading(false);
    }
  };

  const onRemoveResume = async () => {
    if (removing) return;
    setRemoving(true);
    setResumeError(null);
    try {
      const status = await deleteResume();
      setResumeStatus(status);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "Could not remove your resume.",
      );
    } finally {
      setRemoving(false);
    }
  };

  if (loading) return <p className="muted">Loading profile…</p>;
  if (error) return <div className="error-box">{error}</div>;
  if (!profile) return null;

  const { user, practice } = profile;
  const readiness = profile.readiness_score;

  return (
    <div>
      <h1 className="page-title">Profile</h1>
      <p className="page-subtitle">Your interview readiness at a glance.</p>

      <div className="card profile-header">
        <div>
          <h2 style={{ margin: "0 0 4px" }}>
            {user.name}{" "}
            {user.is_demo && <span className="badge badge-gray">Demo account</span>}
          </h2>
          <p className="muted" style={{ margin: 0 }}>
            {user.email}
          </p>
          <p className="small muted" style={{ margin: "4px 0 0" }}>
            Member since {formatDate(user.created_at)}
          </p>
        </div>
      </div>

      <div className="card readiness-card">
        <div className="readiness-score">
          <div
            className={`big-score ${readiness !== null ? scoreClass(readiness) : ""}`}
            style={{ background: "none" }}
          >
            {readiness !== null ? Math.round(readiness) : "—"}
            {readiness !== null && <small> / 100</small>}
          </div>
          <div className="score-label">Readiness score</div>
        </div>
        <p className="muted" style={{ textAlign: "center", marginBottom: 0 }}>
          {profile.readiness_complete
            ? "Your readiness score is complete."
            : `Attempt all 4 rounds to complete your readiness score (${profile.rounds_attempted} of 4 rounds attempted)`}
        </p>
      </div>

      <div className="card resume-card" style={{ marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>Your resume snapshot</h3>
        {resumeLoading ? (
          <p className="muted" style={{ marginBottom: 0 }}>
            Loading resume…
          </p>
        ) : !resumeStatus?.has_resume ? (
          <>
            <p className="muted">
              Upload your resume (PDF) and Interview Coach will detect your skills,
              generate personalized questions from your experience, and tailor your
              interview rounds to them. Parsing is rules-based and runs locally —
              your resume text is never shown to anyone else.
            </p>
            {resumeError && <div className="error-box">{resumeError}</div>}
            <div className="resume-upload-row">
              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf,.pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
              <button
                type="button"
                className="btn"
                onClick={onUploadResume}
                disabled={!selectedFile || uploading}
              >
                {uploading ? "Uploading…" : "Upload"}
              </button>
            </div>
          </>
        ) : (
          <>
            <p style={{ marginTop: 0 }}>
              <strong>{resumeStatus.filename ?? "Resume"}</strong>
              {resumeStatus.uploaded_at && (
                <span className="muted">
                  {" "}
                  · Uploaded {formatDate(resumeStatus.uploaded_at)}
                </span>
              )}
            </p>
            {resumeError && <div className="error-box">{resumeError}</div>}
            {resumeStatus.snapshot && (
              <>
                {resumeStatus.snapshot.skills.length > 0 && (
                  <div className="resume-section">
                    <h4>Detected skills</h4>
                    <div className="resume-chips">
                      {resumeStatus.snapshot.skills.map((hit) => (
                        <span className="badge" key={hit.skill}>
                          {hit.skill}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {resumeStatus.snapshot.experience_years !== null && (
                  <p className="small muted">
                    ≈ {resumeStatus.snapshot.experience_years} years detected
                  </p>
                )}
                <p className="small muted" style={{ marginBottom: 4 }}>
                  Detected from your resume — best effort
                </p>
                {resumeStatus.snapshot.roles.length > 0 && (
                  <div className="resume-section">
                    <h4>Roles</h4>
                    <ul className="resume-list">
                      {resumeStatus.snapshot.roles.map((role) => (
                        <li key={role}>{role}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {resumeStatus.snapshot.projects.length > 0 && (
                  <div className="resume-section">
                    <h4>Projects</h4>
                    <ul className="resume-list">
                      {resumeStatus.snapshot.projects.map((project) => (
                        <li key={project}>{project}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {resumeStatus.snapshot.employers.length > 0 && (
                  <div className="resume-section">
                    <h4>Employers</h4>
                    <ul className="resume-list">
                      {resumeStatus.snapshot.employers.map((employer) => (
                        <li key={employer}>{employer}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
            <p className="small muted">
              {resumeStatus.personalized_question_count} personalized questions
              generated — they appear first in your Real Interview rounds
            </p>
            <div className="resume-upload-row">
              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf,.pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
              <button
                type="button"
                className="btn btn-secondary"
                onClick={onUploadResume}
                disabled={!selectedFile || uploading}
              >
                {uploading ? "Uploading…" : "Replace"}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={onRemoveResume}
                disabled={removing}
              >
                {removing ? "Removing…" : "Remove"}
              </button>
            </div>
          </>
        )}
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>Rounds</h3>
        {profile.rounds.map((r) => {
          const avg = r.average_score !== null ? Math.round(r.average_score) : null;
          return (
            <div className="progress-row" key={r.round_number}>
              <div className="progress-row-head">
                <span className="topic-name">
                  Round {r.round_number}: {r.name}{" "}
                  <span
                    className={`score-badge ${avg !== null ? scoreClass(avg) : "badge-gray"}`}
                  >
                    {r.label}
                  </span>
                </span>
                <span className="topic-stats">
                  {r.runs} run{r.runs === 1 ? "" : "s"} · Average: {avg !== null ? avg : "—"}{" "}
                  · Best: {r.best_score !== null ? Math.round(r.best_score) : "—"} · Last:{" "}
                  {r.last_score !== null ? Math.round(r.last_score) : "—"}
                </span>
              </div>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${avg ?? 0}%` }} />
              </div>
            </div>
          );
        })}
        <p className="small muted" style={{ marginBottom: 0 }}>
          <Link to="/interview">Run a round in Real Interview</Link> to improve these
          scores.
        </p>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>Practice summary</h3>
        <div className="stat-grid" style={{ marginBottom: 0 }}>
          <div className="stat-card">
            <div className="stat-value">{practice.total_attempts}</div>
            <div className="stat-label">Total attempts</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">
              {practice.overall_average !== null
                ? Math.round(practice.overall_average)
                : "—"}
            </div>
            <div className="stat-label">Overall average</div>
          </div>
          <div className="stat-card">
            <div className="stat-value" style={{ fontSize: "1.25rem" }}>
              {practice.strongest_topic ?? "—"}
            </div>
            <div className="stat-label">Strongest topic</div>
          </div>
          <div className="stat-card">
            <div className="stat-value" style={{ fontSize: "1.25rem" }}>
              {practice.weakest_topic ?? "—"}
            </div>
            <div className="stat-label">Weakest topic</div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Recent interviews</h3>
        {profile.recent_interviews.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
            No interviews yet — your completed and in-progress interviews will appear
            here once you <Link to="/interview">start one</Link>.
          </p>
        ) : (
          <div className="attempt-list">
            {profile.recent_interviews.map((item) => {
              const roundEntries = Object.entries(item.round_scores).sort(
                ([a], [b]) => Number(a) - Number(b),
              );
              return (
                <div className="interview-item" key={item.id}>
                  <span className="date">{formatDate(item.created_at)}</span>
                  <span className="interview-mode">
                    {item.mode === "single"
                      ? `Round ${item.target_round ?? "?"} practice`
                      : "Full interview"}
                    {item.status !== "completed" && (
                      <span className="badge badge-gray" style={{ marginLeft: 8 }}>
                        {item.status.replace("_", " ")}
                      </span>
                    )}
                  </span>
                  <span className="meta">
                    {roundEntries.map(([round, score]) => (
                      <span
                        key={round}
                        className={`score-badge ${scoreClass(score)}`}
                        title={`Round ${round}`}
                      >
                        R{round}: {Math.round(score)}
                      </span>
                    ))}
                  </span>
                  {item.overall_score !== null ? (
                    <span className={`score-badge ${scoreClass(item.overall_score)}`}>
                      {Math.round(item.overall_score)}
                    </span>
                  ) : (
                    <span className="score-badge badge-gray">—</span>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
