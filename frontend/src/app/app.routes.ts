
import { Routes } from '@angular/router';

import { MainLayout } from './layout/main-layout/main-layout';

export const routes: Routes = [
  {
    path: '',
    component: MainLayout,
    children: [
      {
        path: '',
        redirectTo: 'dashboard',
        pathMatch: 'full'
      },
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard')
            .then(m => m.Dashboard)
      },
      {
        path: 'submit-job',
        loadComponent: () =>
          import('./features/submit-job/submit-job')
            .then(m => m.SubmitJob)
      },
      {
        path: 'job-queue',
        loadComponent: () =>
          import('./features/job-queue/job-queue')
            .then(m => m.JobQueue)
      },
      {
        path: 'gpu-nodes',
        loadComponent: () =>
          import('./features/gpu-nodes/gpu-nodes')
            .then(m => m.GpuNodes)
      },
      {
        path: 'team-metrics',
        loadComponent: () =>
          import('./features/team-metrics/team-metrics')
            .then(m => m.TeamMetrics)
      },
      {
        path: 'cost-analysis',
        loadComponent: () =>
          import('./features/cost-analysis/cost-analysis')
            .then(m => m.CostAnalysis)
      },
      {
        path: 'simulation',
        loadComponent: () =>
          import('./features/simulation/simulation')
            .then(m => m.Simulation)
      },
      {
        path: 'policy-comparison',
        loadComponent: () =>
          import('./features/policy-comparison/policy-comparison')
            .then(m => m.PolicyComparison)
      }
    ]
  },
  {
    path: '**',
    redirectTo: 'dashboard'
  }
];
