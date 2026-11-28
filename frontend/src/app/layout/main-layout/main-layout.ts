
import { Component, signal } from '@angular/core';

import {
  RouterOutlet,
  RouterLink,
  RouterLinkActive
} from '@angular/router';

import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-main-layout',
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    MatIconModule
  ],
  templateUrl: './main-layout.html',
  styleUrl: './main-layout.css'
})
export class MainLayout {

  collapsed = signal(false);

  navigationItems = [
    {
      label: 'Dashboard',
      icon: 'dashboard',
      route: '/dashboard'
    },
    {
      label: 'Submit Job',
      icon: 'add_circle_outline',
      route: '/submit-job'
    },
    {
      label: 'Job Queue',
      icon: 'list_alt',
      route: '/job-queue'
    },
    {
      label: 'GPU Nodes',
      icon: 'memory',
      route: '/gpu-nodes'
    },
    {
      label: 'Team Metrics',
      icon: 'groups',
      route: '/team-metrics'
    },
    {
      label: 'Cost Analysis',
      icon: 'payments',
      route: '/cost-analysis'
    },
    {
      label: 'Simulation',
      icon: 'schedule',
      route: '/simulation'
    },
    {
      label: 'Policy Comparison',
      icon: 'compare_arrows',
      route: '/policy-comparison'
    }
  ];

  toggleSidebar(): void {
    this.collapsed.update(value => !value);
  }
}
