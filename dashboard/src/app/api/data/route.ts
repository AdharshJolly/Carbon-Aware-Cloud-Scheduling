import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import Papa from 'papaparse';

export async function GET() {
  try {
    // Navigate up to find the results directory
    const possiblePaths = [
      path.join(process.cwd(), '..', 'results', 'demo'),
      path.join(process.cwd(), '..', 'results')
    ];
    
    let targetDir = null;
    for (const p of possiblePaths) {
      if (fs.existsSync(path.join(p, 'metrics.csv')) && fs.existsSync(path.join(p, 'carbon_timeseries.csv'))) {
        targetDir = p;
        break;
      }
    }
    
    // If no simulation results exist yet, return high-quality mock data for the demo
    if (!targetDir) {
      return NextResponse.json({
        mockData: true,
        metrics: [
          { name: 'Carbon Savings', value: '38.4%', icon: 'leaf' },
          { name: 'SLA Violation Rate', value: '0.0%', icon: 'shield' },
          { name: 'Jobs Deferred', value: '1,420', icon: 'clock' },
          { name: 'Force-Runs Triggered', value: '15', icon: 'zap' }
        ],
        timeseries: [
          { time: '00:00', intensity: 200, power: 150, allocated_cpu: 100 },
          { time: '02:00', intensity: 250, power: 150, allocated_cpu: 100 },
          { time: '04:00', intensity: 300, power: 50, allocated_cpu: 20 },
          { time: '06:00', intensity: 310, power: 50, allocated_cpu: 20 },
          { time: '08:00', intensity: 280, power: 50, allocated_cpu: 20 },
          { time: '10:00', intensity: 150, power: 250, allocated_cpu: 180 },
          { time: '12:00', intensity: 120, power: 300, allocated_cpu: 220 },
          { time: '14:00', intensity: 140, power: 280, allocated_cpu: 200 },
          { time: '16:00', intensity: 180, power: 150, allocated_cpu: 100 },
          { time: '18:00', intensity: 220, power: 150, allocated_cpu: 100 },
          { time: '20:00', intensity: 270, power: 50, allocated_cpu: 20 },
          { time: '22:00', intensity: 210, power: 150, allocated_cpu: 100 },
        ]
      });
    }

    // Read and parse real files
    const metricsRaw = fs.readFileSync(path.join(targetDir, 'metrics.csv'), 'utf8');
    const timeseriesRaw = fs.readFileSync(path.join(targetDir, 'carbon_timeseries.csv'), 'utf8');
    
    const metricsData = Papa.parse(metricsRaw, { header: true, skipEmptyLines: true }).data;
    const timeseriesData = Papa.parse(timeseriesRaw, { header: true, skipEmptyLines: true }).data;
    
    return NextResponse.json({
      mockData: false,
      metrics: metricsData,
      timeseries: timeseriesData
    });
  } catch (error) {
    console.error("API Error:", error);
    return NextResponse.json({ error: 'Failed to read data' }, { status: 500 });
  }
}
