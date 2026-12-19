import { Menu, LogOut } from "lucide-react";
import type { NavigationItem } from "../app/navigation";
import type { AuthenticatedUser } from "../features/auth/AuthContext";

interface AppHeaderProps {
  activePage: NavigationItem;
  onMenuClick: () => void;
  user: AuthenticatedUser;
  onLogout: () => void;
  loggingOut: boolean;
  logoutError: string;
}

const dateFormatter = new Intl.DateTimeFormat("en-IN", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});

export default function AppHeader({
  activePage,
  onMenuClick,
  user,
  onLogout,
  loggingOut,
  logoutError,
}: AppHeaderProps) {
  return (
    <header className="topbar">
      <div className="topbar__left">
        <button
          aria-label="Toggle navigation"
          className="icon-button topbar__menu"
          onClick={onMenuClick}
          type="button"
        >
          <Menu size={20} />
        </button>
        <div className="breadcrumb">
          <span>Workspace</span>
          <span className="breadcrumb__slash">/</span>
          <strong>{activePage.label}</strong>
        </div>
      </div>

      <div className="topbar__right">
        <div className="topbar__date">{dateFormatter.format(new Date())}</div>
        <div className="topbar__profile">
          <span className="avatar avatar--admin">
            {user.username.slice(0, 2).toUpperCase()}
          </span>
          <span className="profile-button__text">
            <strong>{user.username}</strong>
            <small>{user.role}</small>
          </span>
        </div>
        <button
          className="logout-button"
          disabled={loggingOut}
          onClick={onLogout}
          type="button"
        >
          <LogOut aria-hidden="true" size={16} />
          {loggingOut ? "Signing out..." : "Sign out"}
        </button>
        {logoutError && (
          <span className="logout-error" role="alert">
            {logoutError}
          </span>
        )}
      </div>
    </header>
  );
}
