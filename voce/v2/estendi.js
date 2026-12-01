// Letture complete del 1/12/2026: testi del gioco ancora senza lettura (Codice in versione completa, missioni in versione
// completa, domande dei quiz, schede della Modalità scuola, descrizioni facili del Sud, del mare e della natura) e
// rifacimento delle cinque letture del Muhandis con la pronuncia corretta.
// Divisione per argomento come il 27/11: una scheda o una missione che ha già letture resta con la stessa voce;
// le altre seguono le regole di classifica.js; le domande seguono l'argomento; le schede della Modalità scuola il contenuto.
// Uso: node voce/v2/estendi.js ELENCO-G2.json CHIAVI-NICOLA.txt CHIAVI-F07.txt RIFARE.txt
'use strict';
const fs = require('fs'), path = require('path');
const { leggibile, PROFILI, ordinale } = require('../viktor/prepara.js');
const romano = r => { const v = { I: 1, V: 5, X: 10, L: 50 }; let t = 0; for (let i = 0; i < r.length; i++) { const a = v[r[i]], b = v[r[i + 1]] || 0; t += a < b ? -a : a; } return t; };
const C = require('../classifica.js');
const [inp, fN, fF, fR] = process.argv.slice(2);
const L = JSON.parse(fs.readFileSync(inp, 'utf8'));
const righe = f => new Set(fs.readFileSync(f, 'utf8').split(/\s+/).filter(Boolean));
const haN = righe(fN), haF = righe(fF), rifare = righe(fR);

// voce già assegnata a ciascuna scheda o missione (dalle letture esistenti)
const giaScheda = {};
L.forEach(x => {
  const v = haN.has(x.chiave) ? 'N' : haF.has(x.chiave) ? 'F' : null; if (!v) return;
  const p = x.dove.split('.');
  if (x.gruppo === 'b-missioni') giaScheda['mis:' + p[1]] = v;
  if (x.gruppo === 'c-codice' || x.gruppo === 'd-codice-principale') giaScheda['cod:' + p[1]] = v;
  if (x.gruppo === 'e-descrizioni') giaScheda['desc:' + p[2]] = v;
});
const ARG_F = new Set('navi porti natura intruso palermo_termini scuola_siciliana federico_cultura sicilia_giardini letteratura economia societa'.split(' '));
const GL_N = new Set(('arengo balia bando berroviere camaglio cavallata cimiero consorteria destriero fante gonfalone gonfaloniere gualdrappa guasto lega milites pavese quadrello rocca sindacato societa_armi statuto stocco vicario popolo_grasso popolo_minuto sesto ' +
  'comune podesta console consoli capitano_del_popolo priori guelfi ghibellini impero papato carroccio esilio magnati ordinamenti_di_giustizia signoria signore vespro giustiziere parlamento ammiraglio crociata scomunica interdetto lega_lombarda feudo vassallo cavaliere balestra assedio battaglia esercito masnada feditori milizia regalie investitura bando_politico').split(' '));
const norma = s => String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
function voce(x) {
  const p = x.dove.split('.');
  switch (x.gruppo) {
    case 'f-codice-completo': return giaScheda['cod:' + p[1]] || C.voce({ gruppo: p[0] === 'CODEX' ? 'd-codice-principale' : 'c-codice', dove: p[0] + '.' + p[1] + '.0' });
    case 'g-missioni-completo': return giaScheda['mis:' + p[1]] || C.voce({ gruppo: 'b-missioni', dove: 'X.' + p[1] + '.briefing.0' });
    case 'e-descrizioni': return giaScheda['desc:' + p[2]] || C.voce(x);
    case 'h-domande': return ARG_F.has(String(x.tema || '').slice(4)) ? 'F' : 'N';
    case 'i-schede': {
      const t = String(x.tema || '');
      if (t === 'linea' || t === 'mappa') return 'N';
      if (t === 'biblioteca') return 'F';
      if (t.startsWith('pers:')) return giaScheda['cod:' + t.slice(5)] || (t.slice(5) === 'pia_tolomei' ? 'F' : 'N');
      if (t.startsWith('gl:')) { const k = norma(t.slice(3)); return giaScheda['cod:gl_' + k] || (GL_N.has(k) ? 'N' : 'F'); }
      return 'N';
    }
    default: return C.voce(x);
  }
}

