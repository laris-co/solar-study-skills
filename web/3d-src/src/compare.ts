import type {Samples} from './samples.js';
import type {Photo} from './types.js';
import { simulate, solarNoon } from './model.js';

const localDate = (iso: string) => {
  const [year, month, day] = iso.split('-').map(Number);
  return new Date(year, month - 1, day);
};


type Slot = {minute: number; measured: number; modeled: number};
type Power = 'measured' | 'modeled';
function weightedCentroid(rows: Slot[], key: Power) {
  const total = rows.reduce((sum, row) => sum + row[key], 0);
  return total > 0 ? rows.reduce((sum, row) => sum + row.minute * row[key], 0) / total : NaN;
}

/** Compare measurements and the geometry model over exactly the same 5-minute slots. */
export function computeComparison(samples: Samples, photo: Photo = 2, heading = 0) {
  const days = samples.days;
  return days.map(day => {
    const date = localDate(day.date);
    const noon = solarNoon(date);
    const rows = day.points.map(([minute, measured]) => ({
      minute,
      measured: Math.max(0, Number(measured) || 0),
      modeled: Math.max(0, Number(simulate(date, minute, photo, heading)) || 0),
    }));
    const morning = rows.filter(row => row.minute < noon);
    const afternoon = rows.filter(row => row.minute >= noon);
    const sum = (set: Slot[], key: Power) => set.reduce((total, row) => total + row[key], 0);
    const measuredTotal = sum(rows, 'measured');
    const modeledTotal = sum(rows, 'modeled');
    const measuredAfternoon = measuredTotal > 0 ? sum(afternoon, 'measured') / measuredTotal : NaN;
    const modeledAfternoon = modeledTotal > 0 ? sum(afternoon, 'modeled') / modeledTotal : NaN;
    const first = rows.at(0)?.minute;
    const last = rows.at(-1)?.minute;
    const beforeSpan = first !== undefined ? noon - first : 0;
    const afterSpan = last !== undefined ? last - noon : 0;
    let coverage = 'no daytime samples';
    if (morning.length && afternoon.length) {
      coverage = beforeSpan >= 240 && afterSpan >= 240 ? 'broad span' :
        beforeSpan >= 120 && afterSpan >= 120 ? 'usable partial' : 'short partial';
    } else if (rows.length) coverage = 'one-sided partial';
    return {
      date: day.date,
      noon,
      measuredAfternoon,
      modeledAfternoon,
      difference: Number.isFinite(measuredAfternoon) && Number.isFinite(modeledAfternoon)
        ? measuredAfternoon - modeledAfternoon : NaN,
      measuredCentroidShift: weightedCentroid(rows, 'measured') - noon,
      modeledCentroidShift: weightedCentroid(rows, 'modeled') - noon,
      coverage,
      samples: rows.length,
      duplicatesCollapsed: day.duplicatesCollapsed || 0,
      missingPv: day.missingPv || 0,
    };
  });
}


export type ComparisonRow = ReturnType<typeof computeComparison>[number];
