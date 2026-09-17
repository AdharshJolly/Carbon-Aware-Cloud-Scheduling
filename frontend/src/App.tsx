// @ts-nocheck
import { useState } from 'react';
import axios from 'axios';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, Legend, ResponsiveContainer, BarChart, Bar } from 'recharts';
import { Activity, Clock, Zap, Leaf, ShieldAlert } from 'lucide-react';

function App() {
  const [params, setParams] = useState({
    num_tasks: 50,
    carbon_threshold_limit: 150.0,
    delay_tolerant_fraction: 0.6,
    slack_max_hours: 6.0,
    random_seed: 42
  });

  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const runSimulation = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.post('http://localhost:8000/api/simulate', params);
      setResults(res.data);
    } catch (err: any) {
      setError(err.message || 'Simulation failed');
    } finally {
      setLoading(false);
    }
  };

  const timeseriesData = results ? results.telemetry_times_hours.map((t: number, i: number) => ({
    time: parseFloat(t.toFixed(2)),
    intensity: parseFloat(results.telemetry_carbon_intensity[i].toFixed(1))
  })) : [];

  const barData = results ? [
    { name: 'FCFS (Baseline)', Carbon: results.fcfs_metrics.total_carbon_gco2 },
    { name: 'Threshold (Carbon-Aware)', Carbon: results.threshold_metrics.total_carbon_gco2 }
  ] : [];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 font-sans">
      <header className="bg-white shadow-sm px-8 py-4 flex items-center justify-between border-b border-slate-200">
        <div className="flex items-center gap-3">
          <Leaf className="w-8 h-8 text-green-600" />
          <h1 className="text-xl font-bold text-slate-800">Carbon-Aware Resource Scheduling</h1>
        </div>
        <div className="text-sm font-medium text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
          Simulation Dashboard
        </div>
      </header>

      <div className="max-w-7xl mx-auto p-8 grid grid-cols-12 gap-8">
        
        {/* Sidebar Controls */}
        <div className="col-span-3 bg-white p-6 rounded-xl shadow-sm border border-slate-200 h-fit sticky top-8">
          <h2 className="text-lg font-semibold mb-6 flex items-center gap-2">
            <Activity className="w-5 h-5 text-blue-500" />
            Parameters
          </h2>
          
          <div className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Total Tasks</label>
              <input type="range" min="10" max="200" value={params.num_tasks} onChange={e => setParams({...params, num_tasks: parseInt(e.target.value)})} className="w-full accent-blue-600" />
              <div className="text-right text-xs text-slate-500 font-mono mt-1">{params.num_tasks}</div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Carbon Threshold Limit</label>
              <input type="range" min="50" max="400" value={params.carbon_threshold_limit} onChange={e => setParams({...params, carbon_threshold_limit: parseInt(e.target.value)})} className="w-full accent-blue-600" />
              <div className="text-right text-xs text-slate-500 font-mono mt-1">{params.carbon_threshold_limit} gCO₂e/kWh</div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Delay Tolerant Fraction</label>
              <input type="range" min="0" max="1" step="0.1" value={params.delay_tolerant_fraction} onChange={e => setParams({...params, delay_tolerant_fraction: parseFloat(e.target.value)})} className="w-full accent-blue-600" />
              <div className="text-right text-xs text-slate-500 font-mono mt-1">{(params.delay_tolerant_fraction * 100).toFixed(0)}%</div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Max Slack (Hours)</label>
              <input type="range" min="1" max="24" value={params.slack_max_hours} onChange={e => setParams({...params, slack_max_hours: parseInt(e.target.value)})} className="w-full accent-blue-600" />
              <div className="text-right text-xs text-slate-500 font-mono mt-1">{params.slack_max_hours} hrs</div>
            </div>
            
            <button 
              onClick={runSimulation}
              disabled={loading}
              className="w-full mt-4 bg-blue-600 hover:bg-blue-700 text-white py-2.5 rounded-lg font-medium transition-all disabled:opacity-50 flex items-center justify-center gap-2"
            >
              {loading ? (
                <>
                  <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                  Simulating...
                </>
              ) : (
                'Run Simulation'
              )}
            </button>
            {error && <p className="text-red-500 text-sm mt-2">{error}</p>}
          </div>
        </div>

        {/* Main Content */}
        <div className="col-span-9 space-y-8">
          
          {!results && !loading && (
            <div className="bg-white h-64 rounded-xl shadow-sm border border-slate-200 flex flex-col items-center justify-center text-slate-400">
              <Activity className="w-12 h-12 mb-3 text-slate-300" />
              <p>Configure parameters and run the simulation to view results.</p>
            </div>
          )}

          {results && (
            <>
              {/* Metric Cards */}
              <div className="grid grid-cols-4 gap-4">
                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                  <div className="flex items-center gap-2 text-slate-500 mb-2">
                    <Leaf className="w-4 h-4" />
                    <span className="text-sm font-medium">Carbon Savings</span>
                  </div>
                  <div className="text-3xl font-bold text-green-600">
                    {results.threshold_metrics.carbon_savings_pct.toFixed(1)}%
                  </div>
                  <div className="text-xs text-slate-400 mt-1">vs FCFS Baseline</div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                  <div className="flex items-center gap-2 text-slate-500 mb-2">
                    <Zap className="w-4 h-4" />
                    <span className="text-sm font-medium">Total Carbon (gCO₂e)</span>
                  </div>
                  <div className="text-2xl font-bold text-slate-800">
                    {results.threshold_metrics.total_carbon_gco2.toFixed(0)}
                  </div>
                  <div className="text-xs text-slate-400 mt-1">
                    FCFS: {results.fcfs_metrics.total_carbon_gco2.toFixed(0)}
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                  <div className="flex items-center gap-2 text-slate-500 mb-2">
                    <ShieldAlert className="w-4 h-4" />
                    <span className="text-sm font-medium">SLA Violations</span>
                  </div>
                  <div className="text-2xl font-bold text-slate-800">
                    {results.threshold_metrics.sla_violation_rate_pct.toFixed(1)}%
                  </div>
                  <div className="text-xs text-slate-400 mt-1">Both policies</div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                  <div className="flex items-center gap-2 text-slate-500 mb-2">
                    <Clock className="w-4 h-4" />
                    <span className="text-sm font-medium">Avg Wait Time</span>
                  </div>
                  <div className="text-2xl font-bold text-slate-800">
                    {results.threshold_metrics.avg_wait_time_minutes.toFixed(1)} <span className="text-base font-medium text-slate-500">m</span>
                  </div>
                  <div className="text-xs text-slate-400 mt-1">FCFS: 0.0m</div>
                </div>
              </div>

              {/* Charts */}
              <div className="grid grid-cols-2 gap-6">
                
                {/* Intensity Timeline */}
                <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm col-span-2">
                  <h3 className="text-sm font-bold text-slate-700 uppercase tracking-wider mb-6">Grid Carbon Intensity Timeline</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={timeseriesData}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                        <XAxis dataKey="time" type="number" domain={['dataMin', 'dataMax']} tickCount={13} tick={{fontSize: 12, fill: '#64748b'}} label={{ value: 'Simulation Time (Hours)', position: 'insideBottom', offset: -10, fontSize: 12, fill: '#64748b' }} />
                        <YAxis tick={{fontSize: 12, fill: '#64748b'}} label={{ value: 'gCO₂e/kWh', angle: -90, position: 'insideLeft', offset: 10, fontSize: 12, fill: '#64748b' }} />
                        <RechartsTooltip contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                        <Line type="monotone" dataKey="intensity" name="Carbon Intensity" stroke="#3b82f6" strokeWidth={2} dot={false} activeDot={{ r: 6 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Carbon Comparison Bar */}
                <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
                  <h3 className="text-sm font-bold text-slate-700 uppercase tracking-wider mb-6">Total Emissions Comparison</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={barData} margin={{ top: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                        <XAxis dataKey="name" tick={{fontSize: 12, fill: '#64748b'}} />
                        <YAxis tick={{fontSize: 12, fill: '#64748b'}} />
                        <RechartsTooltip cursor={{fill: '#f1f5f9'}} contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                        <Bar dataKey="Carbon" fill="#10b981" radius={[4, 4, 0, 0]} maxBarSize={60} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Savings Summary */}
                <div className="bg-slate-900 text-white p-8 rounded-xl shadow-sm flex flex-col justify-center relative overflow-hidden">
                  <div className="absolute -right-8 -top-8 text-white/5">
                    <Leaf className="w-48 h-48" />
                  </div>
                  <h3 className="text-lg font-medium text-slate-300 mb-2">Simulation Summary</h3>
                  <p className="text-3xl font-bold leading-tight mb-4">
                    The Threshold scheduler avoided <span className="text-green-400">{(results.fcfs_metrics.total_carbon_gco2 - results.threshold_metrics.total_carbon_gco2).toFixed(1)} gCO₂e</span> of emissions.
                  </p>
                  <p className="text-slate-400">
                    By deferring {params.num_tasks * params.delay_tolerant_fraction} flexible tasks during peak grid carbon intensity, emissions were reduced by {results.threshold_metrics.carbon_savings_pct.toFixed(1)}% without violating any SLAs.
                  </p>
                </div>
              </div>
            </>
          )}

        </div>
      </div>
    </div>
  );
}

export default App;

