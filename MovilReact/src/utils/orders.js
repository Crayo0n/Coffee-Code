const BUSY_STATUSES = new Set(['busy', 'ocupada', 'ocupado']);

export const isTableBusy = (table) => BUSY_STATUSES.has(
  String(table?.status || '').trim().toLowerCase(),
);

export const getTableNumber = (order) => (
  order?.mesa?.number ?? order?.table_number ?? order?.table_id ?? '—'
);

export const getItemQuantity = (item) => Number(item?.quantity ?? item?.cantidad ?? 0);

export const getProductPrice = (item) => Number(
  item?.producto?.price ?? item?.producto?.precio ?? item?.price ?? item?.precio ?? 0,
);

export const calculateOrderTotal = (order) => (
  Array.isArray(order?.detalles)
    ? order.detalles.reduce(
      (sum, item) => sum + (getProductPrice(item) * getItemQuantity(item)),
      0,
    )
    : Number(order?.total || 0)
);
