import { HttpErrorResponse } from '@angular/common/http';
import { ApiErrorEnvelope } from '../models/api.models';

export interface ParsedApiError {
  message: string;
  fieldErrors: Record<string, string>;
  code?: string;
  status: number;
}

export function parseApiError(err: unknown): ParsedApiError {
  if (!(err instanceof HttpErrorResponse)) {
    return {
      message: 'Something went wrong. Please try again.',
      fieldErrors: {},
      status: 0,
    };
  }

  if (err.status === 0) {
    return {
      message: 'Unable to reach the API server. Make sure FastAPI is running on port 8000.',
      fieldErrors: {},
      status: 0,
    };
  }

  const envelope = err.error as Partial<ApiErrorEnvelope> | null;
  const body = envelope?.error;
  const fieldErrors: Record<string, string> = {};

  if (Array.isArray(body?.details)) {
    for (const detail of body.details) {
      if (detail?.field && detail?.message) {
        fieldErrors[detail.field] = detail.message.replace(/^Value error,\s*/i, '');
      }
    }
  }

  const firstFieldMsg = Object.values(fieldErrors)[0];
  return {
    message:
      body?.message && body.message !== 'Request validation failed.'
        ? body.message
        : firstFieldMsg || body?.message || err.message || 'Request failed.',
    fieldErrors,
    code: body?.code,
    status: err.status,
  };
}
