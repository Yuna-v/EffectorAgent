/* Interface de consultation. Pas de bibliotheque, pas d'etape de construction :
   le fichier reste lisible et modifiable par la personne qui s'en sert.

   Deux regles d'affichage gouvernent tout le fichier.

   1. Les filtres s'appliquent aux REVENDICATIONS (un effecteur x un article x
      un essai). L'onglet Effectors et la carte montrent les effecteurs qui en
      ont au moins une qui passe. C'est ecrit dans l'interface, parce qu'une
      facette dont on ignore la portee produit des chiffres faux sans prevenir.

   2. Une revendication jamais relue par un humain n'a pas le meme statut
      visuel qu'une revendication relue. Sur la carte, releve = disque plein,
      propose par les regles = cercle creux. Le remplissage n'est donc pas
      decoratif : c'est le second canal, celui qui ne depend pas de la couleur.

   Sur la couleur : T1 > T2 > T3 > T4 est un ORDRE, donc la rampe est
   sequentielle, une seule teinte, fort = fonce (et fort = clair en mode
   sombre). F et ND ne sont pas des degres de preuve : ils restent gris. */

'use strict';

const D = window.EFFECTORLIT;
if (!D) {
  document.body.innerHTML =
    '<div class="notice"><p>site/data.js is missing. Run ' +
    '<code>make site</code> to build it.</p></div>';
  throw new Error('data.js absent');
}

const REV = D.revendications;
const EFF = D.effecteurs;
const parEff = new Map(EFF.map(e => [e.id, e]));
const revParEff = new Map();
for (const r of REV) {
  if (!revParEff.has(r.eff)) revParEff.set(r.eff, []);
  revParEff.get(r.eff).push(r);
}

const LIB_STATUT = { a_trier: 'unreviewed', validee: 'validated', corrigee: 'corrected',
                     rejetee: 'rejected', a_lire: 'to read' };
const LIB_PORTEE = { phrase: 'sentence', article: 'paper' };

const $ = s => document.querySelector(s);
const el = (t, cls, txt) => {
  const n = document.createElement(t);
  if (cls) n.className = cls;
  if (txt != null) n.textContent = txt;
  return n;
};
const svgEl = (t, attrs) => {
  const n = document.createElementNS('http://www.w3.org/2000/svg', t);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  return n;
};

/* --------------------------------------------------------------- couleurs */

function sombre() {
  const t = document.documentElement.getAttribute('data-theme');
  if (t) return t === 'dark';
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}
function couleurNiveau(n) {
  const v = D.niveaux[n];
  if (!v) return 'var(--text-3)';
  return (sombre() && v.couleur_sombre) ? v.couleur_sombre : v.couleur;
}
function pastille(n, creuse) {
  const s = el('span', 'pastille');
  s.style.background = couleurNiveau(n);
  if (creuse) s.style.boxShadow = 'inset 0 0 0 2px ' + couleurNiveau(n);
  return s;
}
/** Jeton de niveau : pastille + lettre + libelle court. L'identite ne repose
    jamais sur la couleur seule. */
function jetonNiveau(n, creuse) {
  if (!n) return el('span', 'niv absent', '—');
  const s = el('span', 'niv' + (creuse ? ' creuse' : ''));
  s.appendChild(pastille(n, creuse));
  s.appendChild(el('span', null, n));
  s.title = (D.niveaux[n] || {}).libelle || '';
  return s;
}

/* ------------------------------------------------------------------ etat */

const VUES = ['essais', 'effecteurs', 'revendications', 'methode'];

const etat = {
  vue: 'essais',
  q: '',
  f: {},
  statut: 'tous',
  triMatrice: 'preuve',
  tri: { effecteurs: { col: 'id', sens: 1 },
         revendications: { col: 'niveau', sens: 1 } },
  selection: null,
  fiche: null,
  ouverts: {},
};

const FACETTES = [
  { cle: 'niveau', titre: 'Evidence level', portee: 'rev', max: 8,
    valeurs: r => [r.niveau],
    libelle: v => v + ' · ' + (D.niveaux[v] ? D.niveaux[v].libelle : v),
    ordonne: vs => D.ordre_niveaux.filter(n => vs.includes(n)) },
  { cle: 'sys', titre: 'Secretion system', portee: 'rev', max: 10,
    valeurs: r => (r.sys && r.sys.length ? r.sys : (r.sys_attendu ? [r.sys_attendu] : ['unknown'])),
    libelle: v => D.systemes[v] || v },
  { cle: 'statut', titre: 'Curation status', portee: 'rev', max: 6,
    valeurs: r => [r.statut], libelle: v => LIB_STATUT[v] || v },
  { cle: 'essai', titre: 'Experiment', portee: 'rev', max: 20,
    valeurs: r => (r.preuves.length ? [...new Set(r.preuves.map(p => p.essai))] : ['aucun']),
    libelle: v => (D.essais[v] ? D.essais[v].libelle : 'no experiment matched'),
    ordonne: vs => vs.slice().sort((a, b) => ordreEssai(a) - ordreEssai(b)) },
  { cle: 'org', titre: 'Organism', portee: 'rev', max: 7,
    valeurs: r => [r.org || 'not detected'] },
  { cle: 'periode', titre: 'Period', portee: 'rev', max: 10,
    valeurs: r => (r.annee ? [String(Math.floor(r.annee / 5) * 5) + '–' + String(Math.floor(r.annee / 5) * 5 + 4)] : ['no date']),
    ordonne: vs => vs.slice().sort().reverse() },
  { cle: 'drapeaux', titre: 'Source', portee: 'rev', max: 9,
    valeurs: r => {
      const o = [r.ft ? 'full text read' : 'abstract only'];
      if (r.oa) o.push('open access');
      if (r.neg) o.push('negative result');
      if (r.portee === 'article') o.push('paper-level match');
      if (r.preuves.some(p => p.rap)) o.push('reported statement');
      if (r.preuves.some(p => p.att)) o.push('hedged statement');
      return o;
    } },
];
const CLES_REV = FACETTES.filter(f => f.portee === 'rev').map(f => f.cle);
for (const f of FACETTES) etat.f[f.cle] = new Set();


/* -------------------------------------------------------------- filtrage */

