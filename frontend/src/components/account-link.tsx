"use client";
import Link from "next/link";
import { useAuth } from "./auth-provider";
export function AccountLink({
  children,
  className,
  register = false,
}: {
  children: React.ReactNode;
  className?: string;
  register?: boolean;
}) {
  const { user } = useAuth();
  return (
    <Link
      href={user ? "/learn" : register ? "/sign-in?mode=register" : "/sign-in"}
      className={className}
    >
      {user ? "Open your workspace" : children}
    </Link>
  );
}
