"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { Leaf, ArrowRight, FlaskConical, Server, BarChart3 } from "lucide-react";

import Reveal from "@/components/Reveal";
import type { GlobeHandle } from "@/components/Globe";

const Globe = dynamic(() => import("@/components/Globe"), { ssr: false });
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface Region {
  zone: string;
  label: string;
  lat: number;
  lng: number;
  mean: number;
  min: number;
  max: number;
  series_6h: number[];
}
interface SpatialRow {
  label: string;
  total_gco2: number;
  dynamic_gco2: number;
  saving_vs_home_pct: number;
  sla_violation_pct: number;
}
interface Findings {
  demo_24h: {
    threshold_saving_pct: number;
    idle_share_pct: number;
    node_sleep_saving_pct: number;
    node_sleep_plus_threshold_saving_pct: number;
  };
  gb_2week: { node_sleep_saving_pct: number } | null;
  spatial: SpatialRow[] | null;
}

function Spark({ values, max }: { values: number[]; max: number }) {
  const w = 160;
  const h = 36;
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * w},${h - (v / max) * h}`)
    .join(" ");
  return (
    <svg width={w} height={h} className="overflow-visible">
      <polyline points={pts} fill="none" stroke="#4ade80" strokeWidth={1.5} />
    </svg>
  );
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="border-l-2 border-green-400 pl-4">
      <div className="text-3xl font-bold text-white">{value}</div>
      <div className="text-sm text-slate-400 mt-1">{label}</div>
    </div>
  );
}

export default function Landing() {
  const [regions, setRegions] = useState<Region[] | null>(null);
  const [findings, setFindings] = useState<Findings | null>(null);
  const [error, setError] = useState(false);
  const globeRef = useRef<GlobeHandle>(null);

  useEffect(() => {
    fetch(`${API}/api/regions`)
      .then((r) => r.json())
      .then((d) => setRegions(d.regions))
      .catch(() => setError(true));
    fetch(`${API}/api/findings`)
      .then((r) => r.json())
      .then(setFindings)
      .catch(() => setError(true));
  }, []);

  const f = findings?.demo_24h;
  const sp = findings?.spatial;
  const best = sp?.[sp.length - 1];
  const gmax = regions ? Math.max(...regions.flatMap((r) => r.series_6h)) : 1;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-200 font-sans">
      <header className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
        <div className="flex items-center gap-2 font-bold text-white">
          <span className="bg-green-500 p-1.5 rounded-lg">
            <Leaf size={18} className="text-slate-900" />
          </span>
          EcoScheduler
        </div>
        <Link href="/simulator" className="text-sm text-slate-300 hover:text-white">
          Simulator →
        </Link>
      </header>

      <section className="max-w-6xl mx-auto px-6 py-12 grid md:grid-cols-2 gap-10 items-center">
        <div>
          <h1 className="text-4xl md:text-5xl font-bold text-white leading-tight">
            Where does your cloud&apos;s carbon actually come from?
          </h1>
          <p className="mt-5 text-lg text-slate-400">
            A simulator that measures it. Replay a workload against real grid carbon data and see
            which lever moves the number: when jobs run, where they run, or whether idle servers
            are powered down.
          </p>
          <div className="mt-8 flex gap-3">
            <Link
              href="/simulator"
              className="inline-flex items-center gap-2 bg-green-500 hover:bg-green-400 text-slate-900 font-semibold px-5 py-3 rounded-lg"
            >
              Launch the simulator <ArrowRight size={18} />
            </Link>
            <a
              href="https://github.com/AdharshJolly/Carbon-Aware-Cloud-Scheduling"
              className="px-5 py-3 rounded-lg border border-slate-700 hover:border-slate-500"
            >
              GitHub
            </a>
          </div>
        </div>
        <div className="flex flex-col items-center">
          {regions ? (
            <Globe ref={globeRef} regions={regions} />
          ) : (
            <div className="w-full max-w-[520px] aspect-square rounded-full bg-slate-900 animate-pulse" />
          )}
          <p className="text-xs text-slate-500 mt-2 text-center">
            Drag to rotate. Markers: measured mean grid carbon intensity, 1-14 Nov 2026 (greener =
            cleaner). Arcs: the spatial-routing demo sends work from GB to FR and DK1.
          </p>
        </div>
      </section>

      {error && (
        <div className="max-w-6xl mx-auto px-6 text-amber-400 text-sm">
          The API is not reachable at {API}. Start it with{" "}
          <code>uv run uvicorn carbon_aware_scheduling.api.main:app --port 8000</code>.
        </div>
      )}

      <Reveal>
      <section className="max-w-6xl mx-auto px-6 py-10">
        <h2 className="text-sm uppercase tracking-widest text-slate-500 mb-6">
          What the engine measured (computed live)
        </h2>
        {f ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-8">
            <Stat value={`${f.idle_share_pct}%`} label="of carbon is idle servers (24 h demo)" />
            <Stat value={`${f.node_sleep_saving_pct}%`} label="saved by powering idle nodes down" />
            <Stat value={`${f.threshold_saving_pct}%`} label="saved by delaying jobs for cleaner hours" />
            <Stat
              value={best ? `${best.saving_vs_home_pct}%` : "n/a"}
              label="saved by routing to the cleanest grid (2 weeks, real data)"
            />
          </div>
        ) : (
          <div className="h-20 rounded bg-slate-900 animate-pulse" />
        )}
        <p className="text-xs text-slate-500 mt-4">
          Workloads are synthetic; grid data is real. Sleep power and wake time are assumptions.
          The first load runs several simulations and can take a few seconds.
        </p>
      </section>
      </Reveal>

      {regions && (
        <Reveal>
      <section className="max-w-6xl mx-auto px-6 py-10">
          <h2 className="text-sm uppercase tracking-widest text-slate-500 mb-6">
            Real grid carbon intensity, gCO2e/kWh
          </h2>
          <div className="grid sm:grid-cols-3 gap-6">
            {regions.map((r) => (
              <button
                key={r.zone}
                onClick={() => {
                  globeRef.current?.focus(r.zone);
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
                className="text-left bg-slate-900 rounded-lg p-4 border border-slate-800 hover:border-green-400 transition-colors"
              >
                <div className="font-semibold text-white">{r.label}</div>
                <div className="text-sm text-slate-400">
                  mean {r.mean} · range {r.min}-{r.max}
                </div>
                <div className="mt-3">
                  <Spark values={r.series_6h} max={gmax} />
                </div>
                <div className="text-xs text-slate-500 mt-2">Click to show on the globe</div>
              </button>
            ))}
          </div>
        </section>
        </Reveal>
      )}

      <Reveal>
      <section className="max-w-6xl mx-auto px-6 py-10">
        <h2 className="text-sm uppercase tracking-widest text-slate-500 mb-6">Guided demos</h2>
        <div className="grid md:grid-cols-2 gap-6">
          <div className="bg-slate-900 rounded-lg p-5 border border-slate-800">
            <h3 className="font-semibold text-white">1. Deferral: wait for a cleaner hour</h3>
            <p className="text-sm text-slate-400 mt-2">
              Delay flexible jobs to low-carbon hours. On the 24 h demo this saves{" "}
              {f ? `${f.threshold_saving_pct}%` : "..."} because GB intensity barely moves within a
              few hours.
            </p>
          </div>
          <div className="bg-slate-900 rounded-lg p-5 border border-slate-800">
            <h3 className="font-semibold text-white">2. Node sleep: stop paying for idle</h3>
            <p className="text-sm text-slate-400 mt-2">
              Sleeping idle nodes saves {f ? `${f.node_sleep_saving_pct}%` : "..."} on the demo and{" "}
              {findings?.gb_2week ? `${findings.gb_2week.node_sleep_saving_pct}%` : "..."} on two
              real weeks of GB data.
            </p>
          </div>
          <div className="bg-slate-900 rounded-lg p-5 border border-slate-800">
            <h3 className="font-semibold text-white">3. Spatial routing: run where the grid is clean</h3>
            {sp ? (
              <table className="text-sm mt-3 w-full">
                <tbody>
                  {sp.map((r) => (
                    <tr key={r.label} className="border-t border-slate-800">
                      <td className="py-1 pr-2 text-slate-300">{r.label}</td>
                      <td className="py-1 text-right text-slate-400">
                        {r.total_gco2.toLocaleString()} g
                      </td>
                      <td className="py-1 text-right text-white">{r.saving_vs_home_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-slate-500 mt-2">Loading...</p>
            )}
            <p className="text-xs text-slate-500 mt-2">
              Extra regions add idle nodes, so naive multi-region placement is worse than staying
              home.
            </p>
          </div>
          <div className="bg-slate-900 rounded-lg p-5 border border-slate-800">
            <h3 className="font-semibold text-white">4. Why an early 18% claim was wrong</h3>
            <p className="text-sm text-slate-400 mt-2">
              An early version charged each task its whole node&apos;s power and ignored idle nodes,
              producing a fake 18% saving. With exact accounting the same run saves{" "}
              {f ? `${f.threshold_saving_pct}%` : "..."}. The platform now integrates energy between
              events and a regression test pins it.
            </p>
          </div>
        </div>
      </section>
      </Reveal>

      <Reveal>
      <section className="max-w-6xl mx-auto px-6 py-10">
        <h2 className="text-sm uppercase tracking-widest text-slate-500 mb-6">Who it is for</h2>
        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              icon: FlaskConical,
              t: "Researchers and students",
              d: "SimPy engine, hand-verified accounting, an offline optimal bound and YAML-driven reproducible runs.",
            },
            {
              icon: Server,
              t: "Platform and FinOps engineers",
              d: "Advisor mode replays a usage CSV and reports what carbon-aware timing would save. A Kubernetes gate holds flexible Jobs for cleaner hours.",
            },
            {
              icon: BarChart3,
              t: "Sustainability teams",
              d: "See which lever matters for your footprint before committing engineering time. Every figure here comes from the engine, with assumptions stated.",
            },
          ].map(({ icon: Icon, t, d }) => (
            <div key={t} className="bg-slate-900 rounded-lg p-5 border border-slate-800">
              <Icon className="text-green-400" size={22} />
              <h3 className="font-semibold text-white mt-3">{t}</h3>
              <p className="text-sm text-slate-400 mt-2">{d}</p>
            </div>
          ))}
        </div>
      </section>
      </Reveal>

      <footer className="max-w-6xl mx-auto px-6 py-10 text-xs text-slate-500">
        MIT licensed. Grid data: NESO, RTE eco2mix, Energinet; methodologies differ by source.
      </footer>
    </main>
  );
}
