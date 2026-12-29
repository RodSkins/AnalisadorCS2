// Nomes das armas -> silhueta em icones/. A demo usa dois nomes: o interno (ak47) e o do inventário (AK-47).
import { esc } from './util.js';

const INTERNO = {
  m4a1: 'm4a4', m4a1_silencer: 'm4a1s', usp_silencer: 'usp-s', galilar: 'galil', ssg08: 'scout', scar20: 'scar',
  mp5sd: 'mp5', elite: 'duals', cz75a: 'cz75', m249: 'para', hegrenade: 'he', flashbang: 'flash',
  smokegrenade: 'smoke', inferno: 'molotov', incgrenade: 'incendiary',
};
const INVENTARIO = {
  'AK-47': 'ak47', 'M4A4': 'm4a4', 'M4A1-S': 'm4a1s', 'AWP': 'awp', 'Desert Eagle': 'deagle', 'Glock-18': 'glock',
  'USP-S': 'usp-s', 'P2000': 'hkp2000', 'P250': 'p250', 'Five-SeveN': 'fiveseven', 'Tec-9': 'tec9', 'CZ75-Auto': 'cz75',
  'Dual Berettas': 'duals', 'Galil AR': 'galil', 'FAMAS': 'famas', 'SG 553': 'sg556', 'AUG': 'aug', 'SSG 08': 'scout',
  'SCAR-20': 'scar', 'G3SG1': 'g3sg1', 'MAC-10': 'mac10', 'MP9': 'mp9', 'MP7': 'mp7', 'MP5-SD': 'mp5', 'UMP-45': 'ump45',
  'P90': 'p90', 'PP-Bizon': 'bizon', 'Nova': 'nova', 'XM1014': 'xm1014', 'Sawed-Off': 'sawedoff', 'MAG-7': 'mag7',
  'M249': 'para', 'Negev': 'negev', 'Zeus x27': 'taser', 'Smoke Grenade': 'smoke', 'Flashbang': 'flash',
  'High Explosive Grenade': 'he', 'Molotov': 'molotov', 'Incendiary Grenade': 'incendiary', 'Decoy Grenade': 'decoy',
  'C4 Explosive': 'c4',
};
// nome para mostrar, a partir de qualquer um dos dois da demo
const NOMES = { ...Object.fromEntries(Object.entries(INVENTARIO).map(([nome, chave]) => [chave, nome])), revolver: 'R8 Revolver', knife: 'Faca', headshot: 'Headshot',
  vest: 'Colete', vesthelm: 'Colete e capacete', defuse: 'Kit de desarme', c4: 'C4', world: 'Queda' };
const EXISTEM = new Set(('ak47 aug awp bizon c4 cz75 deagle decoy defuse duals famas fiveseven flash g3sg1 galil glock he '
  + 'headshot hkp2000 incendiary knife m4a1s m4a4 mac10 mag7 molotov mp5 mp7 mp9 negev nova p250 p90 para sawedoff scar '
  + 'scout sg556 smoke taser tec9 ump45 usp-s vest vesthelm xm1014').split(' '));

export const urlIcone = chave => `/icones/${chave}.svg`;
export const doInventario = nome => INVENTARIO[nome] || (/knife|bayonet|karambit|daggers/i.test(nome) ? 'knife' : null);
export function interno(nome) {
  const chave = chaveDe(nome);
  return EXISTEM.has(chave) ? chave : null;
}
function chaveDe(nome) {
  const n = nome.replace('weapon_', '').replace(/_off$/, '').replace('planted_', '');
  return /knife|bayonet/.test(n) ? 'knife' : INTERNO[n] || n;
}
const EM_PORTUGUES = { he: 'Granada HE', smoke: 'Smoke', flash: 'Flash', incendiary: 'Incendiária', c4: 'C4' };
export const nomeArma = nome => EM_PORTUGUES[INVENTARIO[nome] || chaveDe(nome)] || (INVENTARIO[nome] ? nome : NOMES[chaveDe(nome)] || nome);
export function imagem(chave, nome, classe = '') {
  const texto = esc(nomeArma(nome));
  return chave ? `<img class="${classe}" src="${urlIcone(chave)}" alt="${texto}" title="${texto}">` : texto;
}
/** Silhueta da arma pelo nome que vem na demo. */
export const silhueta = (nome, classe) => imagem(interno(nome), nome, classe);