const cacheRecherche = new Map();
function correspond(r, q) {
  if (!q) return true;
  let t = cacheRecherche.get(r.id);
  if (t === undefined) {
    t = (r.eff + ' ' + r.gene + ' ' + r.titre + ' ' + r.revue + ' ' + (r.auteurs || '') +
         ' ' + r.pmid + ' ' + r.doi + ' ' + r.org).toLowerCase();
    cacheRecherche.set(r.id, t);
  }
  return q.split(/\s+/).every(m => t.includes(m));
}
function passe(f, item, actifs) {
  if (!actifs.size) return true;
  return f.valeurs(item).some(v => actifs.has(v));
}
function revFiltrees(exclure) {
  const q = etat.q.trim().toLowerCase();
  const fr = FACETTES.filter(f => f.portee === 'rev' && f.cle !== exclure);
  const fe = FACETTES.filter(f => f.portee === 'eff' && f.cle !== exclure);
  return REV.filter(r => {
    if (!correspond(r, q)) return false;
    for (const f of fr) if (!passe(f, r, etat.f[f.cle])) return false;
    if (fe.length) {
      const e = parEff.get(r.eff) || {};
      for (const f of fe) if (!passe(f, e, etat.f[f.cle])) return false;
    }
    return true;
  });
}
function effFiltres(exclure) {
  const q = etat.q.trim().toLowerCase();
  const ok = new Set(revFiltrees(exclure).map(r => r.eff));
  const actif = CLES_REV.some(c => c !== exclure && etat.f[c].size) || !!q;
  const fe = FACETTES.filter(f => f.portee === 'eff' && f.cle !== exclure);
  return EFF.filter(e => {
    for (const f of fe) if (!passe(f, e, etat.f[f.cle])) return false;
    return actif ? ok.has(e.id) : true;
  });
}
/** Effecteurs filtres, avec leurs compteurs recalcules sur la tranche courante. */
function effAvecCompteurs(exclure) {
  const revs = revFiltrees(exclure);
  const par = new Map();
  for (const r of revs) {
    if (!par.has(r.eff)) par.set(r.eff, []);
    par.get(r.eff).push(r);
  }
  return effFiltres(exclure).map(e => {
    const rs = par.get(e.id) || [];
    const arts = new Set(rs.filter(r => r.statut !== 'rejetee').map(r => r.pmid || r.id));
    return { ...e, _rev: rs, _n_articles: arts.size,
             _relu: rs.some(r => r.statut === 'validee' || r.statut === 'corrigee') };
  });
}

/* ------------------------------------------------------- essais : ordre */

function ordreEssai(cle) {
  const e = D.essais[cle];
  if (!e) return 999;
  return (e.categorie === 'paillasse' ? 0 : 100) + (e.ordre || 50);
}
function estPaillasse(cle) {
  return !!(D.essais[cle] && D.essais[cle].categorie === 'paillasse');
}

/* ------------------------------------------------------- barre de filtres */
/* Une rangee de boutons, un popover par filtre. Les filtres actifs restent
   affiches dans la meme rangee : on ne doit jamais lire un chiffre sans voir
   la tranche a laquelle il correspond. */

let popoverOuvert = null;

function fermerPopover() {
  $('#popover').hidden = true;
  popoverOuvert = null;
  document.querySelectorAll('.filtre.ouvert').forEach(b => b.classList.remove('ouvert'));
}

function ouvrirPopover(f, bouton) {
  if (popoverOuvert === f.cle) { fermerPopover(); return; }
  fermerPopover();
  popoverOuvert = f.cle;
  bouton.classList.add('ouvert');
  const pop = $('#popover');
  pop.innerHTML = '';
  pop.appendChild(el('h4', null, f.titre));

  const base = f.portee === 'rev' ? revFiltrees(f.cle) : effFiltres(f.cle);
  const compte = new Map();
  for (const it of base) for (const v of f.valeurs(it)) compte.set(v, (compte.get(v) || 0) + 1);
  for (const v of etat.f[f.cle]) if (!compte.has(v)) compte.set(v, 0);
  let vals = [...compte.keys()];
  vals = f.ordonne ? f.ordonne(vals)
                   : vals.sort((a, b) => compte.get(b) - compte.get(a) || String(a).localeCompare(b));

  let coupure = false;
  for (const v of vals) {
    // la ligne paillasse / calcul se lit aussi dans la liste deroulante
    if (f.cle === 'essai' && !coupure && D.essais[v] && !estPaillasse(v)) {
      coupure = true;
      pop.appendChild(el('h4', 'second', 'Computational'));
    }
    const coche = etat.f[f.cle].has(v);
    const lab = el('label', (coche ? 'on' : '') + (compte.get(v) ? '' : ' zero'));
    const c = el('input');
    c.type = 'checkbox'; c.checked = coche;
    c.addEventListener('change', () => {
      if (c.checked) etat.f[f.cle].add(v); else etat.f[f.cle].delete(v);
      rendre();
      ouvrirPopover(f, bouton);   // on garde le popover ouvert pour enchainer
    });
    lab.appendChild(c);
    if (f.cle === 'niveau') lab.appendChild(pastille(v, false));
    const et = el('span', 'etiq', f.libelle ? f.libelle(v) : String(v));
    et.title = et.textContent;
    lab.appendChild(et);
    lab.appendChild(el('span', 'cnt', String(compte.get(v))));
    pop.appendChild(lab);
  }

  const pied = el('div', 'pied');
  const n = etat.f[f.cle].size;
  pied.appendChild(el('span', 'cnt', n ? n + ' selected' : 'none selected'));
  const vider = el('button', 'lien', 'Clear');
  vider.type = 'button';
  vider.addEventListener('click', () => { etat.f[f.cle] = new Set(); rendre(); fermerPopover(); });
  pied.appendChild(vider);
  pop.appendChild(pied);

  pop.hidden = false;
  const r = bouton.getBoundingClientRect();
  pop.style.left = Math.min(r.left, window.innerWidth - pop.offsetWidth - 12) + 'px';
  pop.style.top = (r.bottom + 6) + 'px';
}

