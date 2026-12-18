"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useUser } from "@/lib/user";

export default function Header() {
  const { user, setUser } = useUser();
  const pathname = usePathname();
  const router = useRouter();

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    setUser(null);
    router.replace("/login");
  }

  return (
    <header className="topbar">
      <Link href="/" className="brand">
        <span className="brand-mark" aria-hidden>◎</span> Knowledge Map
      </Link>
      {user && (
        <nav className="topnav">
          <Link href="/sections" className={pathname.startsWith("/sections") ? "active" : ""}>Разделы</Link>
          <Link href="/map" className={pathname.startsWith("/map") ? "active" : ""}>Карта</Link>
          {user.role === "admin" && (
            <Link href="/admin" className={pathname.startsWith("/admin") ? "active" : ""}>Администрирование</Link>
          )}
          <span className="topnav-user">{user.email}</span>
          <button className="link-button" onClick={logout}>Выйти</button>
        </nav>
      )}
    </header>
  );
}
