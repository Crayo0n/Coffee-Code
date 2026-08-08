export function getApiErrorMessage(error, fallback = 'Ocurrió un error inesperado.') {
  const detail = error?.response?.data?.detail;

  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item?.msg).filter(Boolean).join('\n') || fallback;
  }

  return error?.userMessage || fallback;
}
