type Point = [minute: number, kw: number];
type Day = {date: string; points: Point[]; duplicatesCollapsed?: number; missingPv?: number};
export type Samples = {days: Day[]};

function isPoint(value: unknown): value is Point {
  return Array.isArray(value) && value.length === 2 &&
    typeof value[0] === 'number' && Number.isInteger(value[0]) &&
    value[0] >= 0 && value[0] < 1440 &&
    typeof value[1] === 'number' && Number.isFinite(value[1]);
}

function isDay(value: unknown): value is Day {
  return typeof value === 'object' && value !== null &&
    'date' in value && typeof value.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value.date) &&
    'points' in value && Array.isArray(value.points) && value.points.every(isPoint) &&
    (!('duplicatesCollapsed' in value) || Number.isInteger(value.duplicatesCollapsed)) &&
    (!('missingPv' in value) || Number.isInteger(value.missingPv));
}

export function parseSamples(value: unknown): Samples {
  if (typeof value !== 'object' || value === null ||
      !('days' in value) || !Array.isArray(value.days) || !value.days.every(isDay)) {
    throw new Error('Invalid local PV samples');
  }
  return {days: value.days};
}
