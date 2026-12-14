const $ = (id) => document.getElementById(id);
const session = crypto.randomUUID();
const number = new Intl.NumberFormat();
const format = (value, fn) => value == null ? '—' : fn(value);
const count = (value) => format(value, (n) => number.format(n));
const ms = (value) => format(value, (n) => n.toFixed(2) + ' ms');
const money = (value) => format(value, (n) => '$' + n.toFixed(6));
const get = async (path) => (await fetch(path)).json();
const examples = {
  initial: 'How do I access the staging Kubernetes cluster?',
  paraphrase: 'How do I gain access to the staging Kubernetes cluster?',
  unrelated: 'What is the password reset procedure?',
  dynamic: 'What is the current time?',
};
function pill(id, label, state) {
  $(id).textContent = label;
  $(id).className = 'pill ' + state;
}
async function refreshStatus() {
  try {
    const health = await get('/health');
    pill('api', 'API reachable', 'good');
    pill('redis', health.redis ? 'Redis connected' : 'Redis unavailable', health.redis ? 'good' : 'bad');
    pill('phoenix', health.observability ? 'Phoenix connected' : 'Phoenix unavailable', health.observability ? 'good' : 'bad');
    pill('mode', health.provider_mode.toUpperCase() + ' provider', health.provider_mode);
  } catch {
    pill('api', 'API unavailable', 'bad');
    pill('redis', 'Redis unknown', '');
    pill('phoenix', 'Phoenix unknown', '');
    pill('mode', 'Provider unknown', '');
  }
}
async function refreshMetrics() {
  const m = await get('/api/metrics').catch(() => ({}));
  $('query-count').textContent = count(m.total_queries);
  $('hit-rate').textContent = format(m.cache_hit_rate, (n) => (n * 100).toFixed(1) + '%');
  $('cost-saved').textContent = money(m.estimated_cost_saved_usd_sum);
  $('latency-saved').textContent = ms(m.estimated_latency_saved_ms_sum);
  $('tokens-saved').textContent = count(m.tokens_saved_sum);
}
function addMessage(kind, text) {
  $('intro')?.remove();
  const p = document.createElement('p');
  p.className = kind;
  p.textContent = text;
  $('history').append(p);
  $('history').scrollTop = $('history').scrollHeight;
}
function inspect(data) {
  const state = data.cache_status;
  pill('badge', state === 'error' ? 'ERROR' : 'CACHE ' + state.toUpperCase(), state);
  const fields = [
    ['Total latency', ms(data.latency_ms)], ['Embedding', ms(data.embedding_latency_ms)],
    ['Redis search', ms(data.redis_lookup_latency_ms)],
    ['Cosine similarity', format(data.similarity, (n) => n.toFixed(5))],
    ['Input tokens', count(data.input_tokens)], ['Output tokens', count(data.output_tokens)],
    [data.cost_basis === 'configured_pricing_estimate' ? 'Estimated API charge' : 'External API charge',
      money(data.cost_usd)],
    ['Estimated API savings', money(data.estimated_cost_saved_usd)],
    ['Infrastructure cost', data.infrastructure_cost_usd == null ? 'Unmeasured' : money(data.infrastructure_cost_usd)],
    ['Estimated latency saved', ms(data.estimated_latency_saved_ms)], ['Bypass reason', data.bypass_reason || '—'],
  ];
  $('details').replaceChildren(...fields.map(([label, value]) => {
    const row = document.createElement('div');
    const dt = document.createElement('dt');
    const dd = document.createElement('dd');
    dt.textContent = label;
    dd.textContent = value;
    row.append(dt, dd);
    return row;
  }));
  $('trace-id').textContent = data.trace_id || 'Trace unavailable';
  $('trace-link').hidden = !data.trace_url;
  if (data.trace_url) $('trace-link').href = data.trace_url;
  const spans = data.spans || [];
  const end = Math.max(0.001, ...spans.map((span) => span.start_ms + span.duration_ms));
  const byId = new Map(spans.map((span) => [span.span_id, span]));
  $('waterfall').replaceChildren(...spans.map((span) => {
    const li = document.createElement('li');
    li.className = 'span';
    let parent = byId.get(span.parent_span_id);
    let depth = 0;
    while (parent) {
      depth += 1;
      parent = byId.get(parent.parent_span_id);
    }
    li.style.setProperty('--depth', depth);
    const label = document.createElement('span');
    label.className = 'span-label';
    label.textContent = (depth ? '↳ ' : '') + span.name;
    const track = document.createElement('span');
    track.className = 'track';
    track.setAttribute('aria-hidden', 'true');
    const bar = document.createElement('span');
    bar.className = 'bar';
    bar.style.left = (span.start_ms / end * 100) + '%';
    bar.style.width = (span.duration_ms / end * 100) + '%';
    track.append(bar);
    const duration = document.createElement('span');
    duration.className = 'duration';
    duration.textContent = ms(span.duration_ms);
    li.append(label, track, duration);
    return li;
  }));
}
document.querySelectorAll('[data-example]').forEach((button) => {
  button.addEventListener('click', () => {
    const example = button.dataset.example;
    $('message').value = examples[example] || examples.initial;
    $('refresh').checked = example === 'refresh';
    $('chat').requestSubmit();
  });
});
$('chat').addEventListener('submit', async (event) => {
  event.preventDefault();
  if ($('send').disabled) return;
  const message = $('message').value.trim();
  if (!message) return;
  const force_refresh = $('refresh').checked;
  $('send').disabled = true;
  $('feedback').textContent = 'Running request…';
  addMessage('user', message);
  try {
    const response = await fetch('/api/chat', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({message, session_id: session, force_refresh}),
    });
    const data = await response.json();
    if (!data.cache_status) throw new Error('Unexpected response');
    inspect(data);
    addMessage(response.ok ? 'answer' : 'error', data.response);
    $('feedback').textContent = response.ok ? '' : 'Request failed';
  } catch {
    inspect({cache_status: 'error'});
    $('feedback').textContent = 'Could not reach the API';
    addMessage('error', 'Could not reach the API. Try again.');
  } finally {
    $('send').disabled = false;
    await Promise.all([refreshMetrics(), refreshStatus()]);
  }
});
refreshMetrics();
refreshStatus();
setInterval(refreshStatus, 15000);
