"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "./api";

const UserContext = createContext(null);

export function UserProvider({ children }) {
  const [state, setState] = useState({ loading: true, user: null });

  const refresh = useCallback(() => {
    api("/me")
      .then((user) => setState({ loading: false, user }))
      .catch(() => setState({ loading: false, user: null }));
  }, []);

  useEffect(refresh, [refresh]);

  const setUser = useCallback((user) => setState({ loading: false, user }), []);
  return <UserContext.Provider value={{ ...state, setUser, refresh }}>{children}</UserContext.Provider>;
}

export const useUser = () => useContext(UserContext);

export function useRequireUser() {
  const { loading, user } = useUser();
  const router = useRouter();
  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);
  return user;
}
