export interface ApiErrorDetailItem {
  field: string;
  message: string;
  type: string;
}

export interface ApiErrorBody {
  code: string;
  message: string;
  details: ApiErrorDetailItem[] | null;
  request_id: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody;
}

export interface PaginationMeta {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  meta: PaginationMeta;
}

export interface MessageResponse {
  message: string;
}
