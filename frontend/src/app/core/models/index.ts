export interface User {
  id: string;
  email: string;
  display_name: string;
  avatar_url: string | null;
  role: 'admin' | 'user';
}

export interface Video {
  id: string;
  source_url: string;
  category_id: number;
  summary: string;
  duration_seconds: number;
  size_bytes: number;
  created_at: string;
  signed_url: string | null;
}

export interface Book {
  id: string;
  title: string;
  author: string;
  amazon_url: string | null;
  created_at: string;
}

export interface Category {
  id: number;
  code: string;
  display_name: string;
  icon_class: string;
  sort_order: number;
}

export interface Job {
  id: string;
  type: 'single' | 'batch';
  status: 'pending' | 'processing' | 'completed' | 'failed' | 'cancelled';
  total_items: number;
  completed_items: number;
  failed_items: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface JobItem {
  id: string;
  source_url: string;
  status: string;
  attempts: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface AllowedUser {
  email: string;
  role: string;
  is_active: boolean;
  added_at: string;
  added_by_email: string | null;
  revoked_at: string | null;
}
