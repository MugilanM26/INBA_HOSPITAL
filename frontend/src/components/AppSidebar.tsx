import { NavLink } from "react-router-dom";
import { navigationItems } from "../app/navigation";
import { useAuth } from "../features/auth/AuthContext";

interface AppSidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onClose: () => void;
}

export default function AppSidebar({
  collapsed,
  mobileOpen,
  onClose,
}: AppSidebarProps) {
  const { user } = useAuth();
  const visibleItems = navigationItems.filter(
    (item) => !item.adminOnly || user?.role === "ADMIN",
  );
  return (
    <aside
      aria-label="Main navigation"
      className={`sidebar${collapsed ? " sidebar--collapsed" : ""}${mobileOpen ? " sidebar--mobile-open" : ""}`}
    >
      <NavLink
        aria-label="INBA Hospital dashboard"
        className="brand"
        onClick={onClose}
        to="/"
      >
        <img
          alt=""
          className="brand__logo"
          src="/assets/inba-hospital-logo.jpeg"
        />
        <span className="brand__name">
          INBA <strong>Hospital</strong>
          <small>CARE, WITH CLARITY</small>
        </span>
      </NavLink>

      <div className="sidebar__section-label">WORKSPACE</div>
      <nav className="sidebar__nav">
        {visibleItems.map(({ label, path, icon: Icon }) => (
          <NavLink
            aria-label={label}
            className={({ isActive }) =>
              `nav-item${isActive ? " nav-item--active" : ""}`
            }
            end={path === "/"}
            key={path}
            onClick={onClose}
            title={label}
            to={path}
          >
            <Icon aria-hidden="true" size={19} strokeWidth={1.8} />
            <span className="nav-item__label">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar__bottom">
        <div className="sidebar__help-card">
          <div className="sidebar__help-icon">
            <span>i</span>
          </div>
          <p>Secure workspace</p>
          <span>Access is checked by the hospital API.</span>
        </div>
        <div className="sidebar__version">INBA HOSPITAL <span>v1.0</span></div>
      </div>
    </aside>
  );
}
