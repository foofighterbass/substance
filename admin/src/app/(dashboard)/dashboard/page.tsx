import { requireAuth } from "@/lib/auth";
import { fetchStats } from "@/lib/backend";
import { redirect } from "next/navigation";
import { ApiError } from "@/lib/backend";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import type { AdminStatsOut } from "@/types/api";

function calcMargin(stats: AdminStatsOut): string {
  const STARS_TO_USD = 0.013;
  const revenue = stats.revenue_stars_24h * STARS_TO_USD;
  if (revenue === 0) return "—";
  const margin = ((revenue - stats.cost_usd_24h) / revenue) * 100;
  return `${margin.toFixed(1)}%`;
}

interface KpiCardProps {
  title: string;
  value: string | number;
  description?: string;
}

function KpiCard({ title, value, description }: KpiCardProps) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardDescription>{title}</CardDescription>
        <CardTitle className="text-3xl">{value}</CardTitle>
      </CardHeader>
      {description && (
        <CardContent>
          <p className="text-xs text-muted-foreground">{description}</p>
        </CardContent>
      )}
    </Card>
  );
}

export default async function DashboardPage() {
  const token = await requireAuth();

  let stats: AdminStatsOut;
  try {
    stats = await fetchStats(token);
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      redirect("/login");
    }
    throw err;
  }

  const STARS_TO_USD = 0.013;
  const revenueUsd = (stats.revenue_stars_24h * STARS_TO_USD).toFixed(2);
  const margin = calcMargin(stats);

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Дашборд</h1>

      <section>
        <h2 className="text-sm font-medium text-muted-foreground mb-3">Пользователи</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <KpiCard title="Всего пользователей" value={stats.total_users} />
          <KpiCard title="Новых за 24ч" value={stats.new_users_24h} />
        </div>
      </section>

      <section>
        <h2 className="text-sm font-medium text-muted-foreground mb-3">Генерации</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <KpiCard title="Всего генераций" value={stats.generations_total} />
          <KpiCard title="За 24ч" value={stats.generations_24h} />
          <KpiCard title="Успешных за 24ч" value={stats.generations_succeeded_24h} />
          <KpiCard title="Провальных за 24ч" value={stats.generations_failed_24h} />
        </div>
      </section>

      <section>
        <h2 className="text-sm font-medium text-muted-foreground mb-3">Финансы (24ч)</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <KpiCard
            title="Выручка Stars"
            value={stats.revenue_stars_24h}
            description={`≈ $${revenueUsd} gross (до вычета ~32% Telegram)`}
          />
          <KpiCard
            title="Cost USD"
            value={`$${stats.cost_usd_24h.toFixed(4)}`}
          />
          <KpiCard
            title="Est. margin (net)"
            value={margin}
            description="(revenue_stars × 0.013 − cost) / (revenue_stars × 0.013)"
          />
        </div>
      </section>
    </div>
  );
}