function dessinerBarreFiltres() {
  const hote = $('#barre-filtres');
  hote.innerHTML = '';
  for (const f of FACETTES) {
    const n = etat.f[f.cle].size;
    const b = el('button', 'filtre' + (n ? ' on' : ''));
    b.type = 'button';
    b.appendChild(el('span', null, f.titre));
    if (n) b.appendChild(el('span', 'n', String(n)));
    b.appendChild(el('span', 'fleche', '▾'));
    b.addEventListener('click', ev => { ev.stopPropagation(); ouvrirPopover(f, b); });
    hote.appendChild(b);
  }
  hote.appendChild(el('span', 'sep'));
  const actifs = FACETTES.reduce((n, f) => n + etat.f[f.cle].size, 0) + (etat.q.trim() ? 1 : 0);
  if (actifs) {
    const z = el('button', 'lien', 'Clear all filters');
    z.type = 'button';
    z.addEventListener('click', () => {
      for (const f of FACETTES) etat.f[f.cle] = new Set();
      etat.q = ''; $('#recherche').value = '';
      rendre();
    });
    hote.appendChild(z);
  }
}

/* --------------------------------------------------- barres par experience */

/** Combien de PROTEINES distinctes chaque experience etablit, dans la tranche
    courante. On compte les proteines et non les phrases : une equipe qui
    repete le meme essai dans dix articles ne rend pas l'essai plus frequent
    dans le repertoire. */
function compterEssais(revs) {
  const parEssai = new Map();
  for (const r of revs) {
    for (const p of r.preuves) {
      if (!parEssai.has(p.essai)) parEssai.set(p.essai, { eff: new Set(), rev: 0, relu: 0 });
      const o = parEssai.get(p.essai);
      o.eff.add(r.eff);
      o.rev += 1;
      if (r.statut === 'validee' || r.statut === 'corrigee') o.relu += 1;
    }
  }
  return parEssai;
}

function dessinerBarres(revs) {
  const hote = $('#barres');
  hote.innerHTML = '';
  const compte = compterEssais(revs);
  if (!compte.size) {
    hote.appendChild(el('p', 'rien', 'No experiment matched in this slice.'));
    return;
  }
  const max = Math.max(...[...compte.values()].map(o => o.eff.size));
  for (const [cat, titre] of [['paillasse', 'Bench experiments'],
                              ['calcul', 'Computational evidence']]) {
    const cles = [...compte.keys()].filter(k => (D.essais[k] ? D.essais[k].categorie : 'calcul') === cat)
      .sort((a, b) => compte.get(b).eff.size - compte.get(a).eff.size || ordreEssai(a) - ordreEssai(b));
    if (!cles.length) continue;
    hote.appendChild(el('div', 'bloc-titre', titre));
    for (const k of cles) {
      const o = compte.get(k);
      const actif = etat.f.essai.has(k);
      const ligne = el('div', 'ligne' + (actif ? ' on' : ''));
      ligne.title = 'Click to filter on ' + ((D.essais[k] || {}).libelle || k);
      const nom = el('div', 'nom', (D.essais[k] || {}).libelle || k);
      ligne.appendChild(nom);
      const piste = el('div', 'piste');
      const rempli = el('div', 'remplissage');
      rempli.style.width = Math.max(2, (o.eff.size / max) * 100) + '%';
      piste.appendChild(rempli);
      ligne.appendChild(piste);
      ligne.appendChild(el('div', 'val', String(o.eff.size)));
      ligne.addEventListener('click', () => {
        if (actif) etat.f.essai.delete(k); else etat.f.essai.add(k);
        rendre();
      });
      hote.appendChild(ligne);
    }
  }
}

/* ------------------------------------------------- matrice effecteur x essai */

const TRIS_MATRICE = [
  { id: 'preuve', titre: 'By evidence' },
  { id: 'articles', titre: 'By papers' },
  { id: 'nom', titre: 'A–Z' },
];

