import { Component, OnInit, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Task, TaskCreate, TaskPriority, TaskStatus, TaskUpdate } from '../../core/models/task.models';
import { TaskService } from '../../core/services/task.service';
import { parseApiError } from '../../core/utils/error.utils';

const TAG_PATTERN = /^[a-z0-9][a-z0-9_-]{0,29}$/;

function toDatetimeLocal(iso: string | null): string {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

@Component({
  selector: 'app-task-modal',
  imports: [ReactiveFormsModule],
  template: `
    <div class="modal-backdrop" (click)="closed.emit()">
      <div class="modal-panel" role="dialog" aria-modal="true" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>{{ isEdit() ? 'Edit task' : 'Create new task' }}</h2>
          <button type="button" class="btn-icon" (click)="closed.emit()" aria-label="Close modal">
            &times;
          </button>
        </div>

        <form [formGroup]="form" (ngSubmit)="onSubmit()" novalidate>
          <div class="modal-body">
            @if (errorMessage()) {
              <div class="alert alert-error" role="alert">{{ errorMessage() }}</div>
            }

            <div class="form-field">
              <label for="task-title" class="form-label">Title *</label>
              <input
                id="task-title"
                type="text"
                class="input"
                [class.invalid]="isInvalid('title')"
                formControlName="title"
                placeholder="e.g. Deploy FastAPI backend"
              />
              @if (isInvalid('title')) {
                <span class="field-error">Title is required (1–150 characters).</span>
              }
            </div>

            <div class="form-field">
              <label for="task-desc" class="form-label">Description</label>
              <textarea
                id="task-desc"
                class="textarea"
                formControlName="description"
                placeholder="Add optional notes or acceptance criteria..."
              ></textarea>
            </div>

            <div class="grid-2">
              <div class="form-field">
                <label for="task-status" class="form-label">Status</label>
                <select id="task-status" class="select" formControlName="status">
                  <option value="todo">To Do</option>
                  <option value="in_progress">In Progress</option>
                  <option value="done">Done</option>
                  <option value="cancelled">Cancelled</option>
                </select>
              </div>

              <div class="form-field">
                <label for="task-priority" class="form-label">Priority</label>
                <select id="task-priority" class="select" formControlName="priority">
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </div>
            </div>

            <div class="form-field">
              <label for="task-due" class="form-label">Due date</label>
              <input
                id="task-due"
                type="datetime-local"
                class="input"
                formControlName="due_date"
              />
              @if (!isEdit()) {
                <span class="field-hint">Optional. New tasks require a future due date.</span>
              }
            </div>

            <div class="form-field">
              <label for="task-tag-input" class="form-label">Tags ({{ tags().length }}/10)</label>
              <div class="tag-input-row">
                <input
                  id="task-tag-input"
                  type="text"
                  class="input"
                  [value]="tagDraft()"
                  (input)="onTagInput($event)"
                  (keydown.enter)="addTag($event)"
                  placeholder="Type a tag and press Enter (e.g. backend)"
                />
                <button type="button" class="btn btn-secondary" (click)="addTag()">Add</button>
              </div>
              @if (tagError()) {
                <span class="field-error">{{ tagError() }}</span>
              }
              @if (tags().length) {
                <div class="tag-list">
                  @for (tag of tags(); track tag) {
                    <span class="tag-chip">
                      #{{ tag }}
                      <button
                        type="button"
                        class="tag-remove"
                        (click)="removeTag(tag)"
                        [attr.aria-label]="'Remove tag ' + tag"
                      >
                        &times;
                      </button>
                    </span>
                  }
                </div>
              }
            </div>
          </div>

          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" [disabled]="saving()" (click)="closed.emit()">
              Cancel
            </button>
            <button type="submit" class="btn btn-primary" [disabled]="saving()">
              @if (saving()) {
                <span class="spinner"></span>
                Saving...
              } @else {
                {{ isEdit() ? 'Save changes' : 'Create task' }}
              }
            </button>
          </div>
        </form>
      </div>
    </div>
  `,
  styles: `
    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.9rem;
    }

    .tag-input-row {
      display: flex;
      gap: 0.5rem;
    }

    .tag-list {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-top: 0.35rem;
    }

    .tag-remove {
      border: none;
      background: transparent;
      color: inherit;
      cursor: pointer;
      font-size: 14px;
      line-height: 1;
      padding: 0 0.1rem;
    }

    @media (max-width: 520px) {
      .grid-2 {
        grid-template-columns: 1fr;
      }
    }
  `,
})
export class TaskModal implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly taskService = inject(TaskService);

  readonly task = input<Task | null>(null);
  readonly saved = output<Task>();
  readonly closed = output<void>();

  protected readonly isEdit = signal(false);
  protected readonly saving = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly tags = signal<string[]>([]);
  protected readonly tagDraft = signal('');
  protected readonly tagError = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    title: ['', [Validators.required, Validators.maxLength(150)]],
    description: ['', [Validators.maxLength(5000)]],
    status: ['todo' as TaskStatus, [Validators.required]],
    priority: ['medium' as TaskPriority, [Validators.required]],
    due_date: [''],
  });

  ngOnInit(): void {
    const existing = this.task();
    if (existing) {
      this.isEdit.set(true);
      this.tags.set([...existing.tags]);
      this.form.patchValue({
        title: existing.title,
        description: existing.description ?? '',
        status: existing.status,
        priority: existing.priority,
        due_date: toDatetimeLocal(existing.due_date),
      });
    }
  }

  protected isInvalid(name: 'title'): boolean {
    const control = this.form.controls[name];
    return control.invalid && (control.touched || control.dirty);
  }

  protected onTagInput(event: Event): void {
    this.tagDraft.set((event.target as HTMLInputElement).value);
    this.tagError.set(null);
  }

  protected addTag(event?: Event): void {
    if (event) {
      event.preventDefault();
    }
    const cleaned = this.tagDraft().trim().toLowerCase();
    if (!cleaned) return;
    if (this.tags().length >= 10) {
      this.tagError.set('Maximum of 10 tags per task.');
      return;
    }
    if (!TAG_PATTERN.test(cleaned)) {
      this.tagError.set('Tags must be 1–30 chars (letters, digits, - or _).');
      return;
    }
    if (!this.tags().includes(cleaned)) {
      this.tags.update((list) => [...list, cleaned]);
    }
    this.tagDraft.set('');
    this.tagError.set(null);
  }

  protected removeTag(tag: string): void {
    this.tags.update((list) => list.filter((item) => item !== tag));
  }

  protected onSubmit(): void {
    // Capture pending tag if user typed one without hitting Add
    if (this.tagDraft().trim()) {
      this.addTag();
      if (this.tagError()) return;
    }

    const rawTitle = this.form.controls.title.value.trim();
    if (!rawTitle || this.form.invalid) {
      this.form.controls.title.setErrors({ required: true });
      this.form.markAllAsTouched();
      return;
    }

    this.saving.set(true);
    this.errorMessage.set(null);

    const raw = this.form.getRawValue();
    const dueDateIso = raw.due_date ? new Date(raw.due_date).toISOString() : null;
    const desc = raw.description.trim() ? raw.description.trim() : null;

    const existing = this.task();
    const request$ = existing
      ? this.taskService.updateTask(existing.id, {
          title: rawTitle,
          description: desc,
          status: raw.status,
          priority: raw.priority,
          due_date: dueDateIso,
          tags: this.tags(),
        } satisfies TaskUpdate)
      : this.taskService.createTask({
          title: rawTitle,
          description: desc,
          status: raw.status,
          priority: raw.priority,
          due_date: dueDateIso,
          tags: this.tags(),
        } satisfies TaskCreate);

    request$.subscribe({
      next: (savedTask) => {
        this.saving.set(false);
        this.saved.emit(savedTask);
      },
      error: (err) => {
        this.saving.set(false);
        this.errorMessage.set(parseApiError(err).message);
      },
    });
  }
}
