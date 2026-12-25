// 127.0.0.1 and not localhost: Windows tries IPv6 first and waits two seconds before giving up.
export const API_URL = process.env.API_URL ?? 'http://127.0.0.1:8000';