function dessinerMatrice(revs, effs) {
  const hote = $('#matrice');
  hote.innerHTML = '';
  const pied = $('#matrice-pied');

  // (effecteur, essai) -> meilleure preuve
  const cellules = new Map();
  const essaisVus = new Set();
  for (const r of revs) {
    for (const p of r.preuves) {
      essaisVus.add(p.essai);
      const cle = r.eff + '|' + p.essai;
      const relu = r.statut === 'validee' || r.statut === 'corrigee';
      const prec = cellules.get(cle);
      const mieux = !prec ||
        D.ordre_niveaux.indexOf(p.niveau) < D.ordre_niveaux.indexOf(prec.niveau) ||
        (relu && !prec.relu);
      if (mieux) cellules.set(cle, { niveau: p.niveau, relu, n: (prec ? prec.n : 0) + 1 });
      else prec.n += 1;
    }
  }
  const colonnes = [...essaisVus].sort((a, b) => ordreEssai(a) - ordreEssai(b));
  let lignes = effs.filter(e => e._rev.some(r => r.preuves.length));

  if (!colonnes.length || !lignes.length) {
    hote.appendChild(el('p', 'vide',
      'No protein in this slice has an experiment matched at sentence level.'));
    pied.textContent = '';
    return;
  }

  const rangNiveau = n => (n ? D.ordre_niveaux.indexOf(n) : 99);
  const meilleur = e => e._rev.reduce(
    (m, r) => (rangNiveau(r.niveau) < rangNiveau(m) ? r.niveau : m), null);
  if (etat.triMatrice === 'nom') {
    lignes.sort((a, b) => (a.gene || a.id).localeCompare(b.gene || b.id));
  } else if (etat.triMatrice === 'articles') {
    lignes.sort((a, b) => b._n_articles - a._n_articles ||
                          (a.gene || a.id).localeCompare(b.gene || b.id));
  } else {
    lignes.sort((a, b) => rangNiveau(meilleur(a)) - rangNiveau(meilleur(b)) ||
                          b._n_articles - a._n_articles ||
                          (a.gene || a.id).localeCompare(b.gene || b.id));
  }
  const PLAFOND = 120;
  const tronque = lignes.length > PLAFOND;
  if (tronque) lignes = lignes.slice(0, PLAFOND);

  const table = el('table', 'matrice');
  const thead = el('thead');
  const trh = el('tr');
  const coin = el('th', 'coin', 'Protein');
  trh.appendChild(coin);
  colonnes.forEach((k, i) => {
    const th = el('th');
    if (i > 0 && estPaillasse(colonnes[i - 1]) && !estPaillasse(k)) th.className = 'sep-cat';
    const ab = el('span', 'ab', (D.essais[k] || {}).abrege || k);
    th.appendChild(ab);
    th.title = ((D.essais[k] || {}).libelle || k) +
      ' — ' + (estPaillasse(k) ? 'bench experiment' : 'computational') +
      '. Click to filter.';
    if (etat.f.essai.has(k)) th.classList.add('tri-actif');
    th.addEventListener('click', () => {
      if (etat.f.essai.has(k)) etat.f.essai.delete(k); else etat.f.essai.add(k);
      rendre();
    });
    trh.appendChild(th);
  });
  thead.appendChild(trh);
  table.appendChild(thead);

  const tbody = el('tbody');
  for (const e of lignes) {
    const tr = el('tr');
    tr.dataset.id = e.id;
    tr.dataset.type = 'eff';
    const th = el('th');
    th.appendChild(el('span', 'g', e.gene || e.id));
    if (e.gene) th.appendChild(el('span', 'loc', e.id));
    tr.appendChild(th);
    colonnes.forEach((k, i) => {
      const td = el('td');
      if (i > 0 && estPaillasse(colonnes[i - 1]) && !estPaillasse(k)) td.className = 'sep-cat';
      const c = cellules.get(e.id + '|' + k);
      if (c) {
        const carre = el('span', 'case');
        const couleur = couleurNiveau(c.niveau);
        if (c.relu) carre.style.background = couleur;
        else { carre.style.background = 'var(--surface)'; carre.style.boxShadow = 'inset 0 0 0 1.5px ' + couleur; }
        carre.dataset.bulle = [e.gene || e.id, (D.essais[k] || {}).libelle || k,
          c.niveau + ' — ' + ((D.niveaux[c.niveau] || {}).libelle || ''),
          c.n + (c.n === 1 ? ' claim' : ' claims') + (c.relu ? ', reviewed' : ', not reviewed')].join('|');
        td.appendChild(carre);
      } else {
        td.appendChild(el('span', 'case vide'));
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }
  table.appendChild(tbody);
  hote.appendChild(table);

  const leg = el('div', 'legende-cases');
  for (const n of D.ordre_niveaux) {
    const it = el('span', 'item');
    const c = el('span', 'case');
    c.style.background = 'var(--surface)';
    c.style.boxShadow = 'inset 0 0 0 1.5px ' + couleurNiveau(n);
    it.appendChild(c);
    it.appendChild(el('span', null, n + ' ' + D.niveaux[n].libelle));
    leg.appendChild(it);
  }
  const it = el('span', 'item');
  const plein = el('span', 'case');
  plein.style.background = 'var(--text-2)';
  it.appendChild(plein);
  it.appendChild(el('span', null, 'solid = reviewed by a human'));
  leg.appendChild(it);
  hote.appendChild(leg);

  pied.textContent = lignes.length + ' of ' +
    effs.filter(e => e._rev.some(r => r.preuves.length)).length +
    ' proteins with a matched experiment' +
    (tronque ? ' — showing the first ' + PLAFOND + ', narrow the filters to see the rest' : '') +
    '. Columns left of the rule are bench experiments.';
}

/* ------------------------------------------------------------------- KPI */

function kpi(valeur, cle, aide) {
  const d = el('div', 'kpi');
  d.appendChild(el('div', 'v', valeur));
  d.appendChild(el('div', 'k', cle));
  if (aide) d.appendChild(el('div', 'h', aide));
  return d;
}
function dessinerKpis(effs, revs) {
  const h = $('#kpis');
  h.innerHTML = '';
  const relus = effs.filter(e => e._relu).length;
  const aTrier = revs.filter(r => r.statut === 'a_trier').length;
  const arts = new Set(revs.map(r => r.pmid || r.id)).size;
  h.appendChild(kpi(String(effs.length), 'proteins in view',
                    EFF.length + ' tracked in total'));
  h.appendChild(kpi(String(relus), 'with reviewed evidence',
                    relus === 0 ? 'nothing reviewed yet' : 'citable'));
  h.appendChild(kpi(String(aTrier), 'claims to review', 'run make trier'));
  h.appendChild(kpi(String(arts), 'papers', D.meta.n_articles + ' harvested'));
}

/* ----------------------------------------------------------- infobulle */

const bulle = $('#infobulle');
function montrerBulle(titre, lignes, x, y) {
  bulle.innerHTML = '';
  bulle.appendChild(el('div', 't', titre));
  for (const l of lignes) bulle.appendChild(el('div', 'l', l));
  bulle.hidden = false;
  const w = bulle.offsetWidth, hh = bulle.offsetHeight;
  bulle.style.left = Math.min(x + 14, window.innerWidth - w - 10) + 'px';
  bulle.style.top = Math.max(8, Math.min(y + 14, window.innerHeight - hh - 10)) + 'px';
}
function cacherBulle() { bulle.hidden = true; }

/* ------------------------------------------------------------- tableaux */

function trier(liste, vue, acces) {
  const { col, sens } = etat.tri[vue];
  const rang = n => (n ? D.ordre_niveaux.indexOf(n) : 99);
  return liste.slice().sort((a, b) => {
    let x = acces(a, col), y = acces(b, col);
    if (col === 'niveau' || col === 'niveau_auto' || col === 'niveau_etabli') {
      x = rang(x); y = rang(y);
    }
    if (x == null) x = '';
    if (y == null) y = '';
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * sens;
    return String(x).localeCompare(String(y), 'en', { numeric: true }) * sens;
  });
}
const premierEssai = r => (r.preuves.length ? r.preuves[0].libelle : '');

function cellulePapier(r) {
  const td = el('td', 'papier');
  td.appendChild(el('span', 't', r.titre || '(untitled)'));
  const bas = el('span', 'a');
  const aut = (r.auteurs || '').split(',');
  bas.textContent = [aut.slice(0, 3).join(',') + (aut.length > 3 ? ' et al.' : ''), r.revue]
    .filter(Boolean).join(' — ');
  td.appendChild(bas);
  return td;
}

function rendreEffecteurs(effs) {
  const liste = trier(effs, 'effecteurs', (e, c) => {
    if (c === 'n_rev') return e._n_articles;
    if (c === 'n_a_trier') return e._rev.filter(r => r.statut === 'a_trier').length;
    return e[c];
  });
  const tb = $('#table-effecteurs tbody');
  tb.innerHTML = '';
  const relus = liste.filter(e => e._relu).length;
  $('#resume-effecteurs').innerHTML =
    '<b>' + liste.length + '</b> effectors — <b>' + relus +
    '</b> with reviewed evidence, <b>' +
    liste.reduce((s, e) => s + e._rev.filter(r => r.statut === 'a_trier').length, 0) +
    '</b> claims to review';
  if (!liste.length) { tb.appendChild(ligneVide(9)); return; }
  const frag = document.createDocumentFragment();
  for (const e of liste) {
    const tr = el('tr');
    tr.dataset.id = e.id; tr.dataset.type = 'eff';
    const id = el('td', 'ident');
    id.appendChild(el('code', null, e.id));
    tr.appendChild(id);
    tr.appendChild(el('td', null, e.gene || '—'));
    tr.appendChild(el('td', null, e.org || '—'));
    const sys = el('td');
    if (e.sys) sys.appendChild(el('span', 'tag', D.systemes[e.sys] || e.sys));
    tr.appendChild(sys);
    const a = el('td'); a.appendChild(jetonNiveau(e.niveau_etabli, false)); tr.appendChild(a);
    const b = el('td'); b.appendChild(jetonNiveau(e.niveau_auto, true)); tr.appendChild(b);
    // par quelle manipulation : la colonne que l'on vient lire ici
    const ess = el('td', 'essais-cell');
    const vus = [...new Set(e._rev.flatMap(r => r.preuves.map(p => p.essai)))]
      .sort((x, y) => ordreEssai(x) - ordreEssai(y));
    if (!vus.length) ess.appendChild(el('span', 'vide', '—'));
    for (const k of vus.slice(0, 4)) {
      const j = el('span', 'jeton' + (estPaillasse(k) ? ' paillasse' : ''),
                   (D.essais[k] || {}).abrege || k);
      j.title = (D.essais[k] || {}).libelle || k;
      ess.appendChild(j);
    }
    if (vus.length > 4) ess.appendChild(el('span', 'vide', '+' + (vus.length - 4)));
    tr.appendChild(ess);
    tr.appendChild(el('td', 'num', String(e._n_articles)));
    tr.appendChild(el('td', 'num', e.annee_min ? String(e.annee_min) : '—'));
    frag.appendChild(tr);
  }
  tb.appendChild(frag);
}

function rendreRevendications(revs) {
  let liste = revs;
  if (etat.statut === 'a_trier') liste = liste.filter(r => r.statut === 'a_trier');
  if (etat.statut === 'relues') liste = liste.filter(r => r.statut !== 'a_trier');
  liste = trier(liste, 'revendications', (r, c) => (c === 'essai' ? premierEssai(r) : r[c]));
  $('#notice-a-trier').hidden = etat.statut !== 'a_trier';
  const tb = $('#table-revendications tbody');
  tb.innerHTML = '';
  const nArt = new Set(liste.map(r => r.pmid || r.id)).size;
  $('#resume-revendications').innerHTML =
    '<b>' + liste.length + '</b> claims — <b>' + nArt + '</b> papers, <b>' +
    new Set(liste.map(r => r.eff)).size + '</b> effectors';
  if (!liste.length) { tb.appendChild(ligneVide(8)); return; }
  const frag = document.createDocumentFragment();
  const plafond = 1200;
  for (const r of liste.slice(0, plafond)) {
    const tr = el('tr');
    tr.dataset.id = r.id; tr.dataset.type = 'rev';
    const id = el('td', 'ident');
    id.appendChild(el('code', null, r.eff));
    if (r.gene) {
      id.appendChild(document.createTextNode(' '));
      id.appendChild(el('span', 'gene', r.gene));
    }
    tr.appendChild(id);
    const nv = el('td');
    nv.appendChild(jetonNiveau(r.niveau, r.statut === 'a_trier'));
    if (r.neg) {
      nv.appendChild(document.createTextNode(' '));
      nv.appendChild(el('span', 'tag chaud', 'negative'));
    }
    tr.appendChild(nv);
    tr.appendChild(el('td', null, premierEssai(r) || '—'));
    tr.appendChild(cellulePapier(r));
    tr.appendChild(el('td', 'num', r.annee ? String(r.annee) : '—'));
    const po = el('td');
    po.appendChild(el('span', 'tag' + (r.portee === 'phrase' ? ' accent' : ''),
                      LIB_PORTEE[r.portee] || r.portee));
    tr.appendChild(po);
    const st = el('td');
    st.appendChild(el('span', 'statut ' + r.statut, LIB_STATUT[r.statut] || r.statut));
    tr.appendChild(st);
    tr.appendChild(el('td', 'num', r.conf.toFixed(2)));
    frag.appendChild(tr);
  }
  tb.appendChild(frag);
  if (liste.length > plafond) {
    const tr = el('tr');
    const td = el('td', 'vide',
      'showing the first ' + plafond + ' rows — narrow the filters, or export to TSV');
    td.colSpan = 8; tr.appendChild(td); tb.appendChild(tr);
  }
}

function ligneVide(n) {
  const tr = el('tr');
  const td = el('td', 'vide', 'No row matches these filters.');
  td.colSpan = n; tr.appendChild(td);
  return tr;
}

/* --------------------------------------------------------------- detail */

function ouvrirDetail(type, id) {
  etat.fiche = [type, id];
  const corps = $('#detail-corps');
  corps.innerHTML = '';
  if (type === 'eff') {
    const e = parEff.get(id);
    if (!e) return;
    $('#detail-titre').textContent = (e.gene ? e.gene + ' · ' : '') + e.id;
    const dl = el('dl');
    const champs = [
      ['Aliases', (e.alias || []).join(', ')],
      ['Organism', e.org || '—'],
      ['Expected system', D.systemes[e.sys] || e.sys || '—'],
      ['Established', e.niveau_etabli
        ? e.niveau_etabli + ' — ' + D.niveaux[e.niveau_etabli].libelle
        : 'not reviewed yet'],
      ['Proposed', e.niveau_auto
        ? e.niveau_auto + ' — ' + D.niveaux[e.niveau_auto].libelle : '—'],
      ['Papers', String((e.articles || []).length)],
    ];
    for (const [k, v] of champs) {
      dl.appendChild(el('dt', null, k));
      dl.appendChild(el('dd', null, v));
    }
    corps.appendChild(el('h3', null, 'Record'));
    corps.appendChild(dl);
    const revs = (revParEff.get(e.id) || []).slice().sort((a, b) =>
      D.ordre_niveaux.indexOf(a.niveau) - D.ordre_niveaux.indexOf(b.niveau) ||
      (b.annee || 0) - (a.annee || 0));
    corps.appendChild(el('h3', null, 'Claims (' + revs.length + ')'));
    for (const r of revs) corps.appendChild(blocRev(r));
  } else {
    const r = REV.find(x => x.id === id);
    if (!r) return;
    $('#detail-titre').textContent = (r.gene ? r.gene + ' · ' : '') + r.eff;
    corps.appendChild(blocRev(r));
  }
  $('#detail').hidden = false;
}

function blocRev(r) {
  const d = el('div', 'bloc-rev');
  const tete = el('div');
  tete.appendChild(jetonNiveau(r.niveau, r.statut === 'a_trier'));
  tete.appendChild(document.createTextNode(' '));
  tete.appendChild(el('span', 'statut ' + r.statut, LIB_STATUT[r.statut] || r.statut));
  if (r.neg) {
    tete.appendChild(document.createTextNode(' '));
    tete.appendChild(el('span', 'tag chaud', 'negative result'));
  }
  if (r.portee === 'article') {
    tete.appendChild(document.createTextNode(' '));
    tete.appendChild(el('span', 'tag', 'paper-level match'));
  }
  if (!r.ft) {
    tete.appendChild(document.createTextNode(' '));
    tete.appendChild(el('span', 'tag', 'abstract only'));
  }
  d.appendChild(tete);
  d.appendChild(el('p', 'titre', r.titre || '(untitled)'));
  d.appendChild(el('p', 'ref', [r.auteurs, r.revue, r.annee].filter(Boolean).join(' · ')));

  const liens = el('p', 'liens');
  const lien = (txt, url) => {
    const a = el('a', null, txt);
    a.href = url; a.target = '_blank'; a.rel = 'noopener';
    liens.appendChild(a);
  };
  if (r.pmid) lien('Europe PMC', 'https://europepmc.org/article/MED/' + r.pmid);
  if (r.pmcid) lien('full text', 'https://europepmc.org/article/PMC/' + r.pmcid);
  if (r.doi) lien('doi', 'https://doi.org/' + r.doi);
  d.appendChild(liens);

  for (const p of r.preuves) {
    const q = el('blockquote', 'citation' + (p.rap ? ' rapportee' : ''));
    const drap = [];
    if (p.rap) drap.push('reported');
    if (p.att) drap.push('hedged');
    if (p.neg) drap.push('negated');
    const ch = el('span', 'chapeau');
    ch.textContent = p.niveau + ' · ' + p.libelle + ' · ' + p.section +
      (p.titre_section ? ' (' + p.titre_section + ')' : '') +
      (drap.length ? ' · ' + drap.join(', ') : '');
    q.appendChild(ch);
    const motifs = [r.eff, r.gene].filter(Boolean)
      .map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
    const bouts = p.phrase.split(new RegExp('(' + motifs + ')', 'gi'));
    bouts.forEach((b, i) => {
      if (i % 2 === 1) q.appendChild(el('mark', null, b));
      else q.appendChild(document.createTextNode(b));
    });
    d.appendChild(q);
  }
  if (!r.preuves.length) {
    const p = el('p', 'ref');
    p.textContent = 'The effector and an assay both appear in this paper, but never in ' +
      'the same sentence. Read it to decide.';
    d.appendChild(p);
  }
  if (r.note) {
    d.appendChild(el('p', 'note-cur',
      'Curation note (' + (r.curateur || '?') + ', ' + (r.date_decision || '') + '): ' + r.note));
  }
  return d;
}

/* --------------------------------------------------------------- export */

function selectionCourante(effs, revs) {
  if (etat.vue === 'effecteurs' || etat.vue === 'essais') return { type: 'eff', lignes: effs };
  let l = revs;
  if (etat.statut === 'a_trier') l = l.filter(r => r.statut === 'a_trier');
  if (etat.statut === 'relues') l = l.filter(r => r.statut !== 'a_trier');
  return { type: 'rev', lignes: l };
}
function telecharger(nom, contenu, type) {
  const b = new Blob([contenu], { type: type + ';charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(b); a.download = nom;
  document.body.appendChild(a); a.click(); a.remove();
}
function exporter(format) {
  const { type, lignes } = selectionCourante(effAvecCompteurs(null), revFiltrees(null));
  const jour = new Date().toISOString().slice(0, 10);
  if (format === 'json') {
    telecharger('effectorlit_' + type + '_' + jour + '.json',
      JSON.stringify({ exported_on: jour, built_on: D.meta.construit_le,
                       repo_version: D.meta.version_depot, n: lignes.length,
                       rows: lignes }, null, 1), 'application/json');
    return;
  }
  if (format === 'bibtex') {
    const vus = new Set(); const out = [];
    for (const r of lignes) {
      const cle = r.pmid || r.id;
      if (vus.has(cle)) continue;
      vus.add(cle);
      const prem = (r.auteurs || 'Anon').split(',')[0].split(' ')[0].replace(/\W/g, '');
      out.push('@article{' + prem + (r.annee || '') + '_' + cle + ',\n' +
        '  title = {' + (r.titre || '') + '},\n' +
        '  author = {' + (r.auteurs || '').replace(/,/g, ' and ') + '},\n' +
        '  journal = {' + (r.revue || '') + '},\n' +
        '  year = {' + (r.annee || '') + '},\n' +
        (r.doi ? '  doi = {' + r.doi + '},\n' : '') +
        (r.pmid ? '  pmid = {' + r.pmid + '},\n' : '') +
        '  note = {effector ' + r.eff + ', level ' + r.niveau + ', status ' + r.statut + '}\n}');
    }
    telecharger('effectorlit_' + jour + '.bib', out.join('\n\n'), 'text/plain');
    return;
  }
  const cols = type === 'eff'
    ? ['id', 'gene', 'org', 'sys', 'niveau_etabli', 'niveau_auto', '_essais',
       '_n_articles', 'annee_min', 'annee_max']
    : ['eff', 'gene', 'niveau', 'niveau_auto', 'statut', 'curateur', 'date_decision',
       'neg', 'portee', 'ft', 'conf', 'org', 'pmid', 'pmcid', 'doi', 'annee', 'revue', 'titre'];
  const l = [cols.map(c => c.replace(/^_/, '')).join('\t')];
  for (const r of lignes) {
    l.push(cols.map(c => {
      let v = r[c];
      if (Array.isArray(v)) v = v.join('|');
      if (v === true) v = 'yes';
      if (v === false) v = 'no';
      return String(v == null ? '' : v).replace(/[\t\r\n]+/g, ' ');
    }).join('\t'));
  }
  telecharger('effectorlit_' + type + '_' + jour + '.tsv', l.join('\n'),
              'text/tab-separated-values');
}

/* -------------------------------------------------------------- methode */

function rendreMethode() {
  const m = D.meta;
  const h = [];
  h.push('<h2>What this page says, and what it does not</h2>');
  h.push('<p>Each claim links <strong>one effector</strong>, <strong>one paper</strong> ' +
    'and <strong>one assay</strong>. The evidence level describes the assay, not what ' +
    'the field believes: an effector cited a hundred times with no translocation assay ' +
    'stays at T4.</p>');
  h.push('<p>Matches are produced by readable rules ' +
    '(<code>config/lexique.json</code>), not by an opaque model. A claim ' +
    'enters the “Established” column only after human review. The rules exist to ' +
    '<em>rank the reading work</em>, never to conclude. On the map, that distinction is ' +
    'the fill: a solid disc has been reviewed, an outlined circle has not.</p>');
  h.push('<p>Three known limits, in order of importance. <strong>One.</strong> Only ' +
    'open-access papers were read in full text (' +
    (m.stats_extraction.n_avec_texte_integral || 0) + ' of ' +
    (m.stats_extraction.n_articles || 0) + '); for the rest only the abstract is ' +
    'available, and abstracts rarely name the assay. <strong>Two.</strong> Coverage ' +
    'depends on the Europe PMC queries listed below: this is not an exhaustive review ' +
    'and no PRISMA compliance is claimed. <strong>Three.</strong> An effector absent ' +
    'from the catalogue is never recognised; candidate names spotted along the way are ' +
    'listed at the bottom of this page.</p>');

  h.push('<h2>Evidence levels</h2><table><tr><th>Level</th><th>Criterion</th>' +
    '<th>ECO</th><th>Permitted use in a dataset</th></tr>');
  for (const n of D.ordre_niveaux) {
    const v = D.niveaux[n];
    h.push('<tr><td><span style="display:inline-block;width:9px;height:9px;border-radius:50%;' +
      'background:' + couleurNiveau(n) + ';margin-right:6px"></span><strong>' + n +
      '</strong> ' + v.libelle + '</td><td>' + v.critere + '</td><td>' +
      (v.eco ? v.eco + (v.go_equivalent ? ' / ' + v.go_equivalent : '') : '—') + '</td><td>' +
      v.usage_dataset + '</td></tr>');
  }
  h.push('</table>');

  h.push('<h2>Harvest</h2><p>Built on <strong>' + m.construit_le + '</strong> ' +
    '(repository version <code>' + m.version_depot + '</code>). ' + m.n_effecteurs +
    ' proteins tracked, ' + m.n_revendications + ' claims, ' + m.n_decisions +
    ' human decisions recorded.</p>');
  h.push('<table><tr><th>Corpus</th><th>Last run</th><th>Hits</th><th>New</th></tr>');
  for (const c of m.corpus) {
    const e = m.etat_moisson[c.id] || {};
    h.push('<tr><td>' + c.libelle + '</td><td>' + (e.derniere_execution || '—') + '</td><td>' +
      (e.n_resultats_derniere_execution != null ? e.n_resultats_derniere_execution : '—') +
      '</td><td>' +
      (e.n_nouveaux_derniere_execution != null ? e.n_nouveaux_derniere_execution : '—') +
      '</td></tr>');
  }
  h.push('</table>');
  h.push('<p>Effective queries, full log and date bounds: ' +
    '<code>store/journal_moisson.jsonl</code>. Every run leaves one line ' +
    'there — that log is what makes this watch verifiable.</p>');

  if (m.candidats_hors_catalogue && m.candidats_hors_catalogue.length) {
    h.push('<h2>Names spotted off-catalogue</h2><p>Names that follow effector naming ' +
      'conventions and are not in <code>data/effecteurs.tsv</code>. Worth checking: ' +
      'this is where recently described effectors show up.</p><p style="line-height:2">');
    h.push(m.candidats_hors_catalogue.map(([k, v]) =>
      '<code>' + k + '</code>&nbsp;<span style="color:var(--text-3)">' + v + '</span>')
      .join(' · '));
    h.push('</p>');
  }
  $('#prose-methode').innerHTML = h.join('\n');
}

/* ----------------------------------------------------------------- rendu */

function segmente(hote, options, courant, choisir) {
  hote.innerHTML = '';
  for (const o of options) {
    const b = el('button', o.id === courant ? 'actif' : null, o.titre);
    b.type = 'button';
    b.setAttribute('aria-pressed', String(o.id === courant));
    b.addEventListener('click', () => choisir(o.id));
    hote.appendChild(b);
  }
}

function rendre() {
  for (const v of VUES) $('#vue-' + v).hidden = v !== etat.vue;
  [...$('#tabs').children].forEach(b => b.classList.toggle('actif', b.dataset.vue === etat.vue));
  dessinerBarreFiltres();

  const revs = revFiltrees(null);
  const effs = effAvecCompteurs(null);

  if (etat.vue === 'essais') {
    dessinerKpis(effs, revs);
    dessinerBarres(revs);
    segmente($('#tri-matrice'), TRIS_MATRICE, etat.triMatrice,
             id => { etat.triMatrice = id; rendre(); });
    dessinerMatrice(revs, effs);
  } else if (etat.vue === 'effecteurs') {
    rendreEffecteurs(effs);
  } else if (etat.vue === 'revendications') {
    const nT = revs.filter(r => r.statut === 'a_trier').length;
    segmente($('#filtre-statut'), [
      { id: 'tous', titre: 'All ' + revs.length },
      { id: 'a_trier', titre: 'Unreviewed ' + nT },
      { id: 'relues', titre: 'Reviewed ' + (revs.length - nT) },
    ], etat.statut, id => { etat.statut = id; rendre(); });
    rendreRevendications(revs);
  } else {
    rendreMethode();
  }
  marquerTri();
  ecrireHash();
}

function marquerTri() {
  for (const v of ['effecteurs', 'revendications']) {
    const t = $('#table-' + v);
    if (!t) continue;
    [...t.querySelectorAll('th')].forEach(th => {
      th.classList.remove('asc', 'desc');
      if (th.dataset.tri === etat.tri[v].col) {
        th.classList.add(etat.tri[v].sens === 1 ? 'asc' : 'desc');
      }
    });
  }
}

/* ------------------------------------------------------------- etat / url */

function ecrireHash() {
  const p = new URLSearchParams();
  p.set('vue', etat.vue);
  if (etat.triMatrice !== 'preuve') p.set('tri', etat.triMatrice);
  if (etat.statut !== 'tous') p.set('statut', etat.statut);
  if (etat.q) p.set('q', etat.q);
  if (!$('#detail').hidden && etat.fiche) p.set(etat.fiche[0], etat.fiche[1]);
  for (const f of FACETTES) if (etat.f[f.cle].size) p.set(f.cle, [...etat.f[f.cle]].join('|'));
  history.replaceState(null, '', '#' + p.toString());
}
function lireHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  if (p.get('theme')) appliquerTheme(p.get('theme'));
  if (p.get('eff')) etat.fiche = ['eff', p.get('eff')];
  if (p.get('rev')) etat.fiche = ['rev', p.get('rev')];
  if (p.get('vue')) etat.vue = p.get('vue');
  if (p.get('tri')) etat.triMatrice = p.get('tri');
  if (p.get('statut')) etat.statut = p.get('statut');
  if (p.get('q')) { etat.q = p.get('q'); $('#recherche').value = etat.q; }
  for (const f of FACETTES) {
    const v = p.get(f.cle);
    if (v) etat.f[f.cle] = new Set(v.split('|'));
  }
}

/* --------------------------------------------------------------- theme */

/** Clair par defaut, quel que soit le reglage du systeme : la page est faite
    pour etre lue et montree sur fond blanc. Le mode sombre existe, mais il se
    demande. */
function appliquerTheme(t) {
  document.documentElement.setAttribute('data-theme', t === 'dark' ? 'dark' : 'light');
  $('#bascule-theme').textContent = sombre() ? '☾' : '☀';
}

/* ----------------------------------------------------------- evenements */

$('#tabs').addEventListener('click', e => {
  const b = e.target.closest('button[data-vue]');
  if (b) { etat.vue = b.dataset.vue; rendre(); }
});
$('#recherche').addEventListener('input', e => { etat.q = e.target.value; rendre(); });
$('#bascule-theme').addEventListener('click', () => {
  const suivant = sombre() ? 'light' : 'dark';
  localStorage.setItem('effectorlit-theme', suivant);
  appliquerTheme(suivant);
  rendre();
});
$('#fermer-detail').addEventListener('click', () => { $('#detail').hidden = true; });
$('#bouton-aide').addEventListener('click', () => $('#aide').showModal());
$('#fermer-aide').addEventListener('click', () => $('#aide').close());

document.body.addEventListener('click', e => {
  if (popoverOuvert && !e.target.closest('#popover') && !e.target.closest('.filtre')) {
    fermerPopover();
  }
  const exp = e.target.closest('button[data-export]');
  if (exp) { exporter(exp.dataset.export); return; }

  const th = e.target.closest('th[data-tri]');
  if (th) {
    const vue = th.closest('table').id.replace('table-', '');
    const t = etat.tri[vue];
    if (t.col === th.dataset.tri) t.sens = -t.sens;
    else { t.col = th.dataset.tri; t.sens = 1; }
    rendre();
    return;
  }
  const tr = e.target.closest('tbody tr[data-id]');
  if (tr) {
    document.querySelectorAll('tr.cible').forEach(x => x.classList.remove('cible'));
    tr.classList.add('cible');
    etat.selection = tr;
    ouvrirDetail(tr.dataset.type, tr.dataset.id);
  }
});

$('#matrice').addEventListener('mousemove', e => {
  const c = e.target.closest('.case[data-bulle]');
  if (c) {
    const [t, ...l] = c.dataset.bulle.split('|');
    montrerBulle(t, l, e.clientX, e.clientY);
  } else cacherBulle();
});
$('#matrice').addEventListener('mouseleave', cacherBulle);
$('#barres').addEventListener('mouseleave', cacherBulle);

document.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT' && e.key !== 'Escape') return;
  if (e.key === '/') { e.preventDefault(); $('#recherche').focus(); return; }
  if (e.key === 'Escape' && popoverOuvert) { fermerPopover(); return; }
  if (e.key === 'Escape') {
    if ($('#aide').open) $('#aide').close();
    else if (!$('#detail').hidden) $('#detail').hidden = true;
    else $('#recherche').blur();
    return;
  }
  if (['1', '2', '3', '4'].includes(e.key)) { etat.vue = VUES[+e.key - 1]; rendre(); return; }
  if (e.key === 'j' || e.key === 'k') {
    const lignes = [...document.querySelectorAll('#vue-' + etat.vue + ' tbody tr[data-id]')];
    if (!lignes.length) return;
    let i = lignes.indexOf(etat.selection);
    i = e.key === 'j' ? Math.min(i + 1, lignes.length - 1) : Math.max(i - 1, 0);
    if (i < 0) i = 0;
    lignes.forEach(x => x.classList.remove('cible'));
    etat.selection = lignes[i];
    etat.selection.classList.add('cible');
    etat.selection.scrollIntoView({ block: 'nearest' });
    if (!$('#detail').hidden) ouvrirDetail(etat.selection.dataset.type, etat.selection.dataset.id);
  }
  if (e.key === 'Enter' && etat.selection) {
    ouvrirDetail(etat.selection.dataset.type, etat.selection.dataset.id);
  }
});

/* ------------------------------------------------------------ demarrage */

(function init() {
  appliquerTheme(localStorage.getItem('effectorlit-theme') || 'light');

  const dl = $('#aide-niveaux');
  for (const n of D.ordre_niveaux) {
    const v = D.niveaux[n];
    const dt = el('dt');
    dt.appendChild(pastille(n, false));
    dt.appendChild(el('span', null, n + ' — ' + v.libelle));
    dl.appendChild(dt);
    dl.appendChild(el('dd', null, v.critere + ' Dataset use: ' + v.usage_dataset + '.'));
  }

  lireHash();
  rendre();
  // lien profond : #eff=lpg0234 ouvre directement la fiche, ce qui rend une
  // proteine partageable par URL.
  if (etat.fiche) ouvrirDetail(etat.fiche[0], etat.fiche[1]);
})();
