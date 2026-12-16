import React, { useEffect, useRef } from 'react';
import { Info, X, ExternalLink } from 'lucide-react';
import { getDefinition, displayMetric, references } from './metricDefinitions';

export function MetricHelp({ metric, scope = 'both', onInfo }) {
  return <button type="button" className="metric-info-button" aria-label={`How ${displayMetric(metric)} is calculated`} title={`Formula and reference: ${displayMetric(metric)}`} aria-haspopup="dialog" onClick={event => { event.preventDefault(); event.stopPropagation(); onInfo({ metric, scope }); }}><Info size={15} aria-hidden="true" /></button>;
}
export function MetricLabel({ metric, scope = 'both', onInfo, children }) {
  return <span className="metric-label"><span>{children ?? displayMetric(metric)}</span><MetricHelp metric={metric} scope={scope} onInfo={onInfo}/></span>;
}
const value = x => x == null ? 'Undefined' : Number(x).toFixed(6);
function Formula({ children }) { return <pre className="metric-formula">{children}</pre>; }

function Uncertainty({ metric, design, reps, scope, mode }) {
  if (design === 'record-strat') return <><h4>Original sampling-stratum estimates</h4><Formula>{'pᵢⱼ = Σₕ (Sₕ/ΣSₕ) × nₕᵢⱼ/nₕ\nCI = [2.5th, 97.5th percentile] across within-stratum bootstrap replicates'}</Formula><p>Sₕ is the original stratum population size, nₕ its sample count and nₕᵢⱼ its mapped/reference paired count. Original strata need not be mapped classes. Intervals resample paired observations or complete spatial blocks nested within strata, retaining population sizes. At least two observations or blocks per stratum are required; no finite-population correction is applied.</p></>;
  if (mode === 'change') return <p>Temporal outputs have no confidence intervals in this release.</p>;
  const all = metric === 'Confidence intervals';
  const normalMetrics = ['Overall accuracy', 'User accuracy', 'Producer accuracy', 'Adjusted proportion', 'Adjusted area', 'Commission error', 'Omission error'];
  const isAnalytical = normalMetrics.includes(metric);
  return <>
    {(all || isAnalytical) && <>
      {(all || design === 'srs') && <><h4>Unweighted analytical intervals</h4><p>Wilson score intervals use z = 1.95996398454. For overall accuracy, θ = OA and n = N; for user accuracy, θ = UAᵢ and n = rᵢ; for producer accuracy, θ = PAᵢ and n = cᵢ; for adjusted proportion, θ = Cᵢ and n = N.</p><Formula>{'den = 1 + z²/n\ncentre = (θ + z²/(2n)) / den\nhalf-width = z √[θ(1 − θ)/n + z²/(4n²)] / den\nCI = [max(0, centre − half-width), min(1, centre + half-width)]'}</Formula></>}
      {(all || design === 'strat') && <><h4>Stratified analytical intervals</h4><p>The app uses a normal approximation, clipped to [0, 1]. With aᵢⱼ = nᵢⱼ/rᵢ and independent map-class strata, its variance contributions and approximations are:</p><Formula>{'vᵢⱼ = Wᵢ² aᵢⱼ(1 − aᵢⱼ)/(rᵢ − 1)\nVar(OA) = ∑ᵢ vᵢᵢ\nVar(Cⱼ) = ∑ᵢ vᵢⱼ\nVar(UAᵢ) = UAᵢ(1 − UAᵢ)/(rᵢ − 1)\nVar(PAⱼ) ≈ [(1 − PAⱼ)²vⱼⱼ + PAⱼ²∑ᵢ≠ⱼ vᵢⱼ] / Cⱼ²\nCI = [max(0, θ − z√Var(θ)), min(1, θ + z√Var(θ))]'}</Formula><p>These are the app’s implemented approximations; the producer-accuracy expression uses separate cell variance terms. No finite-population correction is applied. A sampled positive-weight stratum with rᵢ ≤ 1 makes its variance undefined. Boundary proportions can give zero-width normal intervals.</p></>}
      <p>Commission and omission error intervals reverse their corresponding accuracy bounds: [1 − upper, 1 − lower]. Adjusted-area bounds equal A times the adjusted-proportion bounds.</p>
    </>}
    {(all || !isAnalytical) && <><h4>Optional percentile bootstrap</h4><Formula>{'CI₉₅ = [quantile₀.₀₂₅(θ*), quantile₀.₉₇₅(θ*)]'}</Formula><p>For unweighted data, each replicate draws N counts from a multinomial distribution with the observed cell probabilities. For stratified data, each row draws rᵢ counts from its observed within-row probabilities, holding population weights fixed. Replicates use seed 42; undefined replicate values are omitted. Analytical intervals take precedence and are not replaced by bootstrap intervals.</p><p>{reps ? `Current setting: ${reps.toLocaleString()} bootstrap replicates.` : 'Current setting: analytical intervals only. Enable bootstrap replicates on Accuracy metrics for additional metric intervals.'} Bootstrap intervals for adjusted area are not separately resampled; its analytical proportion bounds are scaled by A. The matrix bootstrap assumes independent observations, within strata when weighted; spatial blocks are used only in Model comparison.</p></>}
    {!all && !isAnalytical && !reps && <p>This statistic currently has no reported confidence interval.</p>}
  </>;
}

