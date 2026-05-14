import { redirect } from "next/navigation";
import { getToken } from "@/lib/auth";
import { LoginForm } from "./login-form";

export default async function LoginPage() {
  const token = await getToken();
  if (token) redirect("/dashboard");

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <div className="w-full max-w-sm space-y-6">
        <div className="text-center">
          <h1 className="text-2xl font-semibold tracking-tight">Вход в панель</h1>
          <p className="text-sm text-muted-foreground mt-1">AI Dating Profile Booster</p>
        </div>
        <LoginForm />
      </div>
    </div>
  );
}
