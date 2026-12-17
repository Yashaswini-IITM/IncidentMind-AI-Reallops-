import { createContext, useContext, useEffect, useState } from "react";
import api from "./api";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [org, setOrg] = useState(null);
  const [loading, setLoading] = useState(!!localStorage.getItem("im_token"));

  useEffect(() => {
    if (!localStorage.getItem("im_token")) return;
    api.get("/auth/me")
      .then((r) => { setUser(r.data.user); setOrg(r.data.organization); })
      .catch(() => localStorage.removeItem("im_token"))
      .finally(() => setLoading(false));
  }, []);

  const store = (d) => {
    localStorage.setItem("im_token", d.token);
    setUser(d.user);
    api.get("/auth/me").then((r) => setOrg(r.data.organization)).catch(() => {});
  };
  const login = async (email, password) => store((await api.post("/auth/login", { email, password })).data);
  const register = async (payload) => store((await api.post("/auth/register", payload)).data);
  const logout = () => { localStorage.removeItem("im_token"); setUser(null); setOrg(null); };
  const canWrite = user && ["admin", "engineer"].includes(user.role);

  return <Ctx.Provider value={{ user, org, loading, login, register, logout, canWrite, isAdmin: user?.role === "admin" }}>{children}</Ctx.Provider>;
}
