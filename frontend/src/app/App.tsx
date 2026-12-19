import { useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import AppHeader from "../components/AppHeader";
import AppSidebar from "../components/AppSidebar";
import BillingPage from "../features/billing/BillingPage";
import DashboardPage from "../features/dashboard/DashboardPage";
import LoginPage from "../features/auth/LoginPage";
import { useAuth } from "../features/auth/AuthContext";
import PatientsPage from "../features/patients/PatientsPage";
import StaffPage from "../features/staff/StaffPage";
import { apiErrorMessage } from "../services/api";
import { navigationItems } from "./navigation";
import "./app.css";

export default function App() {
  const { user, loading, logout } = useAuth();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const location = useLocation();
  const navigate = useNavigate();
  const activePage =
    navigationItems.find((item) => item.path === location.pathname) ??
    navigationItems[0];

  if (loading) {
    return (
      <main className="app-loading" role="status">
        Checking your session...
      </main>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route element={<LoginPage />} path="/login" />
        <Route
          element={
            <Navigate
              replace
              state={{ from: location.pathname }}
              to="/login"
            />
          }
          path="*"
        />
      </Routes>
    );
  }

  async function handleLogout() {
    setLogoutError("");
    setLoggingOut(true);
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch (error) {
      setLogoutError(apiErrorMessage(error));
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="app-shell">
      <AppSidebar
        collapsed={sidebarCollapsed}
        mobileOpen={mobileSidebarOpen}
        onClose={() => setMobileSidebarOpen(false)}
      />
      {mobileSidebarOpen && (
        <button
          aria-label="Close navigation"
          className="sidebar-backdrop"
          onClick={() => setMobileSidebarOpen(false)}
          type="button"
        />
      )}
      <div
        className={`app-main${sidebarCollapsed ? " app-main--expanded" : ""}`}
      >
        <AppHeader
          activePage={activePage}
          loggingOut={loggingOut}
          logoutError={logoutError}
          onLogout={() => void handleLogout()}
          onMenuClick={() => {
            if (window.matchMedia("(max-width: 760px)").matches) {
              setMobileSidebarOpen((open) => !open);
            } else {
              setSidebarCollapsed((collapsed) => !collapsed);
            }
          }}
          user={user}
        />
        <main className="page-content">
          <Routes>
            <Route element={<DashboardPage />} path="/" />
            <Route element={<PatientsPage />} path="/patients" />
            <Route element={<BillingPage />} path="/billing" />
            <Route
              element={
                user.role === "ADMIN" ? (
                  <StaffPage />
                ) : (
                  <Navigate replace to="/" />
                )
              }
              path="/staff"
            />
            <Route element={<Navigate replace to="/" />} path="*" />
          </Routes>
          <footer className="page-footer">
            <span>INBA Hospital · {user.role} workspace</span>
            <span>Access is enforced by the backend</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
