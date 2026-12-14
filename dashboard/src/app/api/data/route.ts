import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import Papa from 'papaparse';

export async function GET() {
  try {
    const possiblePaths = [
      path.join(process.cwd(), '..', 'results', 'default'),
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
    
    if (!targetDir) {
      return NextResponse.json({ error: 'No data found' }, { status: 404 });
    }

    const parseOpts = { header: true, skipEmptyLines: true, dynamicTyping: true };

    // 1. TIMESERIES
    const timeseriesRaw = fs.readFileSync(path.join(targetDir, 'carbon_timeseries.csv'), 'utf8');
    const rawTimeseries = Papa.parse(timeseriesRaw, parseOpts).data;
    
    let policyData = rawTimeseries.filter((row: any) => row.policy === 'threshold');
    if (policyData.length === 0) policyData = rawTimeseries;

    const timeseriesData = policyData.map((row: any) => ({
      hours: (row.sim_time || 0) / 3600,
      intensity: row.carbon_intensity_gco2_kwh || 0,
      power: row.cluster_power_watts || 0,
    }));

    // 2. METRICS
    const metricsRaw = fs.readFileSync(path.join(targetDir, 'metrics.csv'), 'utf8');
    const rawMetrics = Papa.parse(metricsRaw, parseOpts).data;
    const targetPolicy = rawMetrics.find((row: any) => row.policy_name === 'threshold') || rawMetrics[rawMetrics.length - 1];
    
    // 3. JOBS (Extract correct columns for table)
    let jobsData: any[] = [];
    let completedNormal = 0;
    let deferredCount = 0;
    
    try {
      const jobsRaw = fs.readFileSync(path.join(targetDir, 'job_results.csv'), 'utf8');
      const rawJobs = Papa.parse(jobsRaw, parseOpts).data;
      const targetPolicyJobs = rawJobs.filter((row: any) => row.policy === 'threshold' || row.policy_name === 'threshold');
      const validJobs = targetPolicyJobs.length > 0 ? targetPolicyJobs : rawJobs;

      validJobs.forEach((job: any) => {
        if (job.deferral_count > 0) deferredCount++;
        else completedNormal++;
      });

      jobsData = validJobs.slice(-10).map((row: any) => ({
        task_id: row.task_id || 'Unknown',
        status: row.deferral_count > 0 ? 'DEFERRED' : 'COMPLETED',
        cpu: row.cpu_request || row.cpu_req || '-',
        mem: row.memory_request || row.mem_req || '-',
        wait_time: row.wait_time ? Math.round(row.wait_time) : 0 // Keep in seconds or minutes depending on magnitude
      }));
    } catch(e) { console.error(e); }

    // 4. SCHEDULER LOGS (Count Force Runs and update job status if needed)
    let forceRunCount = 0;
    try {
      if (fs.existsSync(path.join(targetDir, 'scheduler_log.csv'))) {
        const logsRaw = fs.readFileSync(path.join(targetDir, 'scheduler_log.csv'), 'utf8');
        const rawLogs = Papa.parse(logsRaw, parseOpts).data;
        
        rawLogs.forEach((log: any) => {
          if (log.action === 'FORCE_RUN') {
            forceRunCount++;
            // Update table status if this task is in the recent jobs list
            const tableJob = jobsData.find(j => j.task_id === log.task_id);
            if (tableJob) {
              tableJob.status = 'FORCE_RUN';
            }
          }
        });
      }
    } catch(e) { console.error(e); }

    // Assemble final formatted metrics
    const formattedMetrics = [
      { name: 'Carbon Savings', value: targetPolicy ? `${(targetPolicy as any).carbon_savings_pct || 0}%` : '0%' },
      { name: 'SLA Violation Rate', value: targetPolicy ? `${(targetPolicy as any).sla_violation_rate_pct || 0}%` : '0%' },
      { name: 'Jobs Deferred', value: deferredCount.toString() },
      { name: 'Force-Runs Triggered', value: forceRunCount.toString() }
    ];

    // Assemble Pie Chart data
    const pieData = [
      { name: 'Completed on Time', value: completedNormal },
      { name: 'Deferred for Carbon', value: deferredCount > forceRunCount ? deferredCount - forceRunCount : deferredCount },
      { name: 'Force Runs (SLA Rescue)', value: forceRunCount },
    ];

    return NextResponse.json({
      mockData: false,
      metrics: formattedMetrics,
      timeseries: timeseriesData,
      jobs: jobsData.length > 0 ? jobsData : null,
      pieData: pieData
    });
  } catch (error) {
    console.error("API Error:", error);
    return NextResponse.json({ error: 'Failed to read data' }, { status: 500 });
  }
}
