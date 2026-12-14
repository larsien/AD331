const $ = id => document.getElementById(id);
const provider = $('provider');
const model = $('model');
const prompt = $('prompt');
const temperature = $('temperature');
const response = $('response');
const status = $('status');
const usage = $('usage');
const metricIds = ['ttft', 'rate', 'input', 'output', 'elapsed', 'cost'];
let catalog;
let active;
let comparisonKey;
const finals = new Map();

function setStatus(text, error = false) {
  status.textContent = text;
  status.dataset.error = String(error);
}

function setBusy(busy) {
  for (const control of [provider, model, prompt, temperature]) control.disabled = busy;
  $('run').disabled = busy || !catalog;
  $('cancel').disabled = !busy;
}

function formatMetrics(t = {}) {
  const fixed = (value, unit) => value == null ? '—' : `${value.toFixed(1)} ${unit}`;
  return [
    fixed(t.ttft_ms, 'ms'), fixed(t.tokens_per_second, 'tok/s'),
    t.prompt_tokens ?? '—', t.completion_tokens ?? '—',
    fixed(t.elapsed_ms, 'ms'), t.cost_usd == null ? '—' : `$${t.cost_usd}`,
  ];
}

function showMetrics(data) {
  formatMetrics(data).forEach((value, index) => { $(metricIds[index]).textContent = value; });
  usage.textContent = {
    estimated: 'In progress · estimates',
    provider: 'Final · provider-reported usage',
    fixture: 'Final · simulated usage and cost',
  }[data?.usage_status] ?? 'Awaiting a run';
}

function currentKey() {
  return JSON.stringify([prompt.value, Number(temperature.value)]);
}

function showComparison() {
  const rows = comparisonKey === currentKey() ? [...finals.values()] : [];
  $('comparison').replaceChildren(...rows.map(run => {
    const row = document.createElement('tr');
    for (const value of [`${run.provider} / ${run.model}`, ...formatMetrics(run.telemetry)]) {
      row.insertCell().textContent = value;
    }
    return row;
  }));
  $('comparison-table').hidden = !rows.length;
  $('compare-empty').hidden = rows.length > 1;
}

function updateModels() {
  model.replaceChildren(...catalog.models.filter(item => item.provider === provider.value)
    .map(item => new Option(item.id, item.id)));
}

async function initialize() {
  try {
    const result = await fetch('/api/models');
    if (!result.ok) throw Error();
    catalog = await result.json();
    $('mode').textContent = catalog.mode;
    $('mode-detail').textContent = catalog.mode === 'MOCK' ? 'Simulated · no API charges' : 'Official provider APIs';
    const providers = new Set(catalog.models.map(item => item.provider));
    provider.replaceChildren(...[...providers].map(name => new Option(name, name)));
    updateModels();
    setBusy(false);
  } catch {
    setStatus('Gateway catalog unavailable. Reload to retry.', true);
    $('mode').textContent = 'UNAVAILABLE';
  }
}

function stop() {
  if (!active) return;
  const controller = active;
  active = undefined;
  controller.abort();
  setBusy(false);
  setStatus('Cancelled');
  usage.textContent = 'Cancelled · no final accounting';
}

$('cancel').addEventListener('click', stop);
$('reset').addEventListener('click', () => {
  stop();
  prompt.value = '';
  temperature.value = '0.7';
  $('temperature-value').value = temperature.value;
  response.textContent = '';
  finals.clear();
  showComparison();
  showMetrics();
  setStatus('Idle');
});
provider.addEventListener('change', updateModels);
prompt.addEventListener('input', showComparison);
temperature.addEventListener('input', () => {
  $('temperature-value').value = temperature.value;
  showComparison();
});

$('generate').addEventListener('submit', async event => {
  event.preventDefault();
  if (active || !catalog) return;
  const controller = new AbortController();
  const key = currentKey();
  const body = {model: model.value, prompt: prompt.value, temperature: Number(temperature.value)};
  active = controller;
  setBusy(true);
  setStatus('Connecting');
  response.textContent = '';
  showMetrics();
  let final;
  let reader;
  try {
    const result = await fetch('/api/stream', {
      method: 'POST', headers: {'Content-Type': 'application/json', Accept: 'text/event-stream'},
      body: JSON.stringify(body), signal: controller.signal,
    });
    if (!result.ok) {
      const error = await result.json();
      throw Error(`${error.code ?? 'request_failed'} · ${error.message ?? 'The gateway rejected the request.'}`);
    }
    reader = result.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    while (active === controller) {
      const {done, value} = await reader.read();
      if (done || active !== controller) break;
      buffer += decoder.decode(value, {stream: true});
      let boundary;
      while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0, boundary.index).split(/\r?\n/);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        const data = frame.filter(line => line.startsWith('data:')).map(line => line.slice(5).trimStart());
        if (!data.length) continue;
        const payload = JSON.parse(data.join('\n'));
        if (frame.includes('event: error')) throw Error(`${payload.code} · ${payload.message}`);
        if (payload.text) response.append(document.createTextNode(payload.text));
        showMetrics(payload.telemetry);
        if (payload.kind === 'final') final = payload;
        else setStatus('Streaming');
      }
    }
    if (active !== controller) return;
    if (!final) throw Error('interrupted_stream · No final telemetry was received.');
    if (key !== comparisonKey) finals.clear();
    comparisonKey = key;
    finals.set(final.provider, final);
    showComparison();
    setStatus('Complete');
  } catch (error) {
    if (active === controller) {
      setStatus(error.message, true);
      usage.textContent = 'Failed · no final accounting';
    }
  } finally {
    if (reader) await reader.cancel().catch(() => {});
    if (active === controller) {
      active = undefined;
      setBusy(false);
    }
  }
});

initialize();
