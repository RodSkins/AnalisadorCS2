// Funções usadas por todas as telas.
export const el = id => document.getElementById(id);
export const esc = s => String(s).replace(/[&<>"']/g, x => `&#${x.charCodeAt(0)};`);
/** Ícone de linha; `cheio` para os preenchidos. */
export const svg = (d, classe = '') => `<svg class="ic ${classe}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
export const cor = nome => getComputedStyle(document.documentElement).getPropertyValue(`--${nome}`).trim();
export const nomeMapa = m => { const n = m.replace('de_', ''); return n.charAt(0).toUpperCase() + n.slice(1); };
// criar um formatador custa caro, e a tela inicial é conferida a cada poucos segundos: cada um é feito uma vez só
const formatos = {};
const formato = (min, max) => formatos[`${min}-${max}`] ??= new Intl.NumberFormat('pt-BR', { minimumFractionDigits: min, maximumFractionDigits: max });
/** Número em português: vírgula nos decimais, ponto nos milhares, traço quando falta. */
export const n = (v, casas = 0, fim = '') => v === null || v === undefined ? '–' : formato(casas, casas).format(v) + fim;
// valor de tabela sem formato próprio: inteiro fica inteiro
export const solto = v => typeof v === 'number' ? formato(0, 2).format(v) : v;
export const qtd = (v, nome) => `${n(v)} ${nome}${v === 1 ? '' : 's'}`;
export const relogio = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
export const tempo = min => min < 60 ? `${Math.round(min)} min` : `${Math.floor(min / 60)}h${String(Math.floor(min % 60)).padStart(2, '0')}`;
export const media = v => v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
// imagem do mapa para usar atrás dos cartões (classe .com-mapa)
export const fundoDoMapa = m => {
  if (!/^[a-z0-9_]+$/.test(m)) return '';
  reduzir(m);
  return `--mapa:var(--thumb_${m})`;
};
// a capa é grande demais para a cópia reduzida: usa a original, uma por tela, com a reduzida por trás enquanto carrega
export const fundoDaCapa = m => { const f = fundoDoMapa(m); return f && `${f};--capa:url(/mapas/thumb_${m}.png)`; };
// a imagem original tem 1920 px e ocupa 8 MB aberta; os cartões usam uma cópia de 960, uma por vez para não somar
const reduzidas = new Set();
let filaDeImagens = Promise.resolve();
function reduzir(m) {
  if (reduzidas.has(m)) return;
  reduzidas.add(m);
  const url = `/mapas/thumb_${m}.png`, usar = u => document.documentElement.style.setProperty(`--thumb_${m}`, `url(${u})`);
  filaDeImagens = filaDeImagens.then(async () => {
    const r = await fetch(url);
    if (!r.ok) { reduzidas.delete(m); return; }
    const img = await createImageBitmap(await r.blob(), { resizeWidth: 960, resizeHeight: 540, resizeQuality: 'high' });
    const c = document.createElement('canvas');
    c.width = 960; c.height = 540;
    c.getContext('2d').drawImage(img, 0, 0);
    img.close();
    const menor = await new Promise(ok => c.toBlob(ok, 'image/jpeg', .88));
    c.width = c.height = 0;
    usar(URL.createObjectURL(menor));
  }).catch(() => usar(url));
}
// nomes dos lugares em português; por mapa ('' vale para todos); preenchido ao abrir (a lista é a de motor/lugares.py)
export const LUGARES = {};
export const lugar = (nome, mapa) => LUGARES[mapa]?.[nome] || LUGARES['']?.[nome] || nome.replace(/([a-z])(?=[A-Z])/g, '$1 ');
/** Modo de jogo (motor/modos.py). */
export const MODOS = { premier: 'Premier', competitivo: 'Competitivo', braco: 'Braço Direito' };
export const tamanho = bytes => bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1).replace('.', ',')} GB` : `${Math.round(bytes / 1e6)} MB`;
export const metros = (a, b) => a[0] === null || b[0] === null ? null : Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) * .0254;
const dois = n => String(n).padStart(2, '0');
export const dataHora = seg => {
  const d = new Date(seg * 1000);
  return `${dois(d.getDate())}/${dois(d.getMonth() + 1)}/${d.getFullYear()} ${dois(d.getHours())}:${dois(d.getMinutes())}`;
};

async function pedir(rota, opcoes) {
  const r = await fetch(`/api/${rota}`, { ...opcoes, headers: { 'X-Analisador': '1' } });
  const dados = await r.json();
  if (!r.ok) throw new Error(dados.erro || `Erro ${r.status}`);
  return dados;
}
export const ler = (rota, args = {}) => pedir(`${rota}?${new URLSearchParams(args)}`);
export const mandar = (rota, corpo = {}) => pedir(rota, { method: 'POST', body: JSON.stringify(corpo) });
