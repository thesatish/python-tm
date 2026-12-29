import { DatePipe } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Subject, Subscription, debounceTime, distinctUntilChanged } from 'rxjs';
import { PaginationMeta } from '../../core/models/api.models';
import {
  SortOrder,
  Task,
  TaskPriority,
  TaskSortField,
  TaskStats,
  TaskStatus,
} from '../../core/models/task.models';
import { TaskService } from '../../core/services/task.service';
import { ToastService } from '../../core/services/toast.service';
import { parseApiError } from '../../core/utils/error.utils';
import { ConfirmDialog } from '../../shared/components/confirm-dialog/confirm-dialog';
import { TaskModal } from './task-modal';

const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: 'To Do',
  in_progress: 'In Progress',
  done: 'Done',
  cancelled: 'Cancelled',
};

const PRIORITY_LABELS: Record<TaskPriority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  urgent: 'Urgent',
};

@Component({
  selector: 'app-tasks-page',
  imports: [FormsModule, DatePipe, TaskModal, ConfirmDialog],
  template: `
    <header class="page-header">
      <div>
        <h1>Tasks</h1>
        <p class="subtitle">Track priorities, deadlines, and progress across your workspace.</p>
      </div>
      <button type="button" class="btn btn-primary" (click)="openCreateModal()">
        <span>+</span>
        New task
      </button>
    </header>

    @if (stats(); as s) {
      <section class="stats-grid" aria-label="Task statistics">
        <div class="card stat-card">
          <span class="stat-label">Total tasks</span>
          <strong class="stat-value">{{ s.total }}</strong>
        </div>
        <div class="card stat-card">
          <span class="stat-label">In progress</span>
          <strong class="stat-value info">{{ s.by_status.in_progress }}</strong>
        </div>
        <div class="card stat-card">
          <span class="stat-label">Completed</span>
          <strong class="stat-value success">{{ s.by_status.done }}</strong>
        </div>
        <div class="card stat-card">
          <span class="stat-label">Overdue</span>
          <strong class="stat-value" [class.danger]="s.overdue > 0">{{ s.overdue }}</strong>
        </div>
        <div class="card stat-card">
          <span class="stat-label">Archived</span>
          <strong class="stat-value muted">{{ s.archived }}</strong>
        </div>
      </section>
    }

    <section class="card toolbar">
      <input
        type="search"
        class="input search-input"
        placeholder="Search title or description..."
        [ngModel]="search()"
        (ngModelChange)="onSearchChange($event)"
      />

      <select
        class="select filter-select"
        [ngModel]="statusFilter()"
        (ngModelChange)="statusFilter.set($event); resetAndLoad()"
        aria-label="Filter by status"
      >
        <option value="">All statuses</option>
        <option value="todo">To Do</option>
        <option value="in_progress">In Progress</option>
        <option value="done">Done</option>
        <option value="cancelled">Cancelled</option>
      </select>

      <select
        class="select filter-select"
        [ngModel]="priorityFilter()"
        (ngModelChange)="priorityFilter.set($event); resetAndLoad()"
        aria-label="Filter by priority"
      >
        <option value="">All priorities</option>
        <option value="urgent">Urgent</option>
        <option value="high">High</option>
        <option value="medium">Medium</option>
        <option value="low">Low</option>
      </select>

      <select
        class="select filter-select"
        [ngModel]="archiveView()"
        (ngModelChange)="archiveView.set($event); resetAndLoad()"
        aria-label="Archive filter"
      >
        <option value="active">Active</option>
        <option value="archived">Archived</option>
        <option value="all">All</option>
      </select>

      <select
        class="select filter-select"
        [ngModel]="sortValue()"
        (ngModelChange)="onSortChange($event)"
        aria-label="Sort tasks"
      >
        <option value="created_at:desc">Newest first</option>
        <option value="priority:desc">Priority (high–low)</option>
        <option value="due_date:asc">Due date (soonest)</option>
        <option value="updated_at:desc">Recently updated</option>
        <option value="title:asc">Title (A–Z)</option>
      </select>

      @if (hasActiveFilters()) {
        <button type="button" class="btn btn-ghost btn-sm" (click)="clearFilters()">Clear</button>
      }
    </section>

    <section class="card list-card">
      @if (loading()) {
        <div class="state-box">
          <span class="spinner" style="width: 24px; height: 24px; color: var(--primary)"></span>
          <p>Loading tasks...</p>
        </div>
      } @else if (errorMessage()) {
        <div class="state-box">
          <p class="error-text">{{ errorMessage() }}</p>
          <button type="button" class="btn btn-secondary btn-sm" (click)="loadAll()">Retry</button>
        </div>
      } @else if (!tasks().length) {
        <div class="state-box">
          <h3>No tasks found</h3>
          <p>
            {{
              hasActiveFilters()
                ? 'Try adjusting your search or filters.'
                : 'Create your first task to get started.'
            }}
          </p>
          @if (!hasActiveFilters()) {
            <button type="button" class="btn btn-primary btn-sm" (click)="openCreateModal()">
              + New task
            </button>
          }
        </div>
      } @else {
        <div class="task-list">
          @for (task of tasks(); track task.id) {
            <article class="task-row" [class.done]="task.status === 'done'">
              <div class="task-main">
                <div class="task-top">
                  <h3 class="task-title">{{ task.title }}</h3>
                  <span class="badge" [class]="'badge badge-priority-' + task.priority">
                    {{ priorityLabel(task.priority) }}
                  </span>
                  @if (task.is_archived) {
                    <span class="badge badge-status-cancelled">Archived</span>
                  }
                </div>

                @if (task.description) {
                  <p class="task-desc">{{ task.description }}</p>
                }

                <div class="task-meta">
                  @if (task.due_date) {
                    <span class="due-date" [class.overdue]="isOverdue(task)">
                      Due {{ task.due_date | date: 'mediumDate' }}
                      @if (isOverdue(task)) {
                        &middot; Overdue
                      }
                    </span>
                  }
                  @for (tag of task.tags; track tag) {
                    <button type="button" class="tag-chip tag-btn" (click)="filterByTag(tag)">
                      #{{ tag }}
                    </button>
                  }
                </div>
              </div>

              <div class="task-actions">
                <select
                  class="status-select"
                  [class]="'status-select badge-status-' + task.status"
                  [ngModel]="task.status"
                  (ngModelChange)="changeStatus(task, $event)"
                  [attr.aria-label]="'Change status for ' + task.title"
                >
                  <option value="todo">To Do</option>
                  <option value="in_progress">In Progress</option>
                  <option value="done">Done</option>
                  <option value="cancelled">Cancelled</option>
                </select>

                <button
                  type="button"
                  class="btn-icon"
                  (click)="toggleArchive(task)"
                  [title]="task.is_archived ? 'Restore task' : 'Archive task'"
                  [attr.aria-label]="task.is_archived ? 'Restore task' : 'Archive task'"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="2" y="4" width="20" height="5" rx="1" />
                    <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9" />
                    <path d="M10 13h4" />
                  </svg>
                </button>

                <button
                  type="button"
                  class="btn-icon"
                  (click)="openEditModal(task)"
                  title="Edit task"
                  aria-label="Edit task"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 20h9" />
                    <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
                  </svg>
                </button>

                <button
                  type="button"
                  class="btn-icon danger"
                  (click)="pendingDelete.set(task)"
                  title="Delete task"
                  aria-label="Delete task"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M3 6h18" />
                    <path d="M8 6V4h8v2" />
                    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
                  </svg>
                </button>
              </div>
            </article>
          }
        </div>

        @if (meta(); as m) {
          <footer class="pagination">
            <span class="page-info">
              Page {{ m.page }} of {{ m.total_pages || 1 }} &middot; {{ m.total }} total
            </span>
            <div class="page-controls">
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                [disabled]="!m.has_prev"
                (click)="goToPage(m.page - 1)"
              >
                Previous
              </button>
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                [disabled]="!m.has_next"
                (click)="goToPage(m.page + 1)"
              >
                Next
              </button>
            </div>
          </footer>
        }
      }
    </section>

    @if (modalOpen()) {
      <app-task-modal
        [task]="editingTask()"
        (saved)="onTaskSaved()"
        (closed)="closeModal()"
      />
    }

    @if (pendingDelete(); as target) {
      <app-confirm-dialog
        title="Delete task"
        [message]="'Permanently delete &quot;' + target.title + '&quot;? This action cannot be undone.'"
        confirmLabel="Delete task"
        [loading]="deleting()"
        (confirmed)="confirmDelete()"
        (cancelled)="pendingDelete.set(null)"
      />
    }
  `,
  styles: `
    .page-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      margin-bottom: 1.35rem;

      h1 {
        margin: 0;
        font-size: 24px;
        font-weight: 700;
        letter-spacing: -0.02em;
      }

      .subtitle {
        margin: 0.2rem 0 0;
        color: var(--text-muted);
      }
    }

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 0.8rem;
      margin-bottom: 1rem;
    }

    .stat-card {
      padding: 0.9rem 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.2rem;
    }

    .stat-label {
      font-size: 12px;
      color: var(--text-muted);
      font-weight: 500;
    }

    .stat-value {
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.02em;

      &.info { color: var(--info); }
      &.success { color: var(--success); }
      &.danger { color: var(--danger); }
      &.muted { color: var(--text-secondary); }
    }

    .toolbar {
      padding: 0.85rem;
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      align-items: center;
      margin-bottom: 1rem;
    }

    .search-input {
      flex: 1 1 220px;
      min-width: 180px;
    }

    .filter-select {
      width: auto;
      min-width: 140px;
    }

    .list-card {
      overflow: hidden;
    }

    .state-box {
      padding: 3rem 1.5rem;
      text-align: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.5rem;
      color: var(--text-muted);

      h3 {
        margin: 0;
        color: var(--text);
        font-size: 16px;
      }

      p {
        margin: 0 0 0.4rem;
      }
    }

    .error-text {
      color: var(--danger);
    }

    .task-row {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 1rem;
      padding: 1rem 1.2rem;
      border-bottom: 1px solid var(--border);
      transition: background-color 0.12s ease;

      &:last-child {
        border-bottom: none;
      }

      &:hover {
        background: var(--surface-muted);
      }

      &.done .task-title {
        text-decoration: line-through;
        color: var(--text-muted);
      }
    }

    .task-main {
      min-width: 0;
      flex: 1;
    }

    .task-top {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.45rem;
    }

    .task-title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
    }

    .task-desc {
      margin: 0.3rem 0 0;
      color: var(--text-secondary);
      font-size: 13px;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    .task-meta {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.45rem;
      margin-top: 0.55rem;
    }

    .due-date {
      font-size: 12px;
      color: var(--text-muted);

      &.overdue {
        color: var(--danger);
        font-weight: 500;
      }
    }

    .tag-btn {
      border: none;
      cursor: pointer;

      &:hover {
        background: #e0e7ff;
      }
    }

    .task-actions {
      display: flex;
      align-items: center;
      gap: 0.3rem;
      flex-shrink: 0;
    }

    .status-select {
      height: 30px;
      padding: 0 0.55rem;
      border-radius: 999px;
      border: 1px solid transparent;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
    }

    .pagination {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0.85rem 1.2rem;
      border-top: 1px solid var(--border);
      background: var(--surface-muted);
    }

    .page-info {
      font-size: 12.5px;
      color: var(--text-muted);
    }

    .page-controls {
      display: flex;
      gap: 0.45rem;
    }

    @media (max-width: 960px) {
      .stats-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }

    @media (max-width: 640px) {
      .task-row {
        flex-direction: column;
      }

      .filter-select {
        flex: 1 1 45%;
      }
    }
  `,
})
export class TasksPage implements OnInit, OnDestroy {
  private readonly taskService = inject(TaskService);
  private readonly toastService = inject(ToastService);

