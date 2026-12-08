import { Suspense } from "react";
import { AuthFoundation } from "@/components/auth-foundation";
export default function SignIn() {
  return (
    <Suspense
      fallback={
        <main id="main" className="auth-loading">
          Opening your space…
        </main>
      }
    >
      <AuthFoundation />
    </Suspense>
  );
}
