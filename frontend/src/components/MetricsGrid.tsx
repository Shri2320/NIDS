import { Shield, AlertTriangle, Activity, Wifi, TrendingUp } from 'lucide-react';
import type { Metrics } from '../hooks/useWebSocket';

interface MetricsGridProps {
  metrics: Metrics | null;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes.toFixed(0)} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(2)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

function MetricCard({
  title,
  value,
  subtitle,
  hint,
  icon,
  color,
  trend,
}: {
  title: string;
  value: string | number;
  subtitle: string;
  hint?: string;
  icon: React.ReactNode;
  color: string;
  trend?: 'up' | 'down' | 'neutral';
}) {
  return (
    <div
      title={hint}
      className={`bg-card border border-border rounded-2xl p-6 shadow-2xl ${color} transition-all hover:scale-[1.02] duration-300`}
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-background/50 rounded-xl">{icon}</div>
          <div>
            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest">{title}</p>
            <p className="text-3xl font-bold mt-1 font-mono">{value}</p>
          </div>
        </div>
        {trend && (
          <div className={`p-1.5 rounded-lg ${trend === 'up' ? 'bg-accent-red/10' : 'bg-accent-green/10'}`}>
            <TrendingUp className={`w-4 h-4 ${trend === 'up' ? 'text-accent-red' : 'text-accent-green'} ${trend === 'down' ? 'rotate-180' : ''}`} />
          </div>
        )}
      </div>
      <p className="text-xs text-slate-600 font-mono">{subtitle}</p>
    </div>
  );
}

export default function MetricsGrid({ metrics }: MetricsGridProps) {
  if (!metrics) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="bg-card border border-border rounded-2xl p-6 animate-pulse">
            <div className="h-4 bg-slate-800 rounded w-20 mb-4" />
            <div className="h-8 bg-slate-800 rounded w-16 mb-2" />
            <div className="h-3 bg-slate-800 rounded w-32" />
          </div>
        ))}
      </div>
    );
  }

  const bytesPerSecond = metrics.bytes_per_second ?? 0;
  const throughput =
    bytesPerSecond >= 1024 ** 2
      ? `${(bytesPerSecond / 1024 ** 2).toFixed(2)} MB/s`
      : `${(bytesPerSecond / 1024).toFixed(1)} KB/s`;

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
      <MetricCard
        title="Total Packets"
        value={(metrics.total_packets ?? 0).toLocaleString()}
        subtitle={`${(metrics.packets_per_second ?? 0).toFixed(1)} pkts/s`}
        hint="All packets captured since the system started"
        icon={<Wifi className="w-5 h-5 text-accent-blue" />}
        color="hover:shadow-[0_0_30px_rgba(6,182,212,0.1)]"
        trend={(metrics.packets_per_second ?? 0) > 0 ? 'up' : 'neutral'}
      />
      <MetricCard
        title="Active Alerts"
        value={(metrics.active_alerts ?? 0).toLocaleString()}
        subtitle={`${metrics.critical_alerts ?? 0} critical, ${metrics.high_alerts ?? 0} high`}
        hint={`Unresolved alerts from the last ${metrics.active_window_minutes ?? 60} minutes`}
        icon={<AlertTriangle className="w-5 h-5 text-accent-red" />}
        color="hover:shadow-[0_0_30px_rgba(239,68,68,0.1)]"
        trend={(metrics.critical_alerts ?? 0) > 0 ? 'up' : 'down'}
      />
      <MetricCard
        title="Active Threats"
        value={(metrics.active_threats ?? 0).toLocaleString()}
        subtitle="Sources with score > 50"
        hint="Sources with a threat score above 50 that were seen recently"
        icon={<Shield className="w-5 h-5 text-accent-yellow" />}
        color="hover:shadow-[0_0_30px_rgba(234,179,8,0.1)]"
        trend={(metrics.active_threats ?? 0) > 0 ? 'up' : 'neutral'}
      />
      <MetricCard
        title="Throughput"
        value={throughput}
        subtitle={`${formatBytes(metrics.total_bytes ?? 0)} total`}
        hint={`Average over the last ${metrics.rate_window_seconds ?? 10} seconds`}
        icon={<Activity className="w-5 h-5 text-accent-green" />}
        color="hover:shadow-[0_0_30px_rgba(34,197,94,0.1)]"
        trend="neutral"
      />
    </div>
  );
}
