"use client";

import React, { useState, useMemo } from 'react';
import { ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { Settings, Leaf, Zap, Globe, Cpu, Activity, DollarSign } from 'lucide-react';

// 1. Spatial Grid Profiles
const GRIDS = {
  GB: { 
    name: 'Great Britain (NESO)', 
    curve: [150, 140, 130, 120, 130, 160, 220, 280, 260, 220, 180, 150, 120, 110, 130, 160, 210, 280, 340, 360, 320, 260, 200, 160],
    desc: 'Mixed grid. Morning and evening fossil fuel peaks.'
  },
  CA: { 
    name: 'California (CAISO)', 
    curve: [220, 210, 200, 200, 210, 240, 250, 150, 50, 20, 10, 5, 0, 0, 10, 40, 120, 280, 400, 420, 380, 320, 280, 240],
    desc: 'The "Duck Curve". Massive solar overproduction at noon.'
  },
  FR: { 
    name: 'France (Nuclear)', 
    curve: [60, 58, 55, 55, 58, 65, 75, 80, 85, 80, 75, 70, 65, 60, 65, 70, 85, 90, 85, 75, 70, 65, 60, 60],
    desc: 'Nuclear baseload. Consistently flat and green.'
  }
};

// 2. Workload Traffic Profiles (Demand)
const WORKLOADS = {
  FLAT: { 
    name: 'Background Services', 
    curve: Array(24).fill(100), 
    desc: 'Constant, flat arrival of jobs (100/hr).' 
  },
  WEB: { 
    name: 'E-commerce Traffic', 
    curve: [30, 20, 10, 10, 20, 50, 90, 120, 140, 150, 140, 130, 120, 130, 140, 150, 170, 160, 130, 90, 70, 50, 40, 30], 
    desc: 'Human-driven traffic. Peaks during daytime and evening.' 
  },
  AI_BURST: { 
    name: 'AI Training Burst', 
    curve: [0, 0, 0, 0, 0, 0, 0, 0, 1200, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], 
    desc: 'Massive batch job submitted by researchers at 8:00 AM.' 
  }
};

export default function InteractiveSimulator() {
  const [strategy, setStrategy] = useState<'FCFS' | 'STATIC_THRESHOLD' | 'ADAPTIVE'>('STATIC_THRESHOLD');
  const [gridRegion, setGridRegion] = useState<'GB' | 'CA' | 'FR'>('CA');
  const [workload, setWorkload] = useState<'FLAT' | 'WEB' | 'AI_BURST'>('WEB');
  
  const [threshold, setThreshold] = useState<number>(150);
  const [flexibility, setFlexibility] = useState<number>(4);

  // Run the lightweight JS simulation
  const simulationData = useMemo(() => {
    let baselineCarbon = 0;
    let actualCarbon = 0;
    
    // Financial Cost Proxy (Energy prices are heavily correlated with carbon intensity, peaking during dirty hours)
    let baselineCost = 0;
    let actualCost = 0;

    let forceRuns = 0;
    let deferredQueue: { amount: number, waitTime: number }[] = [];
    
    const results = [];
    const activeCurve = GRIDS[gridRegion].curve;
    const activeWorkload = WORKLOADS[workload].curve;
    const dailyAverage = activeCurve.reduce((a, b) => a + b, 0) / 24;

    for (let hour = 0; hour < 24; hour++) {
      const currentIntensity = activeCurve[hour];
      // Price proxy: Base 5 cents + 0.1 cents per gram of carbon
      const currentPricePerKwh = 5 + (currentIntensity * 0.1); 
      
      const incomingJobs = activeWorkload[hour];
      
      // Calculate Baseline (FCFS) stats
      baselineCarbon += (incomingJobs * currentIntensity);
      baselineCost += (incomingJobs * currentPricePerKwh);
      
      let jobsRunThisHour = 0;
      let activeThreshold = strategy === 'ADAPTIVE' ? dailyAverage * 0.85 : threshold; 

      if (strategy === 'FCFS') {
        jobsRunThisHour = incomingJobs + deferredQueue.reduce((acc, q) => acc + q.amount, 0);
        deferredQueue = []; 
      } else {
        deferredQueue.forEach(q => q.waitTime++);
        
        const expiringJobs = deferredQueue.filter(q => q.waitTime >= flexibility);
        const safeQueue = deferredQueue.filter(q => q.waitTime < flexibility);
        
        let forceRunAmount = expiringJobs.reduce((acc, q) => acc + q.amount, 0);
        if (forceRunAmount > 0) forceRuns += forceRunAmount;

        if (currentIntensity > activeThreshold) {
          deferredQueue = [...safeQueue, { amount: incomingJobs, waitTime: 0 }];
          jobsRunThisHour = forceRunAmount;
        } else {
          jobsRunThisHour = incomingJobs + safeQueue.reduce((acc, q) => acc + q.amount, 0) + forceRunAmount;
          deferredQueue = [];
        }
      }

      actualCarbon += (jobsRunThisHour * currentIntensity);
      actualCost += (jobsRunThisHour * currentPricePerKwh);

      results.push({
        time: `${hour}:00`,
        intensity: currentIntensity,
        powerDraw: jobsRunThisHour,
        queueSize: deferredQueue.reduce((acc, q) => acc + q.amount, 0),
        thresholdLine: strategy === 'FCFS' ? null : (strategy === 'ADAPTIVE' ? activeThreshold : threshold)
      });
    }

    // Force flush any remaining jobs at end of day to make comparison fair
    const remainingJobs = deferredQueue.reduce((acc, q) => acc + q.amount, 0);
    actualCarbon += (remainingJobs * activeCurve[23]);
    actualCost += (remainingJobs * (5 + (activeCurve[23] * 0.1)));

    const savedPercentage = baselineCarbon === 0 ? 0 : ((baselineCarbon - actualCarbon) / baselineCarbon) * 100;
    const costSavedPercentage = baselineCost === 0 ? 0 : ((baselineCost - actualCost) / baselineCost) * 100;

    return {
      results,
      savedPercentage: savedPercentage.toFixed(1),
      costSavedPercentage: costSavedPercentage.toFixed(1),
      forceRuns
    };
  }, [strategy, threshold, flexibility, gridRegion, workload]);

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden mb-8">
      <div className="border-b border-slate-200 bg-slate-50 p-6 flex flex-col xl:flex-row justify-between items-start xl:items-center gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
            <Zap size={20} className="text-blue-600" /> Interactive Strategy Sandbox
          </h2>
          <p className="text-slate-500 text-sm mt-1">Simulate combinations of routing, traffic patterns, and SLA constraints.</p>
        </div>
        
        <div className="flex flex-wrap gap-2">
          <div className="flex bg-slate-200 p-1 rounded-lg">
            <button onClick={() => setStrategy('FCFS')} className={`px-4 py-2 rounded-md text-sm font-medium transition-all ${strategy === 'FCFS' ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}>
              Baseline (FCFS)
            </button>
            <button onClick={() => setStrategy('STATIC_THRESHOLD')} className={`px-4 py-2 rounded-md text-sm font-medium transition-all ${strategy === 'STATIC_THRESHOLD' ? 'bg-white text-green-700 shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}>
              Static Threshold
            </button>
            <button onClick={() => setStrategy('ADAPTIVE')} className={`px-4 py-2 rounded-md text-sm font-medium transition-all ${strategy === 'ADAPTIVE' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}>
              Adaptive Threshold
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 divide-y xl:divide-y-0 xl:divide-x divide-slate-200">
        
        {/* Controls Sidebar */}
        <div className="p-6 space-y-8 bg-slate-50/50">
          
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-2">
                <Globe size={16} /> Grid Region (Spatial)
              </h3>
              <select value={gridRegion} onChange={(e) => setGridRegion(e.target.value as 'GB' | 'CA' | 'FR')} className="w-full p-2.5 rounded-lg border-2 border-slate-300 text-sm font-semibold text-slate-800 bg-white shadow-sm hover:border-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 outline-none transition-all cursor-pointer">
                <option value="GB">Great Britain (NESO)</option>
                <option value="CA">California (CAISO)</option>
                <option value="FR">France (Nuclear)</option>
              </select>
            </div>

            <div>
              <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-2 mt-4">
                <Activity size={16} /> Workload Traffic
              </h3>
              <select value={workload} onChange={(e) => setWorkload(e.target.value as 'FLAT' | 'WEB' | 'AI_BURST')} className="w-full p-2.5 rounded-lg border-2 border-slate-300 text-sm font-semibold text-slate-800 bg-white shadow-sm hover:border-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 outline-none transition-all cursor-pointer">
                <option value="FLAT">Background Services (Flat)</option>
                <option value="WEB">E-commerce Traffic (Human Curve)</option>
                <option value="AI_BURST">AI Training Burst (Massive Spike)</option>
              </select>
            </div>
            
            <p className="text-xs text-slate-500 italic border-l-2 border-blue-400 pl-2">
              {WORKLOADS[workload].desc}
            </p>
          </div>

          <div className="pt-6 border-t border-slate-200">
            <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-4">
              <Settings size={16} /> Parameters
            </h3>
            
            <div className="space-y-6">
              <div className={strategy !== 'STATIC_THRESHOLD' ? 'opacity-40 pointer-events-none transition-opacity' : 'transition-opacity'}>
                <div className="flex justify-between text-sm mb-2">
                  <label className="font-medium text-slate-700">Static Threshold</label>
                  <span className="text-slate-500">{threshold} gCO₂e</span>
                </div>
                <input type="range" min="50" max="350" step="10" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} className="w-full accent-green-600" />
              </div>

              <div className={strategy === 'FCFS' ? 'opacity-40 pointer-events-none transition-opacity' : 'transition-opacity'}>
                <div className="flex justify-between text-sm mb-2">
                  <label className="font-medium text-slate-700">Job Flexibility (SLA)</label>
                  <span className="text-slate-500">{flexibility} Hours</span>
                </div>
                <input type="range" min="1" max="12" step="1" value={flexibility} onChange={(e) => setFlexibility(Number(e.target.value))} className="w-full accent-blue-600" />
              </div>
            </div>
          </div>

          <div className="pt-6 border-t border-slate-200">
            <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider mb-4">Results (24h)</h3>
            <div className="space-y-4">
              <div className="flex justify-between items-end">
                <div>
                  <p className="text-xs text-slate-500 uppercase font-semibold flex items-center gap-1"><Leaf size={12}/> Carbon Saved</p>
                  <p className={`text-2xl font-bold ${Number(simulationData.savedPercentage) > 0 ? 'text-green-600' : 'text-slate-800'}`}>
                    {simulationData.savedPercentage}%
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-500 uppercase font-semibold flex items-center justify-end gap-1"><DollarSign size={12}/> Cost Saved</p>
                  <p className={`text-2xl font-bold ${Number(simulationData.costSavedPercentage) > 0 ? 'text-emerald-600' : 'text-slate-800'}`}>
                    {simulationData.costSavedPercentage}%
                  </p>
                </div>
              </div>
              <div>
                <p className="text-xs text-slate-500 uppercase font-semibold">Emergency Force-Runs</p>
                <p className={`text-xl font-bold ${simulationData.forceRuns > 0 ? 'text-orange-600' : 'text-slate-800'}`}>
                  {simulationData.forceRuns} units
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Main Graph Area */}
        <div className="col-span-3 p-6 flex flex-col">
          <div className="h-[400px] w-full grow">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={simulationData.results} margin={{ top: 20, right: 30, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorPower" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.6}/>
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0}/>
                  </linearGradient>
                  <linearGradient id="colorCarbon" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#16a34a" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#16a34a" stopOpacity={0.0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis yAxisId="left" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} domain={[0, 'dataMax + 100']} />
                <YAxis yAxisId="right" orientation="right" stroke="#16a34a" fontSize={12} tickLine={false} axisLine={false} domain={[0, 450]} />
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }} />
                <Legend verticalAlign="top" height={36} iconType="circle" />
                
                <Area yAxisId="left" type="stepAfter" dataKey="powerDraw" name="Datacenter Power Draw" fill="url(#colorPower)" stroke="#2563eb" strokeWidth={3} activeDot={{ r: 6, fill: '#2563eb', stroke: '#fff', strokeWidth: 2 }} />
                <Line yAxisId="right" type="monotone" dataKey="intensity" name={`${GRIDS[gridRegion].name} Carbon (gCO2e/kWh)`} stroke="#16a34a" strokeWidth={4} dot={false} activeDot={{ r: 6, fill: '#16a34a', stroke: '#fff', strokeWidth: 2 }} />
                
                {strategy !== 'FCFS' && (
                  <Line yAxisId="right" type="step" dataKey="thresholdLine" name={strategy === 'ADAPTIVE' ? "Adaptive Threshold" : "Static Threshold"} stroke="#ef4444" strokeWidth={2} strokeDasharray="5 5" dot={false} />
                )}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-6 flex gap-4 p-4 bg-indigo-50 rounded-lg border border-indigo-100 text-sm text-indigo-800">
            <Cpu size={20} className="shrink-0 text-indigo-600" />
            <p>
              <strong>Demo Tip:</strong> Select <strong>"AI Training Burst"</strong> and set Job Flexibility to <strong>6 hours</strong>. 
              Because AI training jobs are highly flexible, you'll watch the scheduler completely absorb the massive morning workload and 
              "hide" it until the carbon curve drops in the afternoon! This demonstrates the power of <em>Demand Shaping</em>.
            </p>
          </div>
        </div>
        
      </div>
    </div>
  );
}
