import Dashboard from '@/components/Dashboard';
import InteractiveSimulator from '@/components/InteractiveSimulator';

export default function Home() {
  return (
    <main className="min-h-screen bg-slate-100 p-4 md:p-8 space-y-8">
      {/* The new interactive sandbox for presentations */}
      <div className="max-w-7xl mx-auto">
        <InteractiveSimulator />
      </div>

      {/* The real telemetry dashboard */}
      <div className="max-w-7xl mx-auto mt-12 border-t border-slate-300 pt-8">
        <h2 className="text-2xl font-bold text-slate-800 mb-2 px-8">Historical Telemetry</h2>
        <p className="text-slate-500 px-8 mb-6">Actual results from the Python simulation engine.</p>
        <Dashboard />
      </div>
    </main>
  );
}
