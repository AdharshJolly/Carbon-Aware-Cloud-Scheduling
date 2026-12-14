"use client";

import React, { useEffect, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, ComposedChart, Line, PieChart, Pie, Cell } from 'recharts';
import { Leaf, ShieldAlert, Clock, Zap, Activity, ListOrdered, PieChart as PieIcon } from 'lucide-react';

const PIE_COLORS = ['#3b82f6', '#f59e0b', '#ef4444']; // Blue, Amber, Red

export default function Dashboard() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('/api/data')
      .then(res => res.json())
      .then(json => {
        setData(json);
        setLoading(false);
      })
      .catch(err => {
        console.error(err);
        setLoading(false);
      });
  }, []);

  if (loading) {
    return <div className="flex items-center justify-center min-h-screen text-slate-400">Loading Telemetry...</div>;
  }

  if (!data || data.error) {
    return <div className="flex items-center justify-center min-h-screen text-red-400">Error loading data. Run the simulation first.</div>;
  }

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 font-sans">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-slate-800">Carbon-Aware Scheduling Engine</h1>
          <p className="text-slate-500 mt-1">Real-time simulation telemetry and SLA monitoring</p>
        </div>
        {data.mockData && (
          <span className="px-3 py-1 bg-amber-100 text-amber-700 rounded-full text-sm font-medium">
            Demo Mode (Live data not found)
          </span>
        )}
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-green-100 text-green-600 rounded-lg"><Leaf size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">Carbon Savings</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[0]?.value || '0%'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-blue-100 text-blue-600 rounded-lg"><ShieldAlert size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">SLA Violations</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[1]?.value || '0%'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-indigo-100 text-indigo-600 rounded-lg"><Clock size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">Jobs Deferred</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[2]?.value || '0'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-orange-100 text-orange-600 rounded-lg"><Zap size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">Force-Runs</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[3]?.value || '0'}</p>
          </div>
        </div>
      </div>

      {/* Main Chart */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-800 mb-6 flex items-center gap-2">
          <Activity size={20} className="text-slate-500" /> Carbon Intensity vs. Datacenter Power
        </h2>
        <div className="h-[400px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data.timeseries} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="colorPowerHist" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.6}/>
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0}/>
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="hours" type="number" domain={[0, 'dataMax']} tickFormatter={(h: number) => `${Math.round(h)} h`} stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              <YAxis yAxisId="left" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              <YAxis yAxisId="right" orientation="right" stroke="#16a34a" fontSize={12} tickLine={false} axisLine={false} />
              <Tooltip labelFormatter={(h) => `${Number(h).toFixed(1)} h`} contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }} />
              <Legend verticalAlign="top" height={36} iconType="circle" />
              
              <Area yAxisId="left" type="stepAfter" dataKey="power" name="Server Power Draw (W)" fill="url(#colorPowerHist)" stroke="#2563eb" strokeWidth={3} activeDot={{ r: 6, fill: '#2563eb', stroke: '#fff', strokeWidth: 2 }} />
              <Line yAxisId="right" type="monotone" dataKey="intensity" name="Grid Carbon (gCO2e/kWh)" stroke="#16a34a" strokeWidth={4} dot={false} activeDot={{ r: 6, fill: '#16a34a', stroke: '#fff', strokeWidth: 2 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Secondary Content: Two Columns */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left Column: Pie Chart */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm col-span-1">
          <h2 className="text-xl font-semibold text-slate-800 mb-4 flex items-center gap-2">
            <PieIcon size={20} className="text-slate-500" /> Job Distribution
          </h2>
          <div className="h-[250px] w-full flex justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.pieData} cx="50%" cy="50%" innerRadius={60} outerRadius={80} paddingAngle={5} dataKey="value">
                  {data.pieData?.map((entry: any, index: number) => (
                    <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: '8px', border: 'none' }} />
                <Legend verticalAlign="bottom" height={36} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Right Column: Execution Table */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm col-span-2">
          <h2 className="text-xl font-semibold text-slate-800 mb-4 flex items-center gap-2">
            <ListOrdered size={20} className="text-slate-500" /> Recent Task Decisions
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-sm text-slate-500">
                  <th className="pb-3 font-medium">Task ID</th>
                  <th className="pb-3 font-medium">vCPU</th>
                  <th className="pb-3 font-medium">Memory</th>
                  <th className="pb-3 font-medium">Wait Time (s)</th>
                  <th className="pb-3 font-medium">Scheduler Action</th>
                </tr>
              </thead>
              <tbody className="text-sm text-slate-700">
                {data.jobs?.map((job: any, i: number) => (
                  <tr key={i} className="border-b border-slate-100 last:border-0 hover:bg-slate-50">
                    <td className="py-3 font-medium">{job.task_id}</td>
                    <td className="py-3">{job.cpu} cores</td>
                    <td className="py-3">{job.mem} GB</td>
                    <td className="py-3">{job.wait_time}</td>
                    <td className="py-3">
                      <span className={`px-2 py-1 rounded-full text-xs font-semibold
                        ${job.status === 'FORCE_RUN' ? 'bg-red-100 text-red-700' : 
                          job.status === 'DEFERRED' ? 'bg-amber-100 text-amber-700' : 
                          'bg-green-100 text-green-700'}`}>
                        {job.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

      </div>
    </div>
  );
}
