/**
 * Extracts a cookie value by name from document.cookie.
 * Primarily used to retrieve the Django 'csrftoken'.
 */
export function getCookie(name: string): string | null {
  if (typeof document === 'undefined') {
    return null;
  }
  const cookies = document.cookie.split(';');
  for (let i = 0; i < cookies.length; i++) {
    const cookie = cookies[i].trim();
    if (cookie.startsWith(`${name}=`)) {
      return decodeURIComponent(cookie.substring(name.length + 1));
    }
  }
  return null;
}

export function getCsrfToken(): string | null {
  return getCookie('csrftoken');
}
