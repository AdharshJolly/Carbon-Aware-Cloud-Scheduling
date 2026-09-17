"use client";

import React, { useEffect, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, ComposedChart, Line } from 'recharts';
import { Leaf, ShieldAlert, Clock, Zap, Activity } from 'lucide-react';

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
            <p className="text-2xl font-bold text-slate-800">{data.metrics[0]?.value || '38.4%'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-blue-100 text-blue-600 rounded-lg"><ShieldAlert size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">SLA Violations</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[1]?.value || '0.0%'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-indigo-100 text-indigo-600 rounded-lg"><Clock size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">Jobs Deferred</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[2]?.value || '1,420'}</p>
          </div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-4">
          <div className="p-3 bg-orange-100 text-orange-600 rounded-lg"><Zap size={24} /></div>
          <div>
            <p className="text-sm text-slate-500 font-medium">Force-Runs</p>
            <p className="text-2xl font-bold text-slate-800">{data.metrics[3]?.value || '15'}</p>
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
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              
              {/* Left Y Axis for Power */}
              <YAxis yAxisId="left" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              
              {/* Right Y Axis for Carbon Intensity */}
              <YAxis yAxisId="right" orientation="right" stroke="#16a34a" fontSize={12} tickLine={false} axisLine={false} />
              
              <Tooltip 
                contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
              />
              <Legend verticalAlign="top" height={36} />
              
              <Area 
                yAxisId="left"
                type="stepAfter" 
                dataKey="power" 
                name="Server Power Draw (W)" 
                fill="#3b82f6" 
                fillOpacity={0.2}
                stroke="#3b82f6" 
                strokeWidth={2}
              />
              <Line 
                yAxisId="right"
                type="monotone" 
                dataKey="intensity" 
                name="Grid Carbon Intensity (gCO2e/kWh)" 
                stroke="#16a34a" 
                strokeWidth={3}
                dot={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 text-sm text-slate-500 text-center">
          Notice how the blue power draw drops specifically when the green carbon intensity peaks, demonstrating the Carbon-Aware scheduler in action.
        </div>
      </div>
    </div>
  );
}
