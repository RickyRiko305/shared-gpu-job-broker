
import {
  Component,
  OnInit,
  inject,
  signal,
  computed,
  DestroyRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { NodeService } from '../../core/services/node';
import { GpuNode } from '../../core/models/node.model';

@Component({
  selector: 'app-gpu-nodes',
  imports: [CommonModule, FormsModule],
  templateUrl: './gpu-nodes.html',
  styleUrl: './gpu-nodes.css'
})
export class GpuNodes implements OnInit {

  private service = inject(NodeService);
  private destroyRef = inject(DestroyRef);

  nodes = signal<GpuNode[]>([]);
  loading = signal(false);
  error = signal('');
  statusFilter = signal('');

  aliveNodes = computed(() =>
    this.nodes().filter(node =>
      node.status === 'starting' ||
      node.status === 'ready'
    )
  );

  totalCapacity = computed(() =>
    this.aliveNodes().reduce(
      (sum, node) => sum + node.total_gpus, 0
    )
  );

  allocatedCapacity = computed(() =>
    this.aliveNodes().reduce(
      (sum, node) => sum + node.allocated_gpus, 0
    )
  );

  filteredNodes = computed(() =>
    this.nodes()
      .filter(node =>
        !this.statusFilter() ||
        node.status === this.statusFilter()
      )
      .sort((a, b) => b.id - a.id)
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {

    if (this.loading()) return;

    this.loading.set(true);
    this.error.set('');

    this.service.getNodes()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: nodes => this.nodes.set(nodes),
        error: () => this.error.set('Unable to load GPU nodes.')
      });
  }

  gpuSlots(node: GpuNode): number[] {

    return Array.from(
      { length: node.total_gpus },
      (_, index) => index
    );
  }

  isAlive(node: GpuNode): boolean {
    return node.status === 'ready' ||
           node.status === 'starting';
  }
}
