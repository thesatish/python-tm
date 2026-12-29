import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-confirm-dialog',
  template: `
    <div class="modal-backdrop" (click)="cancelled.emit()">
      <div
        class="modal-panel"
        style="max-width: 420px"
        role="alertdialog"
        aria-modal="true"
        (click)="$event.stopPropagation()"
      >
        <div class="modal-header">
          <h2>{{ title() }}</h2>
          <button type="button" class="btn-icon" (click)="cancelled.emit()" aria-label="Close">
            &times;
          </button>
        </div>
        <div class="modal-body">
          <p class="confirm-text">{{ message() }}</p>
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary" [disabled]="loading()" (click)="cancelled.emit()">
            Cancel
          </button>
          <button type="button" class="btn btn-danger" [disabled]="loading()" (click)="confirmed.emit()">
            @if (loading()) {
              <span class="spinner"></span>
            }
            {{ confirmLabel() }}
          </button>
        </div>
      </div>
    </div>
  `,
  styles: `
    .confirm-text {
      margin: 0;
      color: var(--text-secondary);
      line-height: 1.55;
    }
  `,
})
export class ConfirmDialog {
  readonly title = input.required<string>();
  readonly message = input.required<string>();
  readonly confirmLabel = input('Delete');
  readonly loading = input(false);

  readonly confirmed = output<void>();
  readonly cancelled = output<void>();
}
