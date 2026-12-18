'use strict';
const $ = id => document.getElementById(id);
const form = $('upload'), file = $('file'), drop = $('drop');
const headers = {'X-PDF-Action': '1'};
let current = null;
function node(tag, text) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  return el;
}
function message(text, bad=false) {
  $('status').textContent = text;
  $('status').classList.toggle('error', bad);
}
function clearReport() {
  current = null;
  $('issues').hidden = $('results').hidden = true;
  $('issues').querySelector('ul').replaceChildren();
  $('tables').replaceChildren(); $('downloads').replaceChildren();
}
function link(label, path) {
  const a = node('a', label);
  a.href = path; a.download = '';
  return a;
}
function draw(data) {
  for (const item of data.issues || []) {
    $('issues').hidden = false;
    const zone = item.candidate ? ` · zone ${item.candidate}` : '';
    $('issues').querySelector('ul').append(node('li', `Page ${item.page}${zone} : ${item.reason}`));
  }
  if (data.error) return message(data.error, true);
  current = data.id;
  $('results').hidden = false;
  const time = new Date(data.expires_at * 1000).toLocaleTimeString('fr-FR');
  message(`Analyse terminée · ${data.pages} page(s) · Disponible jusqu’à ${time}`);
  $('count').textContent = `${data.tables.length} tableau(x) récupéré(s)`;
  const urls = data.downloads;
  $('downloads').append(link('Excel · XLSX', urls.xlsx), link('Tous les CSV · ZIP', urls.zip), link('Données · JSON', urls.json));
  for (const t of data.tables) {
    const card = node('article'), title = node('div'), meta = node('div');
    card.className = 'card'; title.className = 'row';
    const method = t.method === 'text' ? 'texte aligné, à vérifier' : 'bordures';
    meta.append(node('h3', `Tableau ${t.id} · Page ${t.page} · Zone ${t.candidate}`), node('small', `${t.height} lignes × ${t.width} colonnes · ${method}`));
    title.append(meta, link('CSV ↓', t.csv));
    const grid = node('div'), table = node('table');
    grid.className = 'grid'; grid.tabIndex = 0;
    table.setAttribute('aria-label', `Aperçu du tableau ${t.id}`);
    for (const row of t.preview) {
      const tr = node('tr');
      for (const cell of row) tr.append(node('td', cell));
      table.append(tr);
    }
    grid.append(table); card.append(title, grid); $('tables').append(card);
  }
}
file.onchange = () => {
  $('filename').textContent = file.files[0]?.name || 'Choisissez un PDF';
  message('');
};
drop.ondragover = event => {event.preventDefault(); drop.classList.add('active');};
drop.ondragleave = () => drop.classList.remove('active');
drop.ondrop = event => {
  event.preventDefault(); drop.classList.remove('active');
  if (file.disabled) return;
  if (event.dataTransfer.files.length !== 1) return message('Déposez un seul PDF.', true);
  file.files = event.dataTransfer.files; file.onchange();
};
function busy(flag) {
  for (const el of form.elements) el.disabled = flag;
  $('delete').disabled = flag;
}
form.onsubmit = async event => {
  event.preventDefault();
  const input = file.files[0];
  if (!input || !/\.pdf$/i.test(input.name) || !input.size || input.size > 10485760) return message('Sélectionnez un PDF de 1 octet à 10 Mio.', true);
  const body = new FormData(form);
  clearReport(); busy(true); message('Lecture des pages et contrôle des cellules…');
  try {
    const response = await fetch(form.action, {method:'POST', headers, body});
    if (response.status === 413) return message('PDF trop volumineux.', true);
    const data = await response.json();
    if (!response.ok && !data.error) throw Error();
    draw(data);
  } catch {
    message('Réponse du serveur indisponible. Vérifiez votre connexion puis réessayez.', true);
  } finally { busy(false); }
};
$('delete').onclick = async () => {
  if (!current || !confirm('Supprimer définitivement ces résultats ?')) return;
  busy(true);
  try {
    const response = await fetch(`/api/extractions/${current}`, {method:'DELETE', headers});
    if (!response.ok) throw Error();
    clearReport(); form.reset(); file.onchange(); message('Résultats supprimés.');
  } catch { message('Suppression impossible. Réessayez.', true); }
  finally { busy(false); }
};
