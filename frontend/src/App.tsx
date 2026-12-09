import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { clearToken, getMe, getToken } from "./api";
import type { User } from "./types";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Practice from "./pages/Practice";
import History from "./pages/History";
import Progress from "./pages/Progress";
import RealInterview from "./pages/RealInterview";
import Profile from "./pages/Profile";
import Landing from "./pages/Landing";

function ProtectedRoute({ children }: { children: ReactNode }) {
  if (!getToken()) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function Layout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    let cancelled = false;
    getMe()
      .then((u) => {
        if (!cancelled) setUser(u);
      })
      .catch(() => {
        // Nav still renders; pages surface their own errors.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const logout = () => {
    clearToken();
    navigate("/login");
  };

  return (
    <div className="app-shell">
      <header className="nav">
        <div className="nav-inner">
          <Link to="/" className="nav-brand">
            Interview Coach
          </Link>
          <nav className="nav-links">
            <NavLink to="/" end>
              Topics
            </NavLink>
            <NavLink to="/history">History</NavLink>
            <NavLink to="/progress">Progress</NavLink>
            <NavLink to="/interview">Real Interview</NavLink>
            <NavLink to="/profile">Profile</NavLink>
          </nav>
          <div className="nav-user">
            {user && <span className="user-email">{user.email}</span>}
            <button type="button" className="btn btn-ghost" onClick={logout}>
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="main">{children}</main>
      <footer className="footer">
        Interview Coach — practice answers are scored by an AI model when configured,
        otherwise by transparent rubric key-point matching.
      </footer>
    </div>
  );
}

function ProtectedPage({ children }: { children: ReactNode }) {
  return (
    <ProtectedRoute>
      <Layout>{children}</Layout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route
        path="/"
        element={
          getToken() ? (
            <ProtectedPage>
              <Dashboard />
            </ProtectedPage>
          ) : (
            <Landing />
          )
        }
      />
      <Route
        path="/practice"
        element={
          <ProtectedPage>
            <Practice />
          </ProtectedPage>
        }
      />
      <Route
        path="/history"
        element={
          <ProtectedPage>
            <History />
          </ProtectedPage>
        }
      />
      <Route
        path="/history/:id"
        element={
          <ProtectedPage>
            <History />
          </ProtectedPage>
        }
      />
      <Route
        path="/progress"
        element={
          <ProtectedPage>
            <Progress />
          </ProtectedPage>
        }
      />
      <Route
        path="/interview"
        element={
          <ProtectedPage>
            <RealInterview />
          </ProtectedPage>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedPage>
            <Profile />
          </ProtectedPage>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
