import { finalTargets, hourTicks, localClockTime, reachedTarget } from "../chart-logic.js";
import { phaseDurations } from "../live-logic.js";

const WIDTH = 1100;
const HEIGHT = 316;
const PLOT = { left: 62, right: 28, top: 28, bottom: 42 };
const HOUR_TICK_HALF_HEIGHT = 4;
const MAX_POINTS = 500;

const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
})[character]);

function numberOrNull(value) {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function downsample(samples, maximum = MAX_POINTS) {
  if (samples.length <= maximum) return samples;
  const result = [];
  const step = (samples.length - 1) / (maximum - 1);
  for (let index = 0; index < maximum; index += 1) {
    result.push(samples[Math.round(index * step)]);
  }
  return result;
}

function probeChannels(samples) {
  for (let index = samples.length - 1; index >= 0; index -= 1) {
    const channels = samples[index].channels?.filter((channel) => channel.role === "meat");
    if (channels?.length) return channels.map(({ key, label }) => ({ key, label }));
  }
  return [1, 2]
    .filter((probe) => samples.some((sample) => Object.hasOwn(sample, `probe${probe}`)))
    .map((probe) => ({ key: `probe${probe}`, label: `Probe ${probe}` }));
}

function channelValue(sample, key) {
  const channel = sample.channels?.find((item) => item.key === key);
  return channel ? channel.value : sample[key] ?? sample.extra_probes?.[key];
}

function finiteValues(samples, targets, probes) {
  const temperatures = samples.flatMap((sample) => [sample.pit_temp, ...probes.map((probe) => channelValue(sample, probe.key))]).map(numberOrNull).filter((value) => value !== null);
  return [...temperatures, ...targets.map((target) => target.value)];
}

function targetLabelPositions(targets, y) {
  const minimumGap = 22;
  const labels = targets
    .map((target) => ({ target, lineY: y(target.value), labelY: y(target.value) - 8 }))
    .sort((left, right) => left.labelY - right.labelY);
  labels.forEach((label, index) => {
    if (index > 0) label.labelY = Math.max(label.labelY, labels[index - 1].labelY + minimumGap);
  });
  const overflow = labels.at(-1)?.labelY - (HEIGHT - PLOT.bottom - 6);
  if (overflow > 0) labels.forEach((label) => { label.labelY -= overflow; });
  return new Map(labels.map((label) => [label.target.key, label]));
}

function linePath(samples, field, x, y) {
  let drawing = false;
  return samples.map((sample) => {
    const value = numberOrNull(field === "pit_temp" ? sample[field] : channelValue(sample, field));
    if (value === null) {
      drawing = false;
      return "";
    }
    const command = drawing ? "L" : "M";
    drawing = true;
    return `${command}${x(sample.elapsed_seconds).toFixed(1)},${y(value).toFixed(1)}`;
  }).filter(Boolean).join(" ");
}

function donenessPath(points, field, startedAt, x, y) {
  const started = new Date(startedAt).getTime();
  if (!Number.isFinite(started)) return "";
  let drawing = false;
  return points.map((point) => {
    const value = numberOrNull(point[field]);
    const timestamp = new Date(point.ts).getTime();
    if (value === null || !Number.isFinite(timestamp)) {
      drawing = false;
      return "";
    }
    const elapsed = Math.max(0, (timestamp - started) / 1000);
    const command = drawing ? "L" : "M";
    drawing = true;
    return `${command}${x(elapsed).toFixed(1)},${y(value).toFixed(1)}`;
  }).filter(Boolean).join(" ");
}

function elapsedLabel(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours ? `${hours}h ${minutes}m` : `${minutes}m`;
}

function startLabel(startedAtIso) {
  if (!startedAtIso) return "";
  const startedAt = new Date(startedAtIso);
  if (!Number.isFinite(startedAt.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" }).format(startedAt);
}

export function chartMarkup(samples, events, cook, doneness = null) {
  if (!samples.length) return `<section class="board chart-board"><h2 class="hd">Chalked up: this cook</h2><p class="mut">No temperature samples yet.</p></section>`;
  const points = downsample(samples);
  const probes = probeChannels(samples);
  const targets = finalTargets(samples, probes).map((target) => ({
    ...target, reached: reachedTarget(samples, target),
  }));
  const actualDoneness = doneness?.profile && Array.isArray(doneness.actual) && doneness.actual.length
    ? doneness.actual : null;
  const donenessTarget = numberOrNull(doneness?.profile?.done_target) ?? 100;
  const hasDoneness = actualDoneness !== null;
  const startedMillis = new Date(cook.started_at).getTime();
  const donenessElapsed = (point) => {
    const timestamp = new Date(point.ts).getTime();
    return Number.isFinite(startedMillis) && Number.isFinite(timestamp)
      ? Math.max(0, (timestamp - startedMillis) / 1000) : 0;
  };
  const lastElapsed = Math.max(
    1,
    ...samples.map((sample) => Number(sample.elapsed_seconds) || 0),
    ...(actualDoneness || []).map(donenessElapsed),
    ...(doneness?.predicted?.points || []).map(donenessElapsed),
  );
  const values = finiteValues(samples, targets, probes);
  const minTemp = Math.max(0, Math.floor((Math.min(...values, 0) - 10) / 25) * 25);
  const maxTemp = Math.max(100, Math.ceil((Math.max(...values, 100) + 10) / 25) * 25);
  const plotWidth = WIDTH - PLOT.left - PLOT.right;
  const plotHeight = HEIGHT - PLOT.top - PLOT.bottom;
  const x = (elapsed) => PLOT.left + (Math.max(0, Number(elapsed) || 0) / lastElapsed) * plotWidth;
  const y = (temperature) => PLOT.top + ((maxTemp - temperature) / (maxTemp - minTemp)) * plotHeight;
  const donenessMax = Math.max(100, donenessTarget);
  const donenessY = (percent) => PLOT.top + ((donenessMax - percent) / donenessMax) * plotHeight;
  const ticks = Array.from({ length: 5 }, (_, index) => minTemp + ((maxTemp - minTemp) * index) / 4);
  const startupSeconds = cook.startup_duration_seconds ?? (cook.startup_ended_at ? Math.max(0, (new Date(cook.startup_ended_at) - new Date(cook.started_at)) / 1000) : 0);
  const userEvents = events.filter((event) => event.source === "user"
    && Number(event.elapsed_seconds) >= 0
    && Number(event.elapsed_seconds) <= lastElapsed);
  const pinNumber = new Map(userEvents.map((event, index) => [event.id, index + 1]));
  const pins = userEvents.map((event) => {
    const pinX = x(event.elapsed_seconds);
    return `<g aria-label="${escapeHtml(event.title)}"><line class="event-stem" x1="${pinX}" x2="${pinX}" y1="${PLOT.top}" y2="${HEIGHT - PLOT.bottom}"/><circle class="event-pin" cx="${pinX}" cy="${PLOT.top + 17}" r="15"/><text class="event-pin-label" x="${pinX}" y="${PLOT.top + 23}">${pinNumber.get(event.id)}</text></g>`;
  }).join("");
  const pinLegend = userEvents.length === 0 ? "" : `<div class="event-pin-legend">${userEvents.map((event) => `<div class="event-pin-legend-entry"><span class="event-pin-legend-number">${pinNumber.get(event.id)}</span><span>${escapeHtml(event.title)}</span></div>`).join("")}</div>`;
  const grid = ticks.map((tick) => `<line class="chart-grid" x1="${PLOT.left}" x2="${WIDTH - PLOT.right}" y1="${y(tick)}" y2="${y(tick)}"/><text class="chart-axis" x="${PLOT.left - 10}" y="${y(tick) + 5}">${Math.round(tick)}°</text>`).join("");
  const durations = phaseDurations(cook);
  const cooldownStart = cook.cook_ended_at ? durations.startup + durations.cook : null;
  const finalTick = cooldownStart === null ? null : {
    elapsed: cooldownStart,
    label: localClockTime(cook.started_at, cooldownStart),
    x: x(cooldownStart),
  };
  const hours = hourTicks(cook.started_at, lastElapsed)
    .map((tick) => ({ ...tick, x: x(tick.elapsed) }))
    .filter((tick) => tick.x - PLOT.left >= 70
      && WIDTH - PLOT.right - tick.x >= 36
      && (finalTick === null || (tick.elapsed < finalTick.elapsed && finalTick.x - tick.x >= 36)));
  const plotBottom = HEIGHT - PLOT.bottom;
  const donenessAxis = hasDoneness
    ? [0, 25, 50, 75, 100].filter((tick) => tick <= donenessMax)
      .concat(donenessMax > 100 ? [donenessMax] : [])
      .map((tick) => `<text class="doneness-axis" x="${WIDTH - PLOT.right + 10}" y="${donenessY(tick) + 5}">${Math.round(tick)}%</text>`).join("")
    : "";
  const donenessPoints = actualDoneness?.map((point) => ({ ...point, pct: numberOrNull(point.pct) })) || [];
  const predictedPoints = doneness?.predicted?.points || [];
  const donenessMarkup = hasDoneness ? `<line class="doneness-target-line" x1="${PLOT.left}" x2="${WIDTH - PLOT.right}" y1="${donenessY(donenessTarget)}" y2="${donenessY(donenessTarget)}"/><text class="doneness-target-label" x="${WIDTH - PLOT.right - 8}" y="${donenessY(donenessTarget) - 8}">Done</text><path class="doneness-predicted-line" d="${donenessPath(predictedPoints, "doneness", cook.started_at, x, donenessY)}"/><path class="doneness-actual-line" d="${donenessPath(donenessPoints, "pct", cook.started_at, x, donenessY)}"/>` : "";
  const hourGrid = hours.map((tick) => `<line class="chart-hour-tick" x1="${tick.x}" x2="${tick.x}" y1="${plotBottom - HOUR_TICK_HALF_HEIGHT}" y2="${plotBottom + HOUR_TICK_HALF_HEIGHT}"/><text class="chart-hour-label" x="${tick.x}" y="${HEIGHT - 12}">${escapeHtml(tick.label)}</text>`).join("");
  const finalTickMarkup = finalTick === null ? "" : `<line class="chart-hour-tick chart-cooldown-tick" x1="${finalTick.x}" x2="${finalTick.x}" y1="${plotBottom - HOUR_TICK_HALF_HEIGHT}" y2="${plotBottom + HOUR_TICK_HALF_HEIGHT}"/><text class="chart-hour-label chart-cooldown-label${WIDTH - finalTick.x < 70 ? " chart-hour-label-end" : ""}" x="${finalTick.x}" y="${HEIGHT - 12}">${escapeHtml(finalTick.label)}</text>`;
  const targetLabels = targetLabelPositions(targets, y);
  const reachedMarkers = targets.map((target) => target.reached === null ? "" : (() => {
    const reached = target.reached;
    const targetY = y(target.value);
    const doneLabelY = targetLabels.get(target.key).labelY;
    const markerX = x(reached.elapsed);
    const markerY = y(reached.temp);
    const inLastFifteenPercent = markerX >= PLOT.left + plotWidth * 0.85;
    const nearRight = markerX > WIDTH - PLOT.right - 190;
    const sharedLabelX = Math.min(WIDTH - PLOT.right - 8, markerX - 16);
    const labelX = inLastFifteenPercent ? sharedLabelX : markerX + (nearRight ? -10 : 10);
    const labelY = doneLabelY - 22 < PLOT.top ? targetY + 26 : doneLabelY - 22;
    const label = `reached ${Math.round(target.value)}° at ${localClockTime(cook.started_at, reached.elapsed)}`;
    return `<g class="target-reached" aria-label="${escapeHtml(label)}"><circle class="target-marker target-marker-probe-${target.probe}" cx="${markerX}" cy="${markerY}" r="6"/><text class="target-marker-label" x="${labelX}" y="${labelY}" text-anchor="${inLastFifteenPercent || nearRight ? "end" : "start"}">${escapeHtml(label)}</text></g>`;
  })()).join("");
  const targetMarkup = targets.map((target) => {
    const { lineY, labelY } = targetLabels.get(target.key);
    const reachedX = target.reached === null ? null : x(target.reached.elapsed);
    const labelX = reachedX !== null && reachedX >= PLOT.left + plotWidth * 0.85
      ? Math.min(WIDTH - PLOT.right - 8, reachedX - 16)
      : WIDTH - PLOT.right - 8;
    return `<line class="target-line probe-${target.probe}-target" x1="${PLOT.left}" x2="${WIDTH - PLOT.right}" y1="${lineY}" y2="${lineY}"/><text class="target-label probe-${target.probe}-target-label" x="${labelX}" y="${labelY}">P${target.probe} done at ${Math.round(target.value)}°${target.reached === null ? " (not reached)" : ""}</text>`;
  }).join("");
  const donenessLegend = hasDoneness ? '<span class="doneness-key">Doneness</span><span class="doneness-predicted-key">Predicted</span>' : "";
  const currentDoneness = hasDoneness && Number.isFinite(Number(doneness.current_pct)) ? `<span class="doneness-current">Doneness ${Math.round(Number(doneness.current_pct))}%</span>` : "";
  return `<section class="board chart-board">
    <div class="chart-heading"><h2 class="hd">Chalked up: this cook</h2><div class="chart-legend"><span class="pit-key">Pit</span>${probes.map((probe, index) => `<span class="probe-key probe-${index + 1}-key">${escapeHtml(probe.label)}</span>`).join("")}${targets.length === 0 ? "" : '<span class="target-key">Target</span>'}${donenessLegend}${currentDoneness}</div></div>
    <div class="chart-scroll" tabindex="0" aria-label="Temperature chart; scroll horizontally on small screens">
      <svg class="temperature-chart" viewBox="0 0 ${WIDTH} ${HEIGHT}" role="img" aria-label="Pit and probe temperatures over ${elapsedLabel(lastElapsed)}">
        <defs><filter id="chalk-displacement"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="1" seed="7" result="noise"/><feDisplacementMap in="SourceGraphic" in2="noise" scale="2.5"/></filter></defs>
        <rect class="startup-band" x="${PLOT.left}" y="${PLOT.top}" width="${Math.max(0, x(Math.min(startupSeconds, lastElapsed)) - PLOT.left)}" height="${plotHeight}"/>
        ${grid}
        ${hourGrid}
        ${finalTickMarkup}
        ${targetMarkup}
        ${donenessAxis}
        <g class="chalk-lines" filter="url(#chalk-displacement)"><path class="pit-line" d="${linePath(points, "pit_temp", x, y)}"/>${probes.map((probe, index) => `<path class="probe-line probe-${index + 1}" d="${linePath(points, probe.key, x, y)}"/>`).join("")}</g>
        ${donenessMarkup}
        ${reachedMarkers}
        ${pins}
        <text class="chart-axis chart-axis-start" x="${PLOT.left}" y="${HEIGHT - 12}">${escapeHtml(startLabel(cook.started_at))}</text>
      </svg>
    </div>
    ${pinLegend}
  </section>`;
}
