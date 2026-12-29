import { Component, inject } from '@angular/core';
import { ToastService } from '../../../core/services/toast.service';

@Component({
  selector: 'app-toast-container',
  template: `
    <div class="toast-stack" aria-live="polite" aria-atomic="true">
      @for (toast of toastService.toasts(); track toast.id) {
        <div class="toast" [class]="'toast toast-' + toast.variant" role="status">
          <span class="toast-dot"></span>
          <span class="toast-msg">{{ toast.message }}</span>
          <button
            type="button"
            class="toast-close"
            (click)="toastService.dismiss(toast.id)"
            aria-label="Dismiss notification"
          >
            &times;
          </button>
        </div>
      }
    </div>
  `,
  styles: `
    .toast-stack {
      position: fixed;
      top: 1rem;
      right: 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.55rem;
      z-index: 200;
      width: min(360px, calc(100vw - 2rem));
    }

    .toast {
      display: flex;
      align-items: center;
      gap: 0.6rem;
      padding: 0.72rem 0.9rem;
      border-radius: 10px;
      background: #fff;
      border: 1px solid var(--border);
      box-shadow: var(--shadow-md);
      font-size: 13px;
      color: var(--text);
    }

    .toast-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }

    .toast-success .toast-dot {
      background: var(--success);
    }

    .toast-error .toast-dot {
      background: var(--danger);
    }

    .toast-info .toast-dot {
      background: var(--primary);
    }

    .toast-msg {
      flex: 1;
    }

    .toast-close {
      border: none;
      background: transparent;
      color: var(--text-muted);
      font-size: 18px;
      line-height: 1;
      cursor: pointer;
      padding: 0 0.2rem;

      &:hover {
        color: var(--text);
      }
    }
  `,
})
export class ToastContainer {
  protected readonly toastService = inject(ToastService);
}
