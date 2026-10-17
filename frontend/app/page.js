"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useUser } from "@/lib/user";

export default function Home() {
  const { loading, user } = useUser();
  const router = useRouter();
  useEffect(() => {
    if (!loading) router.replace(user ? "/sections" : "/login");
  }, [loading, user, router]);
  return <p className="muted center-pad">Загрузка…</p>;
}
