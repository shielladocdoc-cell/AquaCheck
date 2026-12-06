(() => {
  const pages = [...document.querySelectorAll('.page')];
  const links = [...document.querySelectorAll('[data-page-link]')];
  const title = document.querySelector('[data-current-title]');
  const sidebar = document.querySelector('.sidebar');
  const titles = {welcome:'Welcome',dashboard:'Dashboard',prediction:'Water Quality Prediction','scenario-lab':'Scenario Lab',results:'Prediction Results',history:'Prediction History',about:'About'};
  const historyKey = 'aquacheck.predictionHistory.v1';
  const parameterLabels = {
    pH: ['pH', 'pH'],
    Temperature_C: ['Temperature', '°C'],
    DO_mg_L: ['Dissolved Oxygen', 'mg/L'],
    EC_uS_cm: ['Electrical Conductivity', 'µS/cm'],
    Nitrate_as_N_mg_L: ['Nitrate as Nitrogen', 'mg/L'],
    Turbidity: ['Turbidity', 'NTU'],
    BOD_mg_L: ['Biochemical Oxygen Demand', 'mg/L']
  };
  let records = loadHistory();

  function showPage(name, updateHash = true) {
    const page = titles[name] ? name : 'dashboard';
    document.body.classList.toggle('welcome-active', page === 'welcome');
    pages.forEach(item => item.classList.toggle('active', item.id === `page-${page}`));
    links.forEach(link => {
      const active = link.dataset.pageLink === page;
      link.classList.toggle('active', active);
      if (active) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    title.textContent = titles[page];
    if (updateHash && location.hash !== `#${page}`) history.pushState(null, '', `#${page}`);
    sidebar.classList.remove('open');
    document.querySelector('.mobile-menu').setAttribute('aria-expanded', 'false');
    window.scrollTo({top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
  }

  links.forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    showPage(link.dataset.pageLink);
  }));
  document.querySelectorAll('[data-go-page]').forEach(button => button.addEventListener('click', () => showPage(button.dataset.goPage)));
  document.querySelector('.mobile-menu').addEventListener('click', () => {
    const open = sidebar.classList.toggle('open');
    document.querySelector('.mobile-menu').setAttribute('aria-expanded', String(open));
  });
  window.addEventListener('hashchange', () => showPage(location.hash.slice(1), false));
  window.addEventListener('popstate', () => showPage(location.hash.slice(1), false));

  const scenarioDefinitions = [
    {key:'pH', label:'pH', unit:'pH', min:0, max:14},
    {key:'Temperature_C', label:'Temperature', unit:'°C', min:-10, max:60},
    {key:'DO_mg_L', label:'Dissolved oxygen', unit:'mg/L', min:0, max:20},
    {key:'EC_uS_cm', label:'Electrical conductivity', unit:'µS/cm', min:0, max:10000},
    {key:'Nitrate_as_N_mg_L', label:'Nitrate as nitrogen', unit:'mg/L', min:0, max:100},
    {key:'Turbidity', label:'Turbidity', unit:'NTU', min:0, max:1000},
    {key:'BOD_mg_L', label:'Biochemical oxygen demand', unit:'mg/L', min:0, max:100}
  ];
  const scenarioInputs = {};
  const scenarioContainer = document.querySelector('#scenario-parameters');
  const scenarioResults = document.querySelector('#scenario-results');
  const scenarioFeedback = document.querySelector('#scenario-feedback');
  const scenarioCompare = document.querySelector('#scenario-compare');

  scenarioDefinitions.forEach((parameter, index) => {
    const row = document.createElement('div');
    row.className = 'scenario-row';
    const label = document.createElement('label');
    label.className = 'scenario-parameter-label';
    label.htmlFor = `scenario-original-${index}`;
    label.innerHTML = `<strong>${parameter.label}</strong><span>${parameter.unit}</span>`;
    const baseline = document.createElement('input');
    baseline.className = 'scenario-number scenario-original';
    baseline.type = 'number';
    baseline.id = `scenario-original-${index}`;
    baseline.step = 'any';
    baseline.placeholder = 'Enter original value';
    baseline.setAttribute('aria-label', `${parameter.label} original measurement (${parameter.unit})`);
    if (parameter.key !== 'Temperature_C') baseline.min = '0';
    if (parameter.key === 'pH') baseline.max = '14';

    const hypothetical = document.createElement('input');
    hypothetical.className = 'scenario-number scenario-hypothetical';
    hypothetical.type = 'number';
    hypothetical.step = 'any';
    hypothetical.placeholder = 'Enter hypothetical value';
    hypothetical.setAttribute('aria-label', `${parameter.label} hypothetical measurement (${parameter.unit})`);
    if (parameter.key !== 'Temperature_C') hypothetical.min = '0';
    if (parameter.key === 'pH') hypothetical.max = '14';
    const slider = document.createElement('input');
    slider.className = 'scenario-slider';
    slider.type = 'range';
    slider.min = String(parameter.min);
    slider.max = String(parameter.max);
    slider.step = 'any';
    slider.value = '0';
    slider.disabled = true;
    slider.setAttribute('aria-label', `${parameter.label} hypothetical adjustment slider (${parameter.unit})`);
    hypothetical.addEventListener('input', () => {
      if (hypothetical.value === '') { slider.disabled = true; return; }
      slider.disabled = false;
      const value = hypothetical.valueAsNumber;
      if (value < Number(slider.min)) slider.min = String(value);
      if (value > Number(slider.max)) slider.max = String(value);
      slider.value = String(value);
    });
    slider.addEventListener('input', () => { hypothetical.value = slider.value; });
    scenarioInputs[parameter.key] = {original:baseline, hypothetical, slider};
    const scenarioControl = document.createElement('div');
    scenarioControl.className = 'scenario-control';
    scenarioControl.append(hypothetical, slider);
    row.append(label, baseline, scenarioControl);
    scenarioContainer.append(row);
  });

  document.querySelector('#scenario-copy').addEventListener('click', () => {
    scenarioDefinitions.forEach(({key}) => {
      const pair = scenarioInputs[key];
      pair.hypothetical.value = pair.original.value;
      pair.hypothetical.dispatchEvent(new Event('input'));
    });
    scenarioFeedback.textContent = 'Original values copied. Adjust any hypothetical measurement, then compare.';
    scenarioFeedback.classList.add('show');
    scenarioResults.hidden = true;
  });

  document.querySelector('#scenario-reset').addEventListener('click', () => {
    scenarioDefinitions.forEach(({key}) => {
      const pair = scenarioInputs[key];
      pair.original.value = '';
      pair.hypothetical.value = '';
      pair.slider.value = '0';
      pair.slider.min = String(scenarioDefinitions.find(item => item.key === key).min);
      pair.slider.max = String(scenarioDefinitions.find(item => item.key === key).max);
      pair.slider.disabled = true;
    });
    scenarioFeedback.textContent = '';
    scenarioFeedback.classList.remove('show');
    scenarioResults.hidden = true;
  });

  function scenarioPayload(which) {
    const payload = {};
    for (const parameter of scenarioDefinitions) {
      const field = scenarioInputs[parameter.key][which];
      if (field.value === '' || !Number.isFinite(field.valueAsNumber)) throw new Error(`Enter a valid ${parameter.label} ${which === 'original' ? 'original' : 'hypothetical'} measurement.`);
      if (parameter.key === 'pH' && (field.valueAsNumber < 0 || field.valueAsNumber > 14)) throw new Error('pH values must be between 0 and 14.');
      if (parameter.key !== 'Temperature_C' && field.valueAsNumber < 0) throw new Error(`${parameter.label} cannot be negative.`);
      payload[parameter.key] = field.valueAsNumber;
    }
    return payload;
  }

  async function scenarioPrediction(payload) {
    const response = await fetch('/predict', {method:'POST', headers:{'Content-Type':'application/json', 'Accept':'application/json'}, body:JSON.stringify(payload)});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'The model could not complete the scenario prediction.');
    if (!['Good','Moderate','Poor'].includes(data.prediction)) throw new Error('The model returned an unexpected classification.');
    return data;
  }

  function renderScenarioResults(original, hypothetical) {
    const originalLabel = document.querySelector('#scenario-original-class');
    const hypotheticalLabel = document.querySelector('#scenario-hypothetical-class');
    originalLabel.textContent = original.prediction;
    hypotheticalLabel.textContent = hypothetical.prediction;
    originalLabel.className = `scenario-class-result class-${original.prediction.toLowerCase()}`;
    hypotheticalLabel.className = `scenario-class-result class-${hypothetical.prediction.toLowerCase()}`;
    const chart = document.querySelector('#scenario-chart');
    const engineeredValues = document.querySelector('#scenario-engineered-values');
    chart.replaceChildren();
    engineeredValues.replaceChildren();
    scenarioDefinitions.forEach(parameter => {
      const originalValue = original.measurements[parameter.key];
      const hypotheticalValue = hypothetical.measurements[parameter.key];
      const low = Math.min(0, originalValue, hypotheticalValue);
      const high = Math.max(1, originalValue, hypotheticalValue);
      const span = high - low || 1;
      const zero = ((0 - low) / span) * 100;
      const chartRow = document.createElement('div');
      chartRow.className = 'scenario-chart-row';
      const title = document.createElement('div');
      title.className = 'scenario-chart-label';
      title.innerHTML = `<strong>${parameter.label}</strong><span>${parameter.unit}</span>`;
      const values = document.createElement('div');
      values.className = 'scenario-bar-set';
      [[originalValue,'Original','scenario-bar-original'],[hypotheticalValue,'Hypothetical','scenario-bar-hypothetical']].forEach(([value, name, barClass]) => {
        const line = document.createElement('div');
        line.className = 'scenario-bar-line';
        const track = document.createElement('div');
        track.className = 'scenario-bar-track';
        const zeroLine = document.createElement('i');
        zeroLine.className = 'scenario-zero-line';
        zeroLine.style.left = `${zero}%`;
        const bar = document.createElement('i');
        bar.className = `scenario-bar ${barClass}`;
        const end = ((value - low) / span) * 100;
        bar.style.left = `${Math.min(zero,end)}%`;
        bar.style.width = `${Math.max(0.7,Math.abs(end-zero))}%`;
        track.append(zeroLine, bar);
        const valueLabel = document.createElement('span');
        valueLabel.className = 'scenario-bar-value';
        valueLabel.textContent = `${name}: ${numberFormat.format(value)} ${parameter.unit}`;
        line.append(track, valueLabel);
        values.append(line);
      });
      const delta = hypotheticalValue - originalValue;
      const deltaLabel = document.createElement('span');
      deltaLabel.className = 'scenario-delta';
      deltaLabel.textContent = `Change ${delta > 0 ? '+' : ''}${numberFormat.format(delta)} ${parameter.unit}`;
      chartRow.append(title, values, deltaLabel);
      chart.append(chartRow);

    });
    [
      ['Estimated_DO_Solubility', 'Estimated DO solubility', 'mg/L'],
      ['Estimated_DO_Saturation', 'Estimated DO saturation', '%']
    ].forEach(([key, label, unit]) => {
      const row = document.createElement('div');
      row.className = 'scenario-reference-row';
      const name = document.createElement('strong');
      name.className = 'scenario-reference-name';
      name.textContent = label;
      const values = document.createElement('div');
      values.className = 'scenario-reference-statuses';
      [[original.engineered_features[key], 'Original'], [hypothetical.engineered_features[key], 'Hypothetical']].forEach(([value, setName]) => {
        const item = document.createElement('span');
        item.className = 'reference-status reference-na';
        item.textContent = `${setName}: ${numberFormat.format(value)} ${unit}`;
        values.append(item);
      });
      row.append(name, values);
      engineeredValues.append(row);
    });
    scenarioResults.hidden = false;
  }

  scenarioCompare.addEventListener('click', async () => {
    scenarioFeedback.classList.remove('show');
    scenarioResults.hidden = true;
    let originalPayload, hypotheticalPayload;
    try {
      originalPayload = scenarioPayload('original');
      hypotheticalPayload = scenarioPayload('hypothetical');
    } catch (error) {
      scenarioFeedback.textContent = error.message;
      scenarioFeedback.classList.add('show');
      return;
    }
    scenarioCompare.disabled = true;
    scenarioCompare.textContent = 'Comparing…';
    try {
      const [original, hypothetical] = await Promise.all([scenarioPrediction(originalPayload), scenarioPrediction(hypotheticalPayload)]);
      renderScenarioResults(original, hypothetical);
      scenarioResults.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block:'start'});
    } catch (error) {
      scenarioFeedback.textContent = error instanceof TypeError ? 'Could not reach the AquaCheck server. Check that Flask is running and try again.' : error.message;
      scenarioFeedback.classList.add('show');
    } finally {
      scenarioCompare.disabled = false;
      scenarioCompare.textContent = 'Compare scenarios';
    }
  });

  const form = document.querySelector('#prediction-form');
  const feedback = document.querySelector('#prediction-feedback');
  const submitButton = form.querySelector('[type="submit"]');
  const inputs = {
    pH: document.querySelector('#ph'),
    Temperature_C: document.querySelector('#temperature'),
    DO_mg_L: document.querySelector('#dissolved-oxygen'),
    EC_uS_cm: document.querySelector('#conductivity'),
    Nitrate_as_N_mg_L: document.querySelector('#nitrate'),
    Turbidity: document.querySelector('#turbidity'),
    BOD_mg_L: document.querySelector('#bod')
  };

  Object.values(inputs).forEach(input => input.addEventListener('input', () => {
    input.setCustomValidity('');
    if (input.value !== '' && !Number.isFinite(input.valueAsNumber)) input.setCustomValidity('Enter a valid number.');
    else if (input.value !== '' && input.validity.rangeUnderflow) input.setCustomValidity('This measurement cannot be negative.');
    else if (input.value !== '' && input.validity.rangeOverflow) input.setCustomValidity('pH must be between 0 and 14.');
  }));

  form.addEventListener('submit', async event => {
    event.preventDefault();
    feedback.classList.remove('show');
    if (!form.reportValidity()) return;
    const payload = Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.valueAsNumber]));
    submitButton.disabled = true;
    submitButton.setAttribute('aria-busy', 'true');
    submitButton.textContent = 'Analyzing…';
    try {
      const response = await fetch('/predict', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
        body: JSON.stringify(payload)
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const fieldErrors = Array.isArray(data.fields)
          ? `Missing: ${data.fields.join(', ')}`
          : data.fields && typeof data.fields === 'object'
            ? Object.entries(data.fields).map(([field, message]) => `${field}: ${message}`).join(' ')
            : '';
        throw new Error([data.error || 'The prediction request could not be completed.', fieldErrors].filter(Boolean).join(' '));
      }
      if (!['Good', 'Moderate', 'Poor'].includes(data.prediction) || !data.measurements) {
        throw new Error('The server returned an unexpected prediction response.');
      }
      const record = {id: `${Date.now()}-${Math.random().toString(36).slice(2)}`, createdAt: new Date().toISOString(), prediction: data.prediction, measurements: data.measurements, disclaimer: data.disclaimer};
      displayResult(record);
      records.unshift(record);
      records = records.slice(0, 30);
      saveHistory();
      renderHistory();
      feedback.textContent = 'Preliminary AquaCheck assessment completed. Review the research-defined category and assessment disclaimer.';
      feedback.classList.add('show');
      showPage('results');
    } catch (error) {
      feedback.textContent = error instanceof TypeError
        ? 'Could not reach the AquaCheck server. Check that Flask is running, then try again.'
        : error.message;
      feedback.classList.add('show');
      feedback.setAttribute('role', 'alert');
    } finally {
      submitButton.disabled = false;
      submitButton.removeAttribute('aria-busy');
      submitButton.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 3v3m0 12v3M3 12h3m12 0h3M5.6 5.6l2.1 2.1m8.6 8.6 2.1 2.1m0-12.8-2.1 2.1m-8.6 8.6-2.1 2.1"/><circle cx="12" cy="12" r="5"/></svg>Predict Water Quality';
    }
  });

  form.addEventListener('reset', () => {
    feedback.classList.remove('show');
    feedback.textContent = '';
    Object.values(inputs).forEach(input => input.setCustomValidity(''));
  });

  function displayResult(record) {
    const empty = document.querySelector('#results-empty');
    const card = document.querySelector('#results-card');
    const classification = document.querySelector('#result-classification');
    const badge = document.querySelector('#result-badge');
    const measurements = document.querySelector('#result-measurements');
    empty.hidden = true;
    card.hidden = false;
    card.dataset.classification = record.prediction.toLowerCase();
    classification.textContent = record.prediction;
    badge.textContent = new Date(record.createdAt).toLocaleString();
    const explanations = {
      Good: 'Good is a research-defined category based on labels in the Mexico dataset; independent field validation is pending. This is not an official agency classification or drinking-water safety certification.',
      Moderate: 'Moderate is a research-defined category based on labels in the Mexico dataset; independent field validation is pending. This is not an official agency classification or drinking-water safety certification.',
      Poor: 'Poor is a research-defined category based on labels in the Mexico dataset; independent field validation is pending. This is not an official agency classification or drinking-water safety certification.'
    };
    document.querySelector('#result-explanation').textContent = explanations[record.prediction];
    measurements.replaceChildren();
    Object.entries(parameterLabels).forEach(([key, [label, unit]]) => {
      const term = document.createElement('dt');
      const value = document.createElement('dd');
      term.textContent = label;
      value.textContent = `${record.measurements[key]} ${unit}`;
      measurements.append(term, value);
    });
    document.querySelector('#result-disclaimer').textContent = 'Experimental Mexico research output only; independent validation is pending. Not an official agency classification or safety certification.';
  }

  function loadHistory() {
    try {
      const parsed = JSON.parse(localStorage.getItem(historyKey) || '[]');
      return Array.isArray(parsed) ? parsed.filter(item => item && ['Good', 'Moderate', 'Poor'].includes(item.prediction) && item.measurements) : [];
    } catch (_) {
      return [];
    }
  }

  function saveHistory() {
    try { localStorage.setItem(historyKey, JSON.stringify(records)); } catch (_) { /* History remains visible for this page session. */ }
  }

  function renderHistory() {
    const body = document.querySelector('#history-table-body');
    const empty = document.querySelector('#history-empty');
    body.querySelectorAll('[data-history-row]').forEach(row => row.remove());
    empty.hidden = records.length > 0;
    records.forEach(record => {
      const row = document.createElement('tr');
      row.dataset.historyRow = '';
      row.dataset.classification = record.prediction;
      const recordId = document.createElement('td');
      recordId.textContent = record.id || '—';
      recordId.className = 'record-id';
      const date = document.createElement('td');
      date.textContent = new Date(record.createdAt).toLocaleString();
      const sample = document.createElement('td');
      sample.textContent = record.location || 'Not provided';
      const measurementCells = Object.entries(parameterLabels).map(([key]) => {
        const cell = document.createElement('td');
        const value = record.measurements[key];
        cell.textContent = value == null ? '—' : String(value);
        return cell;
      });
      const result = document.createElement('td');
      result.textContent = record.prediction;
      result.className = `history-class history-class-${record.prediction.toLowerCase()}`;
      const action = document.createElement('td');
      const view = document.createElement('button');
      view.type = 'button';
      view.className = 'text-link history-view';
      view.textContent = 'View';
      view.addEventListener('click', () => { displayResult(record); showPage('results'); });
      action.append(view);
      row.append(recordId, date, sample, ...measurementCells, result, action);
      body.append(row);
    });
    filterHistory();
    renderRecentPredictions();
  }

  function renderRecentPredictions() {
    const panel = document.querySelector('#recent-predictions');
    if (!panel) return;
    panel.replaceChildren();
    if (!records.length) {
      panel.classList.add('activity-empty');
      const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      icon.setAttribute('viewBox', '0 0 24 24');
      icon.setAttribute('aria-hidden', 'true');
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', 'M4 5h16v15H4zM8 3v4m8-4v4M4 10h16');
      icon.append(path);
      panel.append(icon, document.createTextNode('No predictions recorded yet.'));
      return;
    }
    panel.classList.remove('activity-empty');
    records.slice(0, 3).forEach(record => {
      const item = document.createElement('div');
      item.className = `recent-prediction recent-${record.prediction.toLowerCase()}`;
      const label = document.createElement('strong');
      label.textContent = record.prediction;
      const date = document.createElement('time');
      date.dateTime = record.createdAt;
      date.textContent = new Date(record.createdAt).toLocaleString();
      const view = document.createElement('button');
      view.type = 'button';
      view.className = 'text-link';
      view.textContent = 'View result';
      view.addEventListener('click', () => { displayResult(record); showPage('results'); });
      item.append(label, date, view);
      panel.append(item);
    });
  }

  const search = document.querySelector('#history-search');
  const filter = document.querySelector('#history-filter');
  function filterHistory() {
    const query = search.value.trim().toLowerCase();
    const classification = filter.value;
    let visible = 0;
    document.querySelectorAll('#history-table-body [data-history-row]').forEach(row => {
      const matchesText = row.textContent.toLowerCase().includes(query);
      const matchesClass = classification === 'all' || row.dataset.classification === classification;
      row.hidden = !(matchesText && matchesClass);
      if (!row.hidden) visible += 1;
    });
    const empty = document.querySelector('#history-empty');
    if (records.length) empty.hidden = true;
    const noMatches = document.querySelector('#history-no-matches');
    if (noMatches) noMatches.hidden = visible > 0 || records.length === 0;
  }
  search.addEventListener('input', filterHistory);
  filter.addEventListener('change', filterHistory);

  const datasetLabels = {
    pH: ['pH', 'pH'],
    Temperature_C: ['Temperature', '°C'],
    DO_mg_L: ['Dissolved oxygen', 'mg/L'],
    EC_uS_cm: ['Electrical conductivity', 'µS/cm'],
    Nitrate_as_N_mg_L: ['Nitrate as N', 'mg/L'],
    Turbidity: ['Turbidity', 'NTU'],
    BOD_mg_L: ['Biological oxygen demand', 'mg/L']
  };
  const numberFormat = new Intl.NumberFormat(undefined, {maximumFractionDigits: 2});

  async function loadDashboardData() {
    try {
      const response = await fetch('/api/dashboard', {headers: {'Accept': 'application/json'}});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not load dataset summary.');
      document.querySelector('#average-ph').textContent = displayNumber(data.averages.pH);
      document.querySelector('#average-temperature').textContent = displayNumber(data.averages.Temperature_C);
      document.querySelector('#average-do').textContent = displayNumber(data.averages.DO_mg_L);
      document.querySelector('#observation-count').textContent = numberFormat.format(data.total_observations);
      document.querySelector('#dataset-date-range').textContent = data.date_range.start && data.date_range.end
        ? `${data.date_range.start} to ${data.date_range.end}`
        : 'Sample dates unavailable';
      document.querySelector('#class-chart-total').textContent = `${numberFormat.format(data.total_observations)} classified observations`;
      const total = Object.values(data.class_counts).reduce((sum, count) => sum + count, 0);
      const chart = document.querySelector('#class-chart');
      chart.replaceChildren();
      [['Good', '#45d39b'], ['Moderate', '#f0b94f'], ['Poor', '#ee788b']].forEach(([name, color]) => {
        const count = data.class_counts[name] || 0;
        const percent = total ? (count / total) * 100 : 0;
        document.querySelector(`#class-count-${name.toLowerCase()}`).textContent = `${numberFormat.format(count)} observations · ${percent.toFixed(1)}%`;
        const row = document.createElement('div');
        row.className = 'class-bar-row';
        const label = document.createElement('span');
        label.textContent = name;
        const track = document.createElement('div');
        track.className = 'class-bar-track';
        const fill = document.createElement('div');
        fill.className = 'class-bar-fill';
        fill.style.setProperty('--bar', color);
        fill.style.width = `${percent}%`;
        track.append(fill);
        const value = document.createElement('span');
        value.className = 'class-bar-count';
        value.textContent = numberFormat.format(count);
        row.append(label, track, value);
        chart.append(row);
      });
      const averageGrid = document.querySelector('#average-grid');
      averageGrid.replaceChildren();
      Object.entries(datasetLabels).forEach(([key, [label, unit]]) => {
        const item = document.createElement('div');
        item.className = 'average-item';
        const name = document.createElement('span');
        name.textContent = label;
        const value = document.createElement('strong');
        value.textContent = `${displayNumber(data.averages[key])} ${unit}`;
        item.append(name, value);
        averageGrid.append(item);
      });
    } catch (error) {
      document.querySelectorAll('#average-ph, #average-temperature, #average-do, #observation-count, #class-chart-total, #dataset-date-range').forEach(node => { node.textContent = 'Unavailable'; });
      document.querySelector('#average-grid').textContent = error.message;
      document.querySelector('#class-chart').textContent = error.message;
      document.querySelectorAll('#class-count-good, #class-count-moderate, #class-count-poor').forEach(node => { node.textContent = 'Unavailable'; });
    }
  }

  function displayNumber(value) {
    return Number.isFinite(value) ? numberFormat.format(value) : '—';
  }

  async function loadMeasurementChart() {
    const measurement = document.querySelector('#measurement-select').value;
    const chart = document.querySelector('#measurement-chart');
    chart.textContent = 'Loading recorded measurements…';
    try {
      const response = await fetch(`/api/chart-data?measurement=${encodeURIComponent(measurement)}`, {headers: {'Accept': 'application/json'}});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not load chart data.');
      document.querySelector('#measurement-chart-subtitle').textContent = `${data.label} · yearly mean across the Mexico water-quality dataset`;
      drawMeasurementChart(chart, data.points, data.label);
    } catch (error) {
      chart.textContent = error.message;
      chart.classList.add('dataset-error');
    }
  }

  function drawMeasurementChart(container, points, label) {
    container.classList.remove('dataset-error');
    container.replaceChildren();
    if (!points.length) {
      container.textContent = 'No dated observations are available for this measurement.';
      return;
    }
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 900 220');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', `${label} yearly average from actual Mexico dataset records`);
    const title = document.createElementNS(ns, 'title');
    title.textContent = `${label} yearly average`;
    svg.append(title);
    const defs = document.createElementNS(ns, 'defs');
    const gradient = document.createElementNS(ns, 'linearGradient');
    gradient.setAttribute('id', 'chartLineGradient');
    gradient.setAttribute('x1', '0%'); gradient.setAttribute('y1', '0%');
    gradient.setAttribute('x2', '100%'); gradient.setAttribute('y2', '0%');
    [['0%', '#68DCE8'], ['52%', '#8FAFE2'], ['100%', '#B7A0ED']].forEach(([offset, color]) => {
      const stop = document.createElementNS(ns, 'stop');
      stop.setAttribute('offset', offset); stop.setAttribute('stop-color', color);
      gradient.append(stop);
    });
    defs.append(gradient); svg.append(defs);
    const values = points.map(point => point.value);
    const min = Math.min(...values);
    const max = Math.max(...values);
    const spread = max - min || Math.max(Math.abs(max) * .1, 1);
    const x0 = 52, x1 = 880, y0 = 23, y1 = 174;
    [0, 1, 2, 3].forEach(index => {
      const y = y0 + (y1 - y0) * index / 3;
      const grid = document.createElementNS(ns, 'line');
      grid.setAttribute('x1', x0); grid.setAttribute('x2', x1);
      grid.setAttribute('y1', y); grid.setAttribute('y2', y);
      grid.setAttribute('class', 'chart-gridline');
      svg.append(grid);
    });
    const coords = points.map((point, index) => ({
      x: points.length === 1 ? (x0 + x1) / 2 : x0 + (x1 - x0) * index / (points.length - 1),
      y: y1 - ((point.value - min) / spread) * (y1 - y0),
      point
    }));
    const line = document.createElementNS(ns, 'polyline');
    line.setAttribute('points', coords.map(item => `${item.x},${item.y}`).join(' '));
    line.setAttribute('class', 'chart-line');
    line.setAttribute('stroke', 'url(#chartLineGradient)');
    svg.append(line);
    coords.forEach(({x, y}) => {
      const circle = document.createElementNS(ns, 'circle');
      circle.setAttribute('cx', x); circle.setAttribute('cy', y); circle.setAttribute('r', points.length > 45 ? '2' : '3.2');
      circle.setAttribute('class', 'chart-point');
      svg.append(circle);
    });
    [coords[0], coords[Math.floor((coords.length - 1) / 2)], coords.at(-1)].forEach(item => {
      const labelNode = document.createElementNS(ns, 'text');
      labelNode.setAttribute('x', item.x);
      labelNode.setAttribute('y', 204);
      labelNode.setAttribute('text-anchor', 'middle');
      labelNode.setAttribute('class', 'chart-axis-label');
      labelNode.textContent = String(item.point.year);
      svg.append(labelNode);
    });
    container.append(svg);
  }

  const datasetTable = {
    page: 1,
    perPage: 25,
    query: '',
    classification: '',
    timer: null,
    request: null
  };
  async function loadResearchHistory() {
    if (datasetTable.request) datasetTable.request.abort();
    datasetTable.request = new AbortController();
    const body = document.querySelector('#dataset-table-body');
    body.innerHTML = '<tr><td colspan="8" class="dataset-loading">Loading a page of historical observations…</td></tr>';
    const params = new URLSearchParams({page: datasetTable.page, per_page: datasetTable.perPage, q: datasetTable.query});
    if (datasetTable.classification) params.set('class', datasetTable.classification);
    try {
      const response = await fetch(`/api/history?${params}`, {signal: datasetTable.request.signal, headers: {'Accept': 'application/json'}});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not load historical observations.');
      body.replaceChildren();
      if (!data.items.length) {
        const row = document.createElement('tr');
        const cell = document.createElement('td');
        cell.colSpan = 8; cell.className = 'dataset-loading';
        cell.textContent = 'No historical rows match these filters.';
        row.append(cell); body.append(row);
      } else {
        data.items.forEach(item => {
          const row = document.createElement('tr');
          const values = [item.sample_date, item.station, item.country, item.water_type,
            item.measurements.pH, item.measurements.Temperature_C, item.measurements.DO_mg_L];
          values.forEach(value => {
            const cell = document.createElement('td');
            cell.textContent = value == null ? '—' : typeof value === 'number' ? numberFormat.format(value) : value;
            row.append(cell);
          });
          const classification = document.createElement('td');
          classification.textContent = item.classification || '—';
          if (item.classification) classification.className = `research-class research-class-${item.classification.toLowerCase()}`;
          row.append(classification);
          body.append(row);
        });
      }
      document.querySelector('#history-total').textContent = `${numberFormat.format(data.total)} records`;
      const first = data.total ? (data.page - 1) * data.per_page + 1 : 0;
      const last = Math.min(data.page * data.per_page, data.total);
      document.querySelector('#dataset-page-label').textContent = `${first}–${last} of ${numberFormat.format(data.total)} research records · page ${data.page} of ${data.pages}`;
      document.querySelector('#dataset-prev').disabled = data.page <= 1;
      document.querySelector('#dataset-next').disabled = data.page >= data.pages;
    } catch (error) {
      if (error.name === 'AbortError') return;
      body.innerHTML = '';
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 8; cell.className = 'dataset-loading dataset-error'; cell.textContent = error.message;
      row.append(cell); body.append(row);
      document.querySelector('#history-total').textContent = 'Unavailable';
      document.querySelector('#dataset-page-label').textContent = 'Historical research data could not be loaded.';
    }
  }
  document.querySelector('#measurement-select').addEventListener('change', loadMeasurementChart);
  document.querySelector('#dataset-search').addEventListener('input', event => {
    clearTimeout(datasetTable.timer);
    datasetTable.query = event.target.value.trim();
    datasetTable.page = 1;
    datasetTable.timer = setTimeout(loadResearchHistory, 250);
  });
  document.querySelector('#dataset-filter').addEventListener('change', event => {
    datasetTable.classification = event.target.value;
    datasetTable.page = 1;
    loadResearchHistory();
  });
  document.querySelector('#dataset-prev').addEventListener('click', () => {
    if (datasetTable.page > 1) { datasetTable.page -= 1; loadResearchHistory(); }
  });
  document.querySelector('#dataset-next').addEventListener('click', () => {
    datasetTable.page += 1; loadResearchHistory();
  });
  loadDashboardData();
  loadMeasurementChart();
  loadResearchHistory();

  document.querySelectorAll('[data-current-date]').forEach(el => {
    el.textContent = new Intl.DateTimeFormat(undefined, {weekday:'short', month:'short', day:'numeric', year:'numeric'}).format(new Date());
  });
  const lastRecord = records[0];
  if (lastRecord) displayResult(lastRecord);
  renderHistory();
  history.replaceState(null, '', `${location.pathname}${location.search}#welcome`);
  showPage('welcome', false);

  // Restrained pointer parallax is applied only to the decorative background scene.
  const backgroundScene = document.querySelector('.ambient-scene');
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (backgroundScene && !reduceMotion.matches) {
    let parallaxFrame = 0;
    window.addEventListener('pointermove', event => {
      if (event.pointerType !== 'mouse' || window.innerWidth < 820 || parallaxFrame) return;
      parallaxFrame = window.requestAnimationFrame(() => {
        const x = ((event.clientX / window.innerWidth) - .5) * 34;
        const y = ((event.clientY / window.innerHeight) - .5) * 28;
        backgroundScene.style.setProperty('--pointer-x', `${x.toFixed(1)}px`);
        backgroundScene.style.setProperty('--pointer-y', `${y.toFixed(1)}px`);
        parallaxFrame = 0;
      });
    }, {passive:true});
  }
})();