  private readonly searchSubject = new Subject<string>();
  private searchSub?: Subscription;

  protected readonly tasks = signal<Task[]>([]);
  protected readonly meta = signal<PaginationMeta | null>(null);
  protected readonly stats = signal<TaskStats | null>(null);
  protected readonly loading = signal(true);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly search = signal('');
  protected readonly statusFilter = signal<TaskStatus | ''>('');
  protected readonly priorityFilter = signal<TaskPriority | ''>('');
  protected readonly tagFilter = signal('');
  protected readonly archiveView = signal<'active' | 'archived' | 'all'>('active');
  protected readonly sortValue = signal('created_at:desc');
  protected readonly page = signal(1);

  protected readonly modalOpen = signal(false);
  protected readonly editingTask = signal<Task | null>(null);
  protected readonly pendingDelete = signal<Task | null>(null);
  protected readonly deleting = signal(false);

  ngOnInit(): void {
    this.searchSub = this.searchSubject
      .pipe(debounceTime(300), distinctUntilChanged())
      .subscribe((term) => {
        this.search.set(term);
        this.resetAndLoad();
      });

    this.loadAll();
  }

  ngOnDestroy(): void {
    this.searchSub?.unsubscribe();
  }

  protected priorityLabel(priority: TaskPriority): string {
    return PRIORITY_LABELS[priority];
  }

