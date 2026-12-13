import { apiFetch } from './api';

const DB_NAME = 'wealthpulse_offline_db';
const STORE_NAME = 'pending_transactions';

export interface OfflineQueueItem {
  client_tx_id: string;
  owner_user_id: number;
  endpoint: string;
  method: 'POST';
  payload: Record<string, unknown>;
  created_at: string;
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'client_tx_id' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function enqueueOfflineTransaction(item: Omit<OfflineQueueItem, 'client_tx_id' | 'created_at'>): Promise<OfflineQueueItem> {
  const db = await openDB();
  const record: OfflineQueueItem = {
    ...item,
    client_tx_id: crypto.randomUUID(),
    created_at: new Date().toISOString(),
  };
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put({
      ...record,
      payload: { ...record.payload, client_tx_id: record.client_tx_id },
    });
    tx.oncomplete = () => {
      window.dispatchEvent(new Event('offlinequeuechange'));
      resolve(record);
    };
    tx.onerror = () => reject(tx.error);
  });
}

export async function getPendingOfflineTransactions(): Promise<OfflineQueueItem[]> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => resolve(req.result as OfflineQueueItem[]);
    req.onerror = () => reject(req.error);
  });
}

export async function removeOfflineTransaction(client_tx_id: string): Promise<void> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).delete(client_tx_id);
    tx.oncomplete = () => {
      window.dispatchEvent(new Event('offlinequeuechange'));
      resolve();
    };
    tx.onerror = () => reject(tx.error);
  });
}

export async function syncOfflineQueue(): Promise<{ synced: number; failed: number }> {
  if (!navigator.onLine) return { synced: 0, failed: 0 };
  const items = await getPendingOfflineTransactions();
  const currentUser = await apiFetch<{ id: number }>('/auth/me');
  const userItems = items.filter((item) => item.owner_user_id === currentUser.id);
  let synced = 0;
  let failed = 0;
  for (const item of userItems) {
    try {
      await apiFetch(item.endpoint, {
        method: item.method,
        body: JSON.stringify(item.payload),
      });
      await removeOfflineTransaction(item.client_tx_id);
      synced += 1;
    } catch {
      failed += 1;
    }
  }
  return { synced, failed };
}
