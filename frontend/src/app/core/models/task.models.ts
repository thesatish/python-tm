export type TaskStatus = 'todo' | 'in_progress' | 'done' | 'cancelled';
export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent';
export type TaskSortField = 'created_at' | 'updated_at' | 'due_date' | 'priority' | 'title';
export type SortOrder = 'asc' | 'desc';

export interface Task {
  id: string;
  owner_id: string;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  tags: string[];
  is_archived: boolean;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskCreate {
  title: string;
  description?: string | null;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date?: string | null;
  tags?: string[];
}

export interface TaskUpdate {
  title?: string;
  description?: string | null;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date?: string | null;
  tags?: string[];
  is_archived?: boolean;
}

export interface TaskStats {
  total: number;
  archived: number;
  overdue: number;
  by_status: Record<TaskStatus, number>;
  by_priority: Record<TaskPriority, number>;
}

export interface TaskQueryParams {
  status?: TaskStatus | '';
  priority?: TaskPriority | '';
  tag?: string;
  search?: string;
  is_archived?: boolean | null;
  sort_by?: TaskSortField;
  sort_order?: SortOrder;
  page?: number;
  page_size?: number;
}