  protected statusLabel(status: TaskStatus): string {
    return STATUS_LABELS[status];
  }

  protected isOverdue(task: Task): boolean {
    if (!task.due_date || task.is_archived || task.status === 'done' || task.status === 'cancelled') {
      return false;
    }
    return new Date(task.due_date).getTime() < Date.now();
  }

  protected hasActiveFilters(): boolean {
    return Boolean(
      this.search().trim() ||
        this.statusFilter() ||
        this.priorityFilter() ||
        this.tagFilter() ||
        this.archiveView() !== 'active',
    );
  }

  protected onSearchChange(value: string): void {
    this.search.set(value);
    this.searchSubject.next(value);
  }

  protected onSortChange(value: string): void {
    this.sortValue.set(value);
    this.resetAndLoad();
  }

  protected filterByTag(tag: string): void {
    this.tagFilter.set(tag);
    this.toastService.info(`Filtered by tag #${tag}`);
    this.resetAndLoad();
  }

  protected clearFilters(): void {
    this.search.set('');
    this.statusFilter.set('');
    this.priorityFilter.set('');
    this.tagFilter.set('');
    this.archiveView.set('active');
    this.sortValue.set('created_at:desc');
    this.resetAndLoad();
  }

  protected resetAndLoad(): void {
    this.page.set(1);
    this.loadTasks();
  }

