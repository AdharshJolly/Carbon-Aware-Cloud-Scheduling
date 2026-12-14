"use client";

import React, { useState } from 'react';
import Dashboard from '@/components/Dashboard';
import InteractiveSimulator from '@/components/InteractiveSimulator';
import Link from 'next/link';
import { Activity, Leaf, MonitorPlay } from 'lucide-react';

export default function Home() {
  const [activeTab, setActiveTab] = useState<'simulator' | 'telemetry'>('simulator');

  return (
    <main className="min-h-screen bg-slate-50 flex flex-col font-sans">
      
      {/* Premium Top Navigation Bar */}
      <header className="bg-slate-900 text-white border-b border-slate-800 sticky top-0 z-50 shadow-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-green-500 p-1.5 rounded-lg">
              <Leaf size={20} className="text-slate-900" />
            </div>
            <Link href="/" className="text-xl font-bold tracking-tight">EcoScheduler <span className="text-slate-400 font-normal">| Simulator</span></Link>
          </div>
          
          <div className="flex bg-slate-800 p-1 rounded-lg border border-slate-700 shadow-inner">
            <button 
              onClick={() => setActiveTab('simulator')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-sm font-medium transition-all ${
                activeTab === 'simulator' 
                  ? 'bg-blue-600 text-white shadow-sm' 
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-700'
              }`}
            >
              <MonitorPlay size={16} /> Live Simulator
            </button>
            <button 
              onClick={() => setActiveTab('telemetry')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-sm font-medium transition-all ${
                activeTab === 'telemetry' 
                  ? 'bg-blue-600 text-white shadow-sm' 
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-700'
              }`}
            >
              <Activity size={16} /> Real Telemetry
            </button>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <div className="flex-grow p-4 md:p-8">
        <div className="max-w-7xl mx-auto">
          
          {activeTab === 'simulator' && (
            <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div className="mb-6">
                <h1 className="text-3xl font-bold text-slate-800">Strategy Simulator</h1>
                <p className="text-slate-500 mt-1">Every run executes the Python simulation engine through the API.</p>
              </div>
              <InteractiveSimulator />
            </div>
          )}

          {activeTab === 'telemetry' && (
            <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div className="mb-6">
                <h1 className="text-3xl font-bold text-slate-800">Historical Telemetry</h1>
                <p className="text-slate-500 mt-1">Actual execution results streamed from the Python SimPy core.</p>
              </div>
              <Dashboard />
            </div>
          )}

        </div>
      </div>
    </main>
  );
}
