import { useState, useEffect, useCallback, useRef } from 'react';
import { Search, ChevronDown, ChevronUp, CheckCircle, AlertTriangle, Loader2, Globe } from 'lucide-react';
import { format } from 'date-fns';
import GeoMap from '../components/GeoMap';
import { toDate } from '../utils/time';

interface Alert {
  id: number;
  timestamp: string;
  alert_type: string;
  severity: string;
  src_ip: string;
  dst_ip: string | null;
  src_port?: number | null;
  dst_port?: number | null;
  protocol?: string | null;
  rule_triggered?: string | null;
  description: string;
  is_resolved: number;
}

interface AlertStats {
  total: number;
  active: number;
  resolved: number;
  active_by_severity: Record<string, number>;
  active_window_minutes: number;
}

const PAGE_SIZE = 100;
const REFRESH_MS = 5000;

const severityColors: Record<string, string> = {
  Critical: 'bg-accent-red/20 text-accent-red border-accent-red',
  High: 'bg-accent-orange/20 text-accent-orange border-accent-orange',
  Medium: 'bg-accent-yellow/20 text-accent-yellow border-accent-yellow',
  Low: 'bg-accent-blue/20 text-accent-blue border-accent-blue',
};

const severityDots: Record<string, string> = {
  Critical: 'bg-accent-red',
  High: 'bg-accent-orange',
  Medium: 'bg-accent-yellow',
  Low: 'bg-accent-blue',
};

