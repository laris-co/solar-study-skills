import {computeComparison, type ComparisonRow} from '../compare.js';
import type {Samples} from '../samples.js';
import type {Photo} from '../types.js';

const pct = (value: number) => Number.isFinite(value) ? `${Math.round(value * 100)}%` : '—';
const mins = (value: number) => Number.isFinite(value) ? `${value >= 0 ? '+' : '−'}${Math.abs(Math.round(value))}m` : '—';
const clock = (value: number) => `${String(Math.floor(value / 60)).padStart(2, '0')}:${String(Math.round(value) % 60).padStart(2, '0')}`;

function rowMarkup(row: ComparisonRow) {
  const deltaClass = row.coverage === 'broad span' && Math.abs(row.difference) >= 0.08 ? 'comparison-mismatch' : '';
  return `<tr class="${deltaClass}">
    <td>${row.date.slice(5)}</td>
    <td>${clock(row.noon)}</td>
    <td>${row.samples}</td>
    <td>${row.coverage}</td>
    <td>${pct(1 - row.measuredAfternoon)} / ${pct(row.measuredAfternoon)}</td>
    <td>${pct(1 - row.modeledAfternoon)} / ${pct(row.modeledAfternoon)}</td>
    <td>${mins(row.measuredCentroidShift)}</td>
    <td>${mins(row.modeledCentroidShift)}</td>
  </tr>`;
}

export function renderComparison(container: HTMLElement, samples: Samples, photo: Photo = 2, heading = 0) {
  const rows = computeComparison(samples, photo, heading);
  const full = rows.filter(row => row.coverage === 'broad span' && Number.isFinite(row.difference));
  const shifted = full.filter(row => row.measuredCentroidShift >= 15 && row.measuredCentroidShift <= 80);
  const mismatches = full.filter(row => Math.abs(row.difference) >= 0.08);
  const partial = rows.length - full.length;
  container.innerHTML = `
    <div class="comparison-heading">
      <div><strong>Measured vs simple geometry</strong><br><small>Photo ${photo}; photo-top bearing ${Math.round(heading)}°</small></div>
      <span class="comparison-count">${full.length} broad-span days</span>
    </div>
    <div class="table-scroll"><table class="comparison-table">
      <thead><tr><th>Date</th><th>Solar noon</th><th>Bins</th><th>Coverage</th><th>Measured M / A</th><th>Model M / A</th><th>Measured centroid</th><th>Model centroid</th></tr></thead>
      <tbody>${rows.map(rowMarkup).join('')}</tbody>
    </table></div>
    <p class="comparison-note"><strong>What this says:</strong>
      ${shifted.length} of ${full.length} broad-span days have a measured output centroid 15–80 minutes after solar noon. This re-analysis ${shifted.length === 7 && full.length === 8 ? 'reproduces' : '<strong>does not reproduce</strong>'} the earlier “7 of 8” observation.
      ${mismatches.length ? `On ${mismatches.length} broad-span day${mismatches.length === 1 ? '' : 's'}, the measured afternoon share differs from this geometry-only model by at least 8 percentage points; the modeled neighbour/tree shade does not explain those data well.` : 'The broad morning/afternoon shares are close, but this does not validate the assumed obstacle sizes.'}
      ${partial} day${partial === 1 ? ' is' : 's are'} partial or absent and should not be used to infer asymmetry.
      Weather, curtailment, load, inverter/string behaviour, and the unknown true roof bearing are not separated here, so this comparison cannot attribute a hardware cause.</p>
    <p class="comparison-method"><strong>Method:</strong> duplicate polls are collapsed to median 5-minute <code>pv_kw</code> bins. The model is evaluated only at those same timestamps, then each side of computed solar noon is summed. Centroid is energy-weighted time relative to solar noon. A broad span reaches at least four hours on either side of noon; it does not mean every bin is present. Gaps are omitted on both sides of the comparison, not filled. Absolute model yield is not fitted.</p>`;
  return rows;
}
