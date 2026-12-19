import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiRequest } from "../../services/api";

export interface AuthenticatedUser {
  id: string;
  username: string;
  role: "ADMIN" | "STAFF";
  is_active: boolean;
}

interface AuthContextValue {
  user: AuthenticatedUser | null;
  loading: boolean;
  error: string;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    try {
      const current = await apiRequest<AuthenticatedUser>("/auth/me");
      setUser(current);
      setError("");
    } catch (requestError) {
      if (
        requestError instanceof Error &&
        "status" in requestError &&
        requestError.status === 401
      ) {
        setUser(null);
        setError("");
      } else {
        setUser(null);
        setError(
          "Unable to verify your session. Check the API and try again.",
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
    const handleUnauthorized = () => {
      setUser(null);
    };
    window.addEventListener("inba:unauthorized", handleUnauthorized);
    return () =>
      window.removeEventListener("inba:unauthorized", handleUnauthorized);
  }, [reload]);

  const login = useCallback(async (username: string, password: string) => {
    const authenticated = await apiRequest<AuthenticatedUser>("/auth/login", {
      method: "POST",
      body: { username, password },
    });
    setUser(authenticated);
    setError("");
  }, []);

  const logout = useCallback(async () => {
    await apiRequest<void>("/auth/logout", { method: "POST" });
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, error, login, logout }),
    [user, loading, error, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
