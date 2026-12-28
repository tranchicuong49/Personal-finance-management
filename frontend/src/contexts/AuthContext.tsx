import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { api, setAccessToken, tryRefreshAccessToken } from "../lib/api";
import type { TokenResponse, User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (usernameOrEmail: string, password: string) => Promise<void>;
  register: (
    username: string,
    email: string,
    password: string,
    fullName?: string
  ) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const res = await api.get<User>("/users/me");
    setUser(res.data);
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const token = await tryRefreshAccessToken();
        if (token && active) {
          const res = await api.get<User>("/users/me");
          if (active) {
            setUser(res.data);
          }
        }
      } catch {
        if (active) {
          setAccessToken(null);
          setUser(null);
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (usernameOrEmail: string, password: string) => {
      const res = await api.post<TokenResponse>("/auth/login", {
        username_or_email: usernameOrEmail,
        password,
      });
      setAccessToken(res.data.access_token);
      await refreshUser();
    },
    [refreshUser]
  );

  const register = useCallback(
    async (
      username: string,
      email: string,
      password: string,
      fullName?: string
    ) => {
      const cleanedFullName = fullName?.trim();
      await api.post("/auth/register", {
        username,
        email,
        password,
        ...(cleanedFullName ? { full_name: cleanedFullName } : {}),
      });
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isLoading, login, register, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth phải được dùng bên trong AuthProvider");
  }
  return ctx;
}
