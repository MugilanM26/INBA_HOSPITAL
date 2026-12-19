import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Check, KeyRound, Plus, Search, Shield, UserRound, UserX } from "lucide-react";
import { apiErrorMessage, apiRequest } from "../../services/api";

interface StaffAccount {
  id: string;
  username: string;
  role: "ADMIN" | "STAFF";
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

interface PermissionItem {
  code: string;
  description: string;
  module: string;
  is_active: boolean;
}

const unassignableCodes = new Set([
  "AUDIT_VIEW",
  "STAFF_VIEW",
  "STAFF_CREATE",
  "STAFF_UPDATE",
  "PERMISSIONS_MANAGE",
  "SETTINGS_MANAGE",
  "FINANCIAL_APPROVAL",
]);

export default function StaffPage() {
  const [accounts, setAccounts] = useState<StaffAccount[]>([]);
  const [permissions, setPermissions] = useState<PermissionItem[]>([]);
  const [selected, setSelected] = useState<StaffAccount | null>(null);
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [username, setUsername] = useState("");
  const [newUsername, setNewUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadAccounts = useCallback(async () => {
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (search.trim()) {
        params.set("username", search.trim());
      }
      const result = await apiRequest<StaffAccount[]>(
        `/admin/staff?${params.toString()}`,
      );
      setAccounts(result.filter((account) => account.role === "STAFF"));
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
      setAccounts([]);
    }
  }, [search]);

  const loadPermissions = useCallback(async () => {
    try {
      const result = await apiRequest<PermissionItem[]>("/admin/permissions");
      setPermissions(
        result.filter(
          (permission) =>
            permission.is_active && !unassignableCodes.has(permission.code),
        ),
      );
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, []);

  useEffect(() => {
    void loadAccounts();
  }, [loadAccounts]);

  useEffect(() => {
    void loadPermissions();
  }, [loadPermissions]);

  useEffect(() => {
    if (!selected) {
      setSelectedCodes([]);
      return;
    }
    let active = true;
    void apiRequest<{ user_id: string; permission_codes: string[] }>(
      `/admin/staff/${selected.id}/permissions`,
    )
      .then((result) => {
        if (active) {
          setSelectedCodes(result.permission_codes);
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(apiErrorMessage(requestError));
        }
      });
    return () => {
      active = false;
    };
  }, [selected]);

  const groupedPermissions = useMemo(
    () =>
      permissions.reduce<Record<string, PermissionItem[]>>((groups, item) => {
        groups[item.module] = [...(groups[item.module] ?? []), item];
        return groups;
      }, {}),
    [permissions],
  );

  async function createStaff(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const account = await apiRequest<StaffAccount>("/admin/staff", {
        method: "POST",
        body: { username: newUsername.trim(), password },
      });
      setNewUsername("");
      setPassword("");
      setNotice(`Staff account ${account.username} created.`);
      await loadAccounts();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function updateUsername(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const account = await apiRequest<StaffAccount>(
        `/admin/staff/${selected.id}`,
        { method: "PATCH", body: { username: username.trim() } },
      );
      setSelected(account);
      setNotice("Username updated.");
      await loadAccounts();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(account: StaffAccount) {
    const action = account.is_active ? "deactivate" : "activate";
    const confirmation = account.is_active
      ? `Deactivate ${account.username}? Their active sessions will be revoked.`
      : `Activate ${account.username}?`;
    if (!window.confirm(confirmation)) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await apiRequest<StaffAccount>(
        `/admin/staff/${account.id}/${action}`,
        { method: "POST" },
      );
      setNotice(
        `${updated.username} ${updated.is_active ? "activated" : "deactivated"}.`,
      );
      await loadAccounts();
      if (selected?.id === updated.id) {
        setSelected(updated);
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function savePermissions() {
    if (!selected) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest<{ user_id: string; permission_codes: string[] }>(
        `/admin/staff/${selected.id}/permissions`,
        { method: "PUT", body: { permission_codes: selectedCodes } },
      );
      setSelectedCodes(result.permission_codes);
      setNotice("Staff permissions updated.");
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="module-page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">ADMINISTRATION</div>
          <h1>Staff management</h1>
          <p>Create STAFF accounts, manage status and configure operational access.</p>
        </div>
      </div>

      {error && <div className="form-alert" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status">{notice}</div>}

      <form className="surface-card module-form" onSubmit={(event) => void createStaff(event)}>
        <div className="section-heading">
          <UserRound aria-hidden="true" size={19} />
          <div>
            <h2>Create a STAFF account</h2>
            <p>Only STAFF accounts can be created here. Role assignments cannot be changed from this screen.</p>
          </div>
        </div>
        <div className="form-grid form-grid--compact">
          <label className="form-field">
            <span>Username <b>*</b></span>
            <input maxLength={100} onChange={(event) => setNewUsername(event.target.value)} required value={newUsername} />
          </label>
          <label className="form-field">
            <span>Initial password <b>*</b></span>
            <input
              autoComplete="new-password"
              minLength={12}
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </label>
        </div>
        <div className="form-actions">
          <span className="subtle-text">Minimum 12 characters. Password is never shown again.</span>
          <button className="primary-button" disabled={busy} type="submit">
            <Plus aria-hidden="true" size={16} />
            {busy ? "Creating..." : "Create STAFF"}
          </button>
        </div>
      </form>

      <section className="surface-card records-card">
        <div className="records-toolbar">
          <form
            className="search-input"
            onSubmit={(event) => {
              event.preventDefault();
              void loadAccounts();
            }}
          >
            <Search aria-hidden="true" size={17} />
            <input
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search username"
              value={search}
            />
          </form>
          <span className="records-count">{accounts.length} STAFF account{accounts.length === 1 ? "" : "s"}</span>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr><th>Username</th><th>Role</th><th>Status</th><th>Created</th><th>Action</th></tr>
            </thead>
            <tbody>
              {accounts.map((account) => (
                <tr className={selected?.id === account.id ? "data-table__selected" : ""} key={account.id}>
                  <td><button className="table-link" onClick={() => { setSelected(account); setUsername(account.username); }} type="button">{account.username}</button></td>
                  <td><span className="role-pill">{account.role}</span></td>
                  <td><span className={`status-pill${account.is_active ? " status-pill--active" : " status-pill--inactive"}`}>{account.is_active ? "Active" : "Inactive"}</span></td>
                  <td>{new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "Asia/Kolkata" }).format(new Date(account.created_at))}</td>
                  <td>
                    <button className="text-button" disabled={busy} onClick={() => void toggleActive(account)} type="button">
                      <UserX size={15} />{account.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
              {accounts.length === 0 && (
                <tr><td className="table-empty" colSpan={5}>No STAFF accounts found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {selected && (
        <section className="staff-access-grid">
          <form className="surface-card module-form" onSubmit={(event) => void updateUsername(event)}>
            <div className="section-heading">
              <UserRound aria-hidden="true" size={19} />
              <div><h2>Account details</h2><p>{selected.role} · {selected.is_active ? "Active" : "Inactive"}</p></div>
            </div>
            <label className="form-field">
              <span>Username</span>
              <input onChange={(event) => setUsername(event.target.value)} required value={username} />
            </label>
            <div className="form-actions">
              <button className="secondary-button" onClick={() => setSelected(null)} type="button">Close</button>
              <button className="primary-button" disabled={busy} type="submit">Save username</button>
            </div>
          </form>

          <section className="surface-card module-form">
            <div className="section-heading">
              <Shield aria-hidden="true" size={19} />
              <div><h2>Operational permissions</h2><p>Changes take effect on the next backend authorization check.</p></div>
            </div>
            <div className="permission-groups">
              {Object.entries(groupedPermissions).map(([module, items]) => (
                <fieldset className="permission-group" key={module}>
                  <legend>{module}</legend>
                  {items.map((permission) => (
                    <label className="permission-option" key={permission.code}>
                      <input
                        checked={selectedCodes.includes(permission.code)}
                        onChange={(event) =>
                          setSelectedCodes((codes) =>
                            event.target.checked
                              ? [...codes, permission.code]
                              : codes.filter((code) => code !== permission.code),
                          )
                        }
                        type="checkbox"
                      />
                      <span><strong>{permission.code}</strong><small>{permission.description}</small></span>
                    </label>
                  ))}
                </fieldset>
              ))}
            </div>
            <div className="form-actions">
              <span className="subtle-text"><KeyRound size={14} /> Admin-only access is not assignable.</span>
              <button className="primary-button" disabled={busy} onClick={() => void savePermissions()} type="button">
                <Check size={16} />Save permissions
              </button>
            </div>
          </section>
        </section>
      )}
    </section>
  );
}
