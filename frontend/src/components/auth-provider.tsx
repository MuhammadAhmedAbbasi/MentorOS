"use client";
import { createContext, useContext, useEffect, useState } from "react";
import { ApiClient, type Schema } from "@/services/api";

type Auth = {
  client: ApiClient;
  user: Schema["UserView"] | null;
  setUser: (user: Schema["UserView"] | null) => void;
  expired: boolean;
  logout: () => Promise<void>;
};
const Context = createContext<Auth | null>(null);
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new ApiClient());
  const [user, setUserState] = useState<Schema["UserView"] | null>(null);
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    client.setUnauthorizedHandler(() => {
      setUserState(null);
      setExpired(true);
    });
  }, [client]);
  const setUser = (value: Schema["UserView"] | null) => {
    setUserState(value);
    setExpired(false);
  };
  const logout = async () => {
    const request = client.logout();
    setUser(null);
    await request;
  };
  return (
    <Context.Provider value={{ client, user, setUser, expired, logout }}>
      {children}
    </Context.Provider>
  );
}
export function useAuth() {
  const value = useContext(Context);
  if (!value) throw new Error("Authentication context unavailable");
  return value;
}
