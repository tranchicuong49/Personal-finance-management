export type TransactionType = "income" | "expense";

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface MessageResponse {
  message: string;
}

export interface Category {
  id: number;
  name: string;
  type: TransactionType;
  created_at: string;
}

export interface CategoryCreatePayload {
  name: string;
  type: TransactionType;
}

export interface CategoryUpdatePayload {
  name?: string;
  type?: TransactionType;
}

export interface CategorySeedResponse {
  added_count: number;
  total_count: number;
  items: Category[];
}

export interface Transaction {
  id: number;
  category_id: number;
  wallet_id: number | null;
  recurring_id: number | null;
  amount: string;
  type: TransactionType;
  description: string | null;
  transaction_date: string;
  created_at: string;
}

export interface TransactionListResponse {
  items: Transaction[];
  total: number;
  page: number;
  page_size: number;
}

export interface TransactionCreatePayload {
  category_id: number;
  wallet_id?: number | null;
  amount: string;
  type: TransactionType;
  description?: string | null;
  transaction_date: string;
}

export interface TransactionUpdatePayload {
  category_id?: number;
  wallet_id?: number | null;
  amount?: string;
  type?: TransactionType;
  description?: string | null;
  transaction_date?: string;
}

export interface BalanceResponse {
  total_income: string;
  total_expense: string;
  balance: string;
}

export interface MonthlyStatisticsResponse {
  year: number;
  month: number;
  total_income: string;
  total_expense: string;
  balance: string;
}

export interface CategoryStatisticItem {
  category_id: number;
  category_name: string;
  total_amount: string;
  percentage: string;
}

export interface CategoryStatisticsResponse {
  type: TransactionType;
  total: string;
  items: CategoryStatisticItem[];
}

export type WalletType = "cash" | "bank" | "ewallet" | "credit" | "other";

export interface WalletItem {
  id: number;
  name: string;
  type: WalletType;
  initial_balance: string;
  current_balance: string;
  icon: string | null;
  color: string | null;
  is_archived: boolean;
  created_at: string;
}

export interface WalletListResponse {
  total_balance: string;
  items: WalletItem[];
}

export interface WalletCreatePayload {
  name: string;
  type: WalletType;
  initial_balance?: string;
  icon?: string | null;
  color?: string | null;
}

export interface WalletUpdatePayload {
  name?: string;
  type?: WalletType;
  initial_balance?: string;
  icon?: string | null;
  color?: string | null;
  is_archived?: boolean;
}

export interface WalletTransfer {
  id: number;
  from_wallet_id: number;
  to_wallet_id: number;
  amount: string;
  description: string | null;
  transfer_date: string;
  created_at: string;
}

export interface WalletTransferListResponse {
  items: WalletTransfer[];
  total: number;
  page: number;
  page_size: number;
}

export interface WalletTransferCreatePayload {
  from_wallet_id: number;
  to_wallet_id: number;
  amount: string;
  description?: string | null;
  transfer_date: string;
}
