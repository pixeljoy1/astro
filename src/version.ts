export const VERSION = 'v1.24';
// Set when the site is built, which happens on every publish. India time.
const now = new Date(), f = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', ...o }).format(now);
export const STAMP = { iso: now.toISOString(), text: `${f({ day: 'numeric', month: 'short', year: 'numeric' })}, ${f({ hour: '2-digit', minute: '2-digit', hour12: false })} IST` };
