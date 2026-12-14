"use client";

import React, { useCallback, useEffect, useState } from 'react';
import {
  ComposedChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { Zap, Play, Loader2, AlertTriangle } from 'lucide-react';

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

type Preset = { id: string; label: string; data: string };
type Metrics = {
  total_carbon_gco2: number; total_energy_kwh: number; carbon_savings_pct: number;
  sla_violation_rate_pct: number; avg_wait_time_seconds: number; avg_deferral_count: number;
  compute_cost_usd: number; num_tasks: number; completed_tasks: number;
};
type Point = { t_hours: number; power_w: number; ci: number };
type RunResult = {
  data_note: string;
  config: { num_nodes: number; num_tasks: number; duration_hours: number };
  baseline: Metrics; carbon_aware: Metrics;
  series: { baseline: Point[]; carbon_aware: Point[] };
};

const kg = (g: number) => (g >= 1000 ? `${(g / 1000).toFixed(2)} kg` : `${g.toFixed(0)} g`);

function Stat({ label, base, aware, fmt }: {
  label: string; base: number; aware: number; fmt: (n: number) => string;
}) {
  return (
    <div className="grid grid-cols-3 gap-2 text-sm py-1.5 border-b border-slate-100 last:border-0">
      <span className="text-slate-500">{label}</span>
      <span className="text-right font-medium text-slate-700">{fmt(base)}</span>
      <span className="text-right font-semibold text-slate-900">{fmt(aware)}</span>
    </div>
  );
}

export default function InteractiveSimulator() {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [preset, setPreset] = useState('demo-24h');
  const [policy, setPolicy] = useState<'threshold' | 'forecast_min'>('threshold');
  const [nodeSleep, setNodeSleep] = useState(false);
  const [wakeAware, setWakeAware] = useState(false);
  const [carbonLimit, setCarbonLimit] = useState(200);
  const [maxDeferral, setMaxDeferral] = useState(6);
  const [result, setResult] = useState<RunResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          preset, policy, node_sleep: nodeSleep, wake_aware: wakeAware,
          carbon_limit: policy === 'threshold' ? carbonLimit : null,
          max_deferral_hours: maxDeferral,
        }),
      });
      if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
      setResult(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [preset, policy, nodeSleep, wakeAware, carbonLimit, maxDeferral]);

  useEffect(() => {
    fetch(`${API}/api/presets`).then((r) => r.json()).then(setPresets).catch(() => {});
    // eslint-disable-next-line react-hooks/set-state-in-effect
    run(); // initial load only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const chart = result
    ? result.series.baseline.map((p, i) => ({
        t: Number(p.t_hours.toFixed(2)),
        baseline: Math.round(p.power_w),
        aware: Math.round(result.series.carbon_aware[i]?.power_w ?? 0),
        ci: Math.round(p.ci),
      }))
    : [];

  const b = result?.baseline;
  const a = result?.carbon_aware;

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden mb-8">
      <div className="border-b border-slate-200 bg-slate-50 p-6">
        <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
          <Zap size={20} className="text-blue-600" /> Run the real simulator
        </h2>
        <p className="text-slate-500 text-sm mt-1">
          Each run executes the Python SimPy engine: FCFS baseline vs the selected carbon-aware policy.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 divide-y xl:divide-y-0 xl:divide-x divide-slate-200">
        <div className="p-6 space-y-5 bg-slate-50/50">
          <label className="block text-sm font-medium text-slate-700">
            Scenario
            <select value={preset} onChange={(e) => setPreset(e.target.value)}
              className="mt-1 w-full p-2 rounded-lg border border-slate-300 bg-white text-sm">
              {(presets.length ? presets : [{ id: 'demo-24h', label: '24 h demo', data: '' }]).map((p) => (
                <option key={p.id} value={p.id}>{p.label}</option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Carbon-aware policy
            <select value={policy} onChange={(e) => setPolicy(e.target.value as 'threshold' | 'forecast_min')}
              className="mt-1 w-full p-2 rounded-lg border border-slate-300 bg-white text-sm">
              <option value="threshold">Threshold (defer above a limit)</option>
              <option value="forecast_min">ForecastMin (wait for forecast low)</option>
            </select>
          </label>
          {policy === 'threshold' && (
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="font-medium text-slate-700">Carbon limit</span>
                <span className="text-slate-500">{carbonLimit} gCO₂e/kWh</span>
              </div>
              <input type="range" min={50} max={400} step={10} value={carbonLimit}
                onChange={(e) => setCarbonLimit(Number(e.target.value))} className="w-full accent-green-600" />
            </div>
          )}
          <div>
            <div className="flex justify-between text-sm mb-1">
              <span className="font-medium text-slate-700">Max deferral</span>
              <span className="text-slate-500">{maxDeferral} h</span>
            </div>
            <input type="range" min={1} max={24} step={1} value={maxDeferral}
              onChange={(e) => setMaxDeferral(Number(e.target.value))} className="w-full accent-blue-600" />
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={nodeSleep} onChange={(e) => setNodeSleep(e.target.checked)} />
            Node sleep (idle nodes power down)
          </label>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={wakeAware} onChange={(e) => setWakeAware(e.target.checked)} />
            Wake-aware scheduling
          </label>
          <button onClick={run} disabled={loading}
            className="w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-medium rounded-lg py-2.5">
            {loading ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
            {loading ? 'Running…' : 'Run simulation'}
          </button>
        </div>

        <div className="xl:col-span-3 p-6">
          {error && (
            <div className="flex gap-3 p-4 mb-4 rounded-lg border border-red-200 bg-red-50 text-sm text-red-800">
              <AlertTriangle size={18} className="shrink-0" />
              <div>
                <p className="font-semibold">Could not reach the simulator API.</p>
                <p className="mt-1 font-mono text-xs break-all">{error}</p>
                <p className="mt-1">Start it with: <code>uv run uvicorn carbon_aware_scheduling.api.main:app --port 8000</code></p>
              </div>
            </div>
          )}

          {result && b && a && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs uppercase text-slate-500 font-semibold">Carbon vs FCFS</p>
                  <p className={`text-2xl font-bold ${a.carbon_savings_pct > 0 ? 'text-green-600' : 'text-slate-800'}`}>
                    {a.carbon_savings_pct.toFixed(1)}%
                  </p>
                  <p className="text-xs text-slate-500">saved</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs uppercase text-slate-500 font-semibold">SLA violations</p>
                  <p className={`text-2xl font-bold ${a.sla_violation_rate_pct > 0 ? 'text-orange-600' : 'text-slate-800'}`}>
                    {a.sla_violation_rate_pct.toFixed(1)}%
                  </p>
                  <p className="text-xs text-slate-500">FCFS: {b.sla_violation_rate_pct.toFixed(1)}%</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs uppercase text-slate-500 font-semibold">Avg wait</p>
                  <p className="text-2xl font-bold text-slate-800">{(a.avg_wait_time_seconds / 60).toFixed(0)} min</p>
                  <p className="text-xs text-slate-500">FCFS: {(b.avg_wait_time_seconds / 60).toFixed(0)} min</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs uppercase text-slate-500 font-semibold">Setup</p>
                  <p className="text-sm font-semibold text-slate-800">
                    {result.config.num_nodes} nodes · {result.config.num_tasks} jobs
                  </p>
                  <p className="text-xs text-slate-500">{result.config.duration_hours} h simulated</p>
                </div>
              </div>

              <div className="h-[340px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chart} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                    <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} unit=" h"
                      stroke="#64748b" fontSize={12} tickLine={false} />
                    <YAxis yAxisId="p" stroke="#64748b" fontSize={12} tickLine={false} unit=" W" />
                    <YAxis yAxisId="c" orientation="right" stroke="#16a34a" fontSize={12} tickLine={false} />
                    <Tooltip />
                    <Legend verticalAlign="top" height={32} iconType="circle" />
                    <Line yAxisId="p" dataKey="baseline" name="FCFS power (W)" stroke="#94a3b8" dot={false} strokeWidth={2} />
                    <Line yAxisId="p" dataKey="aware" name="Carbon-aware power (W)" stroke="#2563eb" dot={false} strokeWidth={2} />
                    <Line yAxisId="c" dataKey="ci" name="Grid carbon (gCO₂e/kWh)" stroke="#16a34a" dot={false} strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>

              <div className="mt-6 rounded-lg border border-slate-200 p-4">
                <div className="grid grid-cols-3 gap-2 text-xs uppercase font-semibold text-slate-500 pb-1 border-b border-slate-200">
                  <span>Metric</span><span className="text-right">FCFS</span><span className="text-right">Carbon-aware</span>
                </div>
                <Stat label="Total carbon" base={b.total_carbon_gco2} aware={a.total_carbon_gco2} fmt={kg} />
                <Stat label="Energy (kWh)" base={b.total_energy_kwh} aware={a.total_energy_kwh} fmt={(n) => n.toFixed(2)} />
                <Stat label="Avg deferrals / job" base={b.avg_deferral_count} aware={a.avg_deferral_count} fmt={(n) => n.toFixed(2)} />
                <Stat label="Energy cost (USD)" base={b.compute_cost_usd} aware={a.compute_cost_usd} fmt={(n) => `$${n.toFixed(2)}`} />
              </div>
              <p className="mt-3 text-xs text-slate-500">{result.data_note} Deadlines are synthetic; power and sleep parameters are assumptions.</p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
