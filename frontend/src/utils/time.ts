const HAS_TZ = /(Z|[+-]\d{2}:?\d{2})$/;

/**
 * Turn whatever the backend / sniffer sends into a Date.
 *  - numbers are epoch seconds (live websocket messages)
 *  - strings without a timezone are UTC (the DB stores naive UTC)
 */
export function toDate(value: string | number | undefined | null): Date | null {
  if (value === undefined || value === null || value === '') return null;
  let d: Date;
  if (typeof value === 'number') {
    d = new Date(value < 1e12 ? value * 1000 : value);
  } else if (/^\d+(\.\d+)?$/.test(value)) {
    const n = parseFloat(value);
    d = new Date(n < 1e12 ? n * 1000 : n);
  } else {
    d = new Date(HAS_TZ.test(value) ? value : `${value}Z`);
  }
  return isNaN(d.getTime()) ? null : d;
}