export function MetricInfoDialog({ selection, onClose, data, result, dirty }) {
  const dialogRef = useRef(null);
  useEffect(() => {
    if (selection && !dialogRef.current.open) dialogRef.current.showModal();
    if (!selection && dialogRef.current.open) dialogRef.current.close();
  }, [selection]);
  const key = selection?.metric;
  const definition = key && getDefinition(key);
  const comparison = key && (/^Model [AB] — /.test(key) || ['model_a','model_b','difference','mcnemar_p','model_a_ci','difference_ci','method'].includes(key));
  const planner = ['Recommended n','Total n','Anticipated SE','95% margin'].includes(key);
  const matrix = !comparison && !planner && key !== 'Confidence intervals';
  const resolved = { 'Quantity component': 'Quantity', 'Exchange + shift': 'Allocation' }[key] || key;
  const scope = selection?.scope;
  const uncertainty = key === 'Confidence intervals' || (matrix && key !== 'Validation / transition count');
  const refIDs = definition ? [...new Set([...definition.refs, ...(uncertainty && data.mode !== 'change' ? ['wilson','olofsson','bootstrap'] : [])])] : [];
  return <dialog ref={dialogRef} className="metric-dialog" aria-labelledby="metric-dialog-title" onClose={onClose} onClick={event => { if (event.target === dialogRef.current) { const r = dialogRef.current.getBoundingClientRect(); if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialogRef.current.close(); } }}>
    {definition && <><div className="metric-dialog-header"><div><div className="eyebrow">CALCULATION & REFERENCE</div><h2 id="metric-dialog-title">{displayMetric(key)}</h2></div><button type="button" className="metric-dialog-close" aria-label="Close metric information" onClick={() => dialogRef.current.close()} autoFocus><X size={20}/></button></div>
    <div className="metric-dialog-body"><p className="metric-description">{definition.description}</p>
      <section><h3>Formula</h3>{definition.classFormula ? <>{scope !== 'class' && <><h4>Overall</h4><Formula>{definition.formula}</Formula></>}{scope !== 'overall' && <><h4>Class i</h4><Formula>{definition.classFormula}</Formula></>}</> : <Formula>{definition.formula}</Formula>}{definition.notes && <p>{definition.notes}</p>}</section>
      {(matrix || key === 'Confidence intervals' || /^Model [AB] — /.test(key)) && <section><h3>Symbols and matrix construction</h3><p>Rows represent {data.mode === 'change' && !comparison ? 'T1 classes; columns represent T2 classes' : 'mapped classes; columns represent reference classes'}. All sums run over the K input classes unless a subset is stated.</p><dl className="metric-symbols"><dt>nᵢⱼ; N</dt><dd>Observed cell count; N = ∑ᵢⱼ nᵢⱼ is the total sample count.</dd><dt>rᵢ; cᵢ</dt><dd>Raw row and column sample totals.</dd><dt>Wᵢ</dt><dd>Mapped population weight for row i divided by the sum of all mapped population weights.</dd><dt>pᵢⱼ</dt><dd>Unweighted: nᵢⱼ/N. Stratified: Wᵢ × nᵢⱼ/rᵢ (zero for a zero-weight empty stratum).</dd><dt>Rᵢ; Cᵢ</dt><dd>Row and column proportions: Rᵢ = ∑ⱼ pᵢⱼ; Cᵢ = ∑ⱼ pⱼᵢ.</dd><dt>Dᵢ; OA</dt><dd>Diagonal proportion Dᵢ = pᵢᵢ; OA = ∑ᵢ Dᵢ.</dd><dt>qᵢ; eᵢ; sᵢ</dt><dd>Class quantity, exchange and shift: qᵢ = |Cᵢ−Rᵢ|; eᵢ = 2∑ⱼ≠ᵢ min(pᵢⱼ,pⱼᵢ); sᵢ = max(0,Cᵢ+Rᵢ−2Dᵢ−qᵢ−eᵢ).</dd><dt>A; |S|</dt><dd>Total map area in user-supplied units; number of classes with a defined value in a macro average.</dd></dl><p>Undefined divisions are displayed as dashes. Proportions shown as percentages are multiplied by 100; statistical tables and CSV files retain proportions. Adjusted area retains the supplied area units.</p></section>}
      {matrix && <section><h3>Current analysis</h3>{dirty || !result ? <p>Run analysis to see current values. Formulas remain available while inputs are being edited.</p> : <><p>{data.design === 'record-strat' ? 'Original-stratum weighting: the joint proportions combine within-stratum paired counts using their population sizes.' : data.design === 'strat' ? 'Stratified: the joint proportions use the mapped population weights.' : 'Unweighted: the joint proportions use raw counts divided by N.'} N = {result.samples.toLocaleString()}.</p>{scope !== 'class' && result.overall[resolved] != null && <p><b>Overall estimate: {value(result.overall[resolved])}</b></p>}{key === 'Validation / transition count' ? <Formula>{`N = sum of all input matrix counts = ${result.samples}`}</Formula> : <div className="tablewrap"><table><caption>Proportions used in this calculation</caption><thead><tr><th>Class</th><th>Rᵢ</th><th>Cᵢ</th><th>Dᵢ</th>{scope !== 'overall' && result.class_metrics[resolved] && <th>Metric</th>}</tr></thead><tbody>{data.names.map((name,i)=><tr key={name}><th>{name}</th><td>{value(result.row_proportion[i])}</td><td>{value(result.column_proportion[i])}</td><td>{value(result.matrix[i][i])}</td>{scope !== 'overall' && result.class_metrics[resolved] && <td>{value(result.class_metrics[resolved][i])}</td>}</tr>)}</tbody></table></div>}</>}</section>}
      {uncertainty && <section><h3>Confidence intervals in this app</h3><Uncertainty metric={resolved} design={data.design} reps={data.reps} scope={scope} mode={data.mode}/></section>}
      <section><h3>References</h3><ul className="metric-references">{refIDs.map(id=><li key={id}><a href={references[id].url} target="_blank" rel="noreferrer">{references[id].title}<ExternalLink size={12} aria-hidden="true"/></a></li>)}</ul><p className="metric-source-note">These formulas document the current toolkit implementation. Application-specific normalisations and approximations are identified above.</p></section>
    </div></>}
  </dialog>;
}