// citazioni bibliografiche: nel testo letto si tolgono (il testo mostrato non cambia)
function senzaFonti(t) {
  let s = t.replace(/\s*\bFonti?:\s[^]*$/, '');
  s = s.replace(/\s*\(([^()]*)\)/g, (m, d) => /\b[A-Z]\.(?:-[A-Z]\.)*\s|Wikipedia|Historia|Chronic|diplomatica|«[^»]*»,\s*\d|\bed\.\s|\bpp?\.\s|\d{4}\s*,\s*\d+\s*$/.test(d) ? '' : m);
  return s.replace(/\s+([.,;:])/g, '$1').trim();
}
// grafia di lettura aggiuntiva (1/12/2026): nomi arabi, latini, francesi e tedeschi dei testi nuovi
const NOMI2 = [
  ['Muhandis', 'Muàndis'], ['muhandis', 'muàndis'], ['qanat', 'kanàt'], ['Zisa', 'Zìsa'], ['Cuba', 'Cùba'],
  ['jannat al-ard', 'giannàt al-àrd'], ['saniya', 'sània'], ['saqiya', 'sàchia'], ['qadus', 'cadùs'], ['jabiya', 'giàbia'],
  ['funduq', 'fùnduc'], ['muqarnas', 'mucàrnas'], ['al-Kamil', 'al-Kàmil'], ['Yunus', 'Iùnus'], ['al-Aziz', 'al-Azìz'],
  ['al-Din', 'ad-Dìn'], ['Kalsa', 'Kàlsa'], ['Fakhr', 'Fakr'], ['Kamal', 'Kamàl'], ['al-bahira', 'al-bàhira'], ['handasa', 'àndasa'],
  ['Maghreb', 'Màgreb'], ['hafside', 'afsìde'], ['Calathamet', 'Calatamèt'], ['Hermann', 'Èrman'], ['Ibn', 'Ibn'],
  ['Historia', 'Istòria'], ['historia', 'istòria'], ['Siciliae', 'Sicìlie'], ['Troiae', 'Tròie'], ['Thermae', 'Terme'], ['Himeraeae', 'Imerèe'],
  ['Chronica', 'Crònica'], ['Chronicon', 'Crònicon'], ['Chronique', 'Cronìc'], ['hosterium', 'ostèrium'], ['notariae', 'notàrie'],
  ['arithmetica', 'aritmètica'], ['Henricum', 'Enrìcum'], ['Henri', 'Anrì'], ['Wimmer', 'Vìmmer'], ['Saleph', 'Sàlef'],
  ['Cîteaux', 'Sitò'], ['Cluny', 'Clunì'], ['Clairvaux', 'Clervò'], ['Bordeaux', 'Bordò'], ['Rouen', 'Ruàn'], ['Maricourt', 'Maricùr'],
  ['Stürner', 'Stùrner'], ['Kantorowicz', 'Kantoròvic'], ['Brunschvig', 'Brùnsvig'], ['Huillard-Bréholles', 'Uiàr Breòl'],
  ['Olschki', 'Òlschi'], ['Wikipedia', 'Uichipèdia'], ['Kamp', 'Kamp'], ['Eikón', 'Eicòn'], ['Rex', 'Rex']
];
function lettura(t, v) {
  let s = ' ' + senzaFonti(t) + ' ';
  NOMI2.forEach(([a, b]) => { s = s.replace(new RegExp('(?<![\\wÀ-ÿ])' + a.replace(/[-]/g, '\\-') + '(?![\\wÀ-ÿ])', 'g'), b); });
  return leggibile(s.trim(), PROFILI[v === 'N' ? 'nicola' : 'f07']).replace(/(Purgatorio|Inferno|Paradiso), ([IVXL]+)\b/g, (m, o, r) => o + ', canto ' + ordinale(romano(r))).replace(/, ([IVX]{2,})\b/g, (m, r) => ' ' + ordinale(romano(r)));
}

const eN = [], eF = [], conta = {};
L.forEach(x => {
  const nuova = !haN.has(x.chiave) && !haF.has(x.chiave);
  if (!nuova && !rifare.has(x.chiave)) return;
  const v = rifare.has(x.chiave) ? (haF.has(x.chiave) ? 'F' : 'N') : voce(x);
  const r = { chiave: x.chiave, gruppo: x.gruppo, dove: x.dove, testo: x.testo, lettura: lettura(x.testo, v) };
  (v === 'N' ? eN : eF).push(r);
  const k = v + ' ' + x.gruppo; conta[k] = conta[k] || [0, 0]; conta[k][0]++; conta[k][1] += r.lettura.length;
});
fs.writeFileSync(path.join(__dirname, 'nicola.json'), JSON.stringify(eN));
fs.writeFileSync(path.join(__dirname, 'f07.json'), JSON.stringify(eF));
Object.keys(conta).sort().forEach(k => console.log(k.padEnd(26), conta[k][0], 'testi', conta[k][1], 'caratteri'));
console.log('Nicola', eN.length, eN.reduce((a, x) => a + x.lettura.length, 0), '| F07', eF.length, eF.reduce((a, x) => a + x.lettura.length, 0));
