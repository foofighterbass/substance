import { requireAuth } from "@/lib/auth";
import { fetchUser, ApiError } from "@/lib/backend";
import { redirect, notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatDate } from "@/lib/utils";
import Link from "next/link";

export default async function UserDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const token = await requireAuth();
  const { id } = await params;
  const userId = Number(id);

  if (isNaN(userId)) notFound();

  let user;
  try {
    user = await fetchUser(token, userId);
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) redirect("/login");
    if (err instanceof ApiError && err.status === 404) notFound();
    throw err;
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div className="flex items-center gap-3">
        <Link href="/users" className="text-sm text-muted-foreground hover:text-foreground">
          ← Пользователи
        </Link>
      </div>

      <h1 className="text-xl font-semibold">
        {user.first_name ?? "—"}
        {user.username ? ` (@${user.username})` : ""}
      </h1>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Данные пользователя</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
            <dt className="text-muted-foreground">ID</dt>
            <dd className="font-mono">{user.id}</dd>

            <dt className="text-muted-foreground">Telegram ID</dt>
            <dd className="font-mono">{user.telegram_id}</dd>

            <dt className="text-muted-foreground">Username</dt>
            <dd>{user.username ? `@${user.username}` : "—"}</dd>

            <dt className="text-muted-foreground">Имя</dt>
            <dd>{user.first_name ?? "—"}</dd>

            <dt className="text-muted-foreground">Дата регистрации</dt>
            <dd>{formatDate(user.created_at)}</dd>

            <dt className="text-muted-foreground">Согласие на биометрию</dt>
            <dd>
              {user.consent_biometric_at ? (
                <span className="text-green-700">{formatDate(user.consent_biometric_at)}</span>
              ) : (
                <span className="text-muted-foreground">Не дано</span>
              )}
            </dd>

            <dt className="text-muted-foreground">Баланс генераций</dt>
            <dd className="font-semibold">{user.generations_balance}</dd>
          </dl>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Действия</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="outline" size="sm" disabled title="В разработке">
            Изменить квоту
          </Button>
          <Button variant="outline" size="sm" disabled title="В разработке">
            Заблокировать
          </Button>
          <Button variant="destructive" size="sm" disabled title="В разработке">
            Удалить данные
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