  protected goToPage(page: number): void {
    this.page.set(page);
    this.loadTasks();
  }

  protected loadAll(): void {
    this.loadStats();
    this.loadTasks();
  }

  protected openCreateModal(): void {
    this.editingTask.set(null);
    this.modalOpen.set(true);
  }

  protected openEditModal(task: Task): void {
    this.editingTask.set(task);
    this.modalOpen.set(true);
  }

  protected closeModal(): void {
    this.modalOpen.set(false);
    this.editingTask.set(null);
  }

  protected onTaskSaved(): void {
    const wasEdit = Boolean(this.editingTask());
    this.closeModal();
    this.toastService.success(wasEdit ? 'Task updated.' : 'Task created.');
    this.loadAll();
  }

  protected changeStatus(task: Task, newStatus: TaskStatus): void {
    if (task.status === newStatus) return;
    this.taskService.updateStatus(task.id, newStatus).subscribe({
      next: () => {
        this.toastService.success(`Status updated to ${STATUS_LABELS[newStatus]}.`);
        this.loadAll();
      },
      error: (err) => this.toastService.error(parseApiError(err).message),
    });
  }

  protected toggleArchive(task: Task): void {
    this.taskService.updateTask(task.id, { is_archived: !task.is_archived }).subscribe({
      next: () => {
        this.toastService.success(task.is_archived ? 'Task restored.' : 'Task archived.');
        this.loadAll();
      },
      error: (err) => this.toastService.error(parseApiError(err).message),
    });
  }

  protected confirmDelete(): void {
    const target = this.pendingDelete();
    if (!target) return;
    this.deleting.set(true);

    this.taskService.deleteTask(target.id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.pendingDelete.set(null);
        this.toastService.success('Task deleted.');
        this.loadAll();
      },
      error: (err) => {
        this.deleting.set(false);
        this.toastService.error(parseApiError(err).message);
      },
    });
  }

  private loadStats(): void {
    this.taskService.getStats().subscribe({
      next: (stats) => this.stats.set(stats),
      error: () => {
        // Non-blocking; task list handles surfacing connectivity errors
      },
    });
  }

  private loadTasks(): void {
    this.loading.set(true);
    this.errorMessage.set(null);

    const [sortField, sortDir] = this.sortValue().split(':') as [TaskSortField, SortOrder];
    const archived = this.archiveView();

    this.taskService
      .listTasks({
        search: this.search(),
        status: this.statusFilter(),
        priority: this.priorityFilter(),
        tag: this.tagFilter(),
        is_archived: archived === 'all' ? null : archived === 'archived',
        sort_by: sortField,
        sort_order: sortDir,
        page: this.page(),
        page_size: 10,
      })
      .subscribe({
        next: (res) => {
          this.tasks.set(res.items);
          this.meta.set(res.meta);
          this.loading.set(false);
        },
        error: (err) => {
          this.loading.set(false);
          this.errorMessage.set(parseApiError(err).message);
        },
      });
  }
}