interface GeoSource {
  ip: string;
  latitude: number;
  longitude: number;
  threat_score: number;
  country: string;
  city: string;
  total_alerts: number;
  categories: string;
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState<AlertStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchIp, setSearchIp] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [resolvingId, setResolvingId] = useState<number | null>(null);
  const [geoSources, setGeoSources] = useState<GeoSource[]>([]);
  const requestId = useRef(0);

  // Wait for the user to stop typing before querying
  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(searchIp.trim()), 300);
    return () => clearTimeout(t);
  }, [searchIp]);

  // Any filter change goes back to the first page
  useEffect(() => {
    setLimit(PAGE_SIZE);
  }, [severityFilter, statusFilter, debouncedSearch]);

  const fetchAlerts = useCallback(async (silent = false) => {
    const id = ++requestId.current;
    if (!silent) setLoading(true);
    try {
      const params = new URLSearchParams({ limit: String(limit), status: statusFilter });
      if (severityFilter !== 'All') params.set('severity', severityFilter);
      if (debouncedSearch) params.set('search', debouncedSearch);
      const [res, statsRes] = await Promise.all([
        fetch(`/api/alerts/?${params.toString()}`),
        fetch('/api/alerts/stats'),
      ]);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: Alert[] = await res.json();
      if (id !== requestId.current) return; // a newer request superseded this one
      setAlerts(data);
      setTotal(parseInt(res.headers.get('X-Total-Count') ?? '', 10) || data.length);
      if (statsRes.ok) setStats(await statsRes.json());
      setError(null);
    } catch (err) {
      if (id !== requestId.current) return;
      // keep showing what we have if a background refresh fails
      if (!silent) setError(err instanceof Error ? err.message : 'Failed to fetch alerts');
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, [limit, statusFilter, severityFilter, debouncedSearch]);

  const fetchGeoSources = async () => {
    try {
      const res = await fetch('/api/geo/sources');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setGeoSources(data);
    } catch (err) {
      console.error('Failed to fetch geo sources:', err);
    }
  };

  useEffect(() => {
    fetchAlerts();
    const interval = setInterval(() => fetchAlerts(true), REFRESH_MS);
    return () => clearInterval(interval);
  }, [fetchAlerts]);

  useEffect(() => {
    fetchGeoSources();
    const interval = setInterval(fetchGeoSources, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleResolve = async (id: number) => {
    setResolvingId(id);
    try {
      const res = await fetch(`/api/alerts/${id}/resolve`, { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, is_resolved: 1 } : a));
      fetchAlerts(true);
    } catch (err) {
      console.error('Failed to resolve alert:', err);
    } finally {
      setResolvingId(null);
    }
  };

  const handleResolveAll = async () => {
    if (!window.confirm(`Mark all ${stats?.active ?? ''} active alerts as resolved?`)) return;
    try {
      const res = await fetch('/api/alerts/resolve-all', { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      fetchAlerts(true);
    } catch (err) {
      console.error('Failed to resolve alerts:', err);
    }
  };

  const filteredAlerts = alerts;

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex flex-wrap gap-4 items-center">
        <select
          value={severityFilter}
          onChange={e => setSeverityFilter(e.target.value)}
          className="bg-card border border-border rounded-lg px-3 py-2 text-sm text-slate-300 focus:outline-none focus:border-accent-blue"
        >
          <option>All</option>
          <option>Critical</option>
          <option>High</option>
          <option>Medium</option>
          <option>Low</option>
        </select>
        <div className="relative flex-1 max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <input
            type="text"
            placeholder="Search by IP..."
            value={searchIp}
            onChange={e => setSearchIp(e.target.value)}
            className="w-full bg-card border border-border rounded-lg pl-10 pr-3 py-2 text-sm text-slate-300 focus:outline-none focus:border-accent-blue"
          />
        </div>
        <select
          value={statusFilter}
          onChange={e => setStatusFilter(e.target.value)}
          className="bg-card border border-border rounded-lg px-3 py-2 text-sm text-slate-300 focus:outline-none focus:border-accent-blue"
        >
          <option value="all">All status</option>
          <option value="active">Active</option>
          <option value="resolved">Resolved</option>
        </select>
        <span className="text-xs text-slate-500">
          showing {filteredAlerts.length.toLocaleString()} of {total.toLocaleString()}
        </span>
        {stats && (
          <span className="text-xs text-slate-500 ml-auto flex items-center gap-4">
            <span title={`Unresolved, last ${stats.active_window_minutes} min`}>
              <span className="text-accent-red font-bold">{stats.active.toLocaleString()}</span> active
            </span>
            <span><span className="text-accent-green font-bold">{stats.resolved.toLocaleString()}</span> resolved</span>
            <span><span className="text-slate-300 font-bold">{stats.total.toLocaleString()}</span> total</span>
            {stats.active > 0 && (
              <button
                onClick={handleResolveAll}
                className="px-3 py-1.5 bg-accent-green/10 border border-accent-green/30 rounded-lg text-accent-green hover:bg-accent-green/20 transition-all"
              >
                Resolve all active
              </button>
            )}
          </span>
        )}
      </div>

      {error ? (
        <div className="flex flex-col items-center justify-center h-64 gap-4">
          <AlertTriangle className="w-12 h-12 text-accent-red" />
          <p className="text-accent-red font-medium">{error}</p>
          <button onClick={() => fetchAlerts()} className="px-4 py-2 bg-accent-blue/10 border border-accent-blue/30 rounded-lg text-accent-blue text-sm hover:bg-accent-blue/20 transition-all">
            Retry
          </button>
        </div>
      ) : loading && alerts.length === 0 ? (
        <div className="flex items-center justify-center h-64">
          <Loader2 className="w-8 h-8 text-accent-blue animate-spin" />
        </div>
      ) : filteredAlerts.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-slate-500">
          <CheckCircle className="w-12 h-12 mb-3 text-accent-green" />
          <p className="font-medium">No alerts match your filters</p>
        </div>
      ) : (
        <div className="space-y-2">
          {filteredAlerts.map(alert => (
            <div key={alert.id} className="bg-card border border-border rounded-xl overflow-hidden">
              <button
                onClick={() => setExpandedId(expandedId === alert.id ? null : alert.id)}
                className="w-full flex items-center gap-4 p-4 hover:bg-slate-800/30 transition-colors text-left"
              >
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${severityDots[alert.severity] || severityDots.Low}`} />
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${severityColors[alert.severity] || severityColors.Low}`}>
                  {alert.severity}
                </span>
                <span className="text-sm text-slate-200 flex-1">{alert.alert_type}</span>
                <span className="text-xs text-slate-500 font-mono">{toDate(alert.timestamp) ? format(toDate(alert.timestamp)!, 'MMM dd, HH:mm:ss') : ''}</span>
                {alert.is_resolved === 1 && (
                  <span className="text-[10px] text-accent-green font-bold px-2 py-0.5 bg-accent-green/10 rounded">RESOLVED</span>
                )}
                {expandedId === alert.id ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
              </button>
              {expandedId === alert.id && (
                <div className="px-4 pb-4 border-t border-border">
                  <div className="mt-3 space-y-2 text-sm text-slate-400">
                    <p>{alert.description || 'No description'}</p>
                    <div className="flex gap-4 text-xs font-mono">
                      {alert.src_ip && <span>SRC: {alert.src_ip}{alert.src_port ? `:${alert.src_port}` : ''}</span>}
                      {alert.dst_ip && <span>DST: {alert.dst_ip}{alert.dst_port ? `:${alert.dst_port}` : ''}</span>}
                      {alert.protocol && <span>PROTO: {alert.protocol}</span>}
                      {alert.rule_triggered && <span>RULE: {alert.rule_triggered}</span>}
                    </div>
                    {alert.is_resolved !== 1 && (
                      <button
                        onClick={e => { e.stopPropagation(); handleResolve(alert.id); }}
                        disabled={resolvingId === alert.id}
                        className="mt-2 flex items-center gap-2 px-3 py-1.5 bg-accent-green/10 border border-accent-green/30 rounded-lg text-accent-green text-xs hover:bg-accent-green/20 transition-all disabled:opacity-50"
                      >
                        {resolvingId === alert.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <CheckCircle className="w-3 h-3" />}
                        Resolve
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}
          {alerts.length < total && (
            <button
              onClick={() => setLimit(l => l + PAGE_SIZE)}
              className="w-full py-3 bg-card border border-border rounded-xl text-sm text-slate-400 hover:text-slate-200 hover:bg-slate-800/30 transition-all"
            >
              Load more ({(total - alerts.length).toLocaleString()} remaining)
            </button>
          )}
        </div>
      )}

      {/* Geographic Sources Section */}
      <div className="bg-card border border-border rounded-2xl overflow-hidden shadow-2xl">
        <div className="p-4 border-b border-border bg-background/50 flex justify-between items-center">
          <h3 className="text-sm font-bold flex items-center gap-2">
            <Globe className="w-4 h-4 text-accent-blue" />
            THREAT SOURCE GEOGRAPHY
          </h3>
          <span className="text-[10px] font-mono text-slate-500">{geoSources.length} SOURCES</span>
        </div>
        <div className="h-[400px] bg-black/40 relative">
          <GeoMap sources={geoSources} />
        </div>
        {geoSources.length > 0 && (
          <div className="border-t border-border overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-slate-500">
                  <th className="text-left p-3 font-mono font-medium">IP</th>
                  <th className="text-left p-3 font-mono font-medium">Country</th>
                  <th className="text-left p-3 font-mono font-medium">City</th>
                  <th className="text-right p-3 font-mono font-medium">Threat Score</th>
                </tr>
              </thead>
              <tbody>
                {geoSources.slice(0, 20).map((src, i) => (
                  <tr key={i} className="border-b border-border/50 hover:bg-slate-800/20 transition-colors">
                    <td className="p-3 font-mono text-accent-blue">{src.ip}</td>
                    <td className="p-3 text-slate-300">{src.country}</td>
                    <td className="p-3 text-slate-300">{src.city}</td>
                    <td className="p-3 text-right font-mono">
                      <span className={src.threat_score >= 60 ? 'text-accent-red' : src.threat_score >= 30 ? 'text-accent-yellow' : 'text-accent-green'}>
                        {src.threat_score.toFixed(1)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
