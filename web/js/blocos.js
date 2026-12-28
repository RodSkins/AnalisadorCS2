// Pedaços de tela reaproveitados: cada função recebe dados e devolve HTML.
import { esc, fundoDaCapa, n, nomeMapa, solto } from './util.js';
import { imagem, interno } from './armas.js';

// cores das faixas do Premier no CS2, de 5.000 em 5.000
const PREMIER = ['#b0c3d9', '#8cc6ff', '#6a7dff', '#b57bff', '#ee4df5', '#ff5d5d', '#ffd700'];
export const premier = (pontos, grande) => `<b class="premier${grande ? ' grande' : ''}" style="--tom:${PREMIER[Math.min(6, Math.floor(pontos / 5000))]}" title="Pontuação Premier">${pontos.toLocaleString('pt-BR')}</b>`;

export const faixa = (v, [bom, ruim]) => v >= bom ? 'bom' : v < ruim ? 'ruim' : '';

export const numeros = itens => itens.map(([rotulo, valor, classe = '']) => `<div class="num"><b class="${classe}">${valor}</b><span class="rot">${rotulo}</span></div>`).join('');

/** Imagem grande do mapa no alto da tela. `alto`, `titulo` (ao lado do nome) e `pe` já vêm em HTML; `itens` como em numeros(). */
export const capa = (mapa, { alto = '', titulo = '', itens = [], pe = '' }) => `<div class="capa" style="${fundoDaCapa(mapa)}"><div class="entre alto">${alto}</div>
  <div class="entre baixo"><div class="nome"><h1>${esc(nomeMapa(mapa))}</h1>${titulo}</div><div class="nums">${numeros(itens)}</div></div>${pe}</div>`;

export const cartoes = itens => `<div class="fila">${itens.map(([rotulo, valor, classe = '']) =>
  `<div class="cx cartao"><div class="rot">${rotulo}</div><b class="${classe}">${valor}</b></div>`).join('')}</div>`;

// o que cada sigla quer dizer: aparece ao passar o mouse e na legenda dos placares
const AJUDA = {
  Rating: 'Nota geral. 1,00 é a média; acima de 1,10 é muito bom', 'K/D': 'Kills divididas por mortes', ADR: 'Dano médio por round',
  KAST: 'Rounds em que matou, deu assistência, sobreviveu ou foi trocado', 'Dano util.': 'Dano com HE e molotov', Premier: 'Pontuação antes da partida',
  '+/-': 'Kills menos mortes', HS: 'Kills de headshot', '2K': 'Rounds com 2 kills', '3K+': 'Rounds com 3 kills ou mais',
  '1ª kill': 'Vezes em que abriu o round matando', '1ª morte': 'Vezes em que foi o primeiro a morrer', Trocas: 'Matou quem tinha acabado de matar um companheiro',
  Cegados: 'Inimigos cegos por mais de 1 s', 'Gran.': 'Granadas jogadas', 'Seg. cego': 'Segundos de cegueira somados em inimigos', 'Assist. flash': 'Kills de companheiros em inimigos que você cegou',
  Sobraram: 'Granadas que ainda tinha ao morrer', Equipamento: 'Valor do que carregava no começo do round',
};
const titulo = c => AJUDA[c] ? `<th class="ajuda" title="${AJUDA[c]}">${c}</th>` : `<th>${c}</th>`;
/** Legenda das siglas usadas, fechada até o usuário abrir. */
export const legenda = colunas => `<details class="legenda"><summary>O que significa cada coluna</summary><dl>${colunas.filter(c => AJUDA[c]).map(c => `<div><dt>${c}</dt><dd>${AJUDA[c]}</dd></div>`).join('')}</dl></details>`;

/** Explicação longa, fechada até o usuário abrir. */
export const explica = (texto, nome = 'Como isto é medido') => `<details class="legenda"><summary>${nome}</summary><p class="nota">${texto}</p></details>`;

export const tabela = (cabecalho, linhas) => `<div class="rola"><table><tr>${cabecalho.map(titulo).join('')}</tr>${
  linhas.map(l => `<tr>${l.map(v => `<td>${v?.html ?? esc(solto(v))}</td>`).join('')}</tr>`).join('')}</table></div>`;

// colunas: [cabeçalho, valor(jogador), formato, [bom, ruim] ou null, maior valor para a barra ou null]
export function tabelaTime(nomeDoTime, meu, colunas, linhas, eu) {
  const corpo = linhas.map(x => `<tr class="${x.sid === eu ? 'eu' : ''}"><td>${esc(x.nome)}</td>${
    colunas.map(([, valor, formato, limites, maior]) => {
      const v = valor(x);
      return `<td class="${limites ? faixa(v, limites) : ''} ${maior ? 'barra-dado' : ''}"${
        maior ? ` style="--pct:${(Math.max(v, 0) / maior).toFixed(2)}"` : ''}>${formato ? formato(v) : solto(v)}</td>`;
    }).join('')}</tr>`).join('');
  return `<div class="cx rola"><table class="times" style="--time:var(--${meu ? 'meu-time' : 'adversario'})"><tr><th>${nomeDoTime}</th>${
    colunas.map(c => titulo(c[0])).join('')}</tr>${corpo}</table></div>`;
}

export function barrasDeArmas(contagem) {
  const itens = Object.entries(contagem).sort((a, b) => b[1] - a[1]);
  const maior = Math.max(1, ...itens.map(i => i[1]));
  return `<div class="cx"><h3>Kills por arma</h3>${itens.map(([nome, n]) =>
    `<div class="barra-arma"><span>${imagem(interno(nome), nome, 'icone')}</span><div><i style="width:${100 * n / maior}%"></i></div><b>${n}</b></div>`).join('')}</div>`;
}

export function graficoImpacto(rounds) {
  const teto = Math.max(1, ...rounds.map(r => Math.abs(r.impacto)));
  const colunas = rounds.map(({ impacto: v, venceu }, i) => {
    const barra = `<i style="height:${Math.round(110 * Math.abs(v) / teto)}px"></i>`;
    return `<div title="Round ${i + 1}: ${v >= 0 ? '+' : ''}${n(v, 2)}"><div class="cima bom">${v > 0 ? barra : ''}</div>`
      + `<div class="baixo ruim">${v < 0 ? barra : ''}</div><b class="${venceu ? 'bom' : 'ruim'}">${i + 1}</b></div>`;
  }).join('');
  return `<div class="cx"><h3>Impacto por round</h3><div class="impacto">${colunas}</div>
    <div class="rot" style="margin-top:10px">Número verde: round vencido · vermelho: perdido</div></div>`;
}

export function confronto(a, b, da, db) {
  const barra = (rotulo, x, y) => {
    const total = x + y || 1;
    return `<div class="duelo"><b class="meu" style="text-align:right">${x}</b><div><div class="rot">${rotulo}</div><div class="divisao">
      <div style="width:${100 * x / total}%;background:var(--meu-time)"></div><div style="width:${100 * y / total}%;background:var(--adversario)"></div>
      </div></div><b class="dele">${y}</b></div>`;
  };
  return `<div class="cx"><div class="entre" style="font-size:18px;font-weight:800"><span class="meu">${esc(a)}</span><span class="dele">${esc(b)}</span></div>
    ${barra('Kills', da.kills, db.kills)}${barra('Dano', da.dano, db.dano)}${barra('Headshots', da.hs, db.hs)}</div>`;
}

export function linhaDoTempo(nome, rotulos, valores) {
  const L = 600, A = 220, esq = 44, dir = 14, topo = 12, base = 26;
  let min = Math.min(...valores), max = Math.max(...valores);
  const folga = (max - min) * .15 || Math.abs(max) * .1 || 1;
  min = Math.max(0, min - folga); max += folga;
  const x = i => esq + (L - esq - dir) * (valores.length > 1 ? i / (valores.length - 1) : .5);
  const y = v => topo + (A - topo - base) * (1 - (v - min) / (max - min));
  const casas = max - min < 1.5 ? 2 : max - min < 5 ? 1 : 0;
  const grade = [0, .5, 1].map(f => min + (max - min) * f).map(v =>
    `<line x1="${esq}" x2="${L - dir}" y1="${y(v)}" y2="${y(v)}"/><text x="${esq - 6}" y="${y(v) + 4}" text-anchor="end">${n(v, casas)}</text>`).join('');
  const salto = Math.ceil(valores.length / 5);
  const nomes = rotulos.map((r, i) => i % salto ? '' : `<text x="${x(i)}" y="${A - 6}" text-anchor="${i ? i === valores.length - 1 ? 'end' : 'middle' : 'start'}">${esc(r)}</text>`).join('');
  return `<div class="cx grafico"><h3>${nome}</h3><svg class="linha-tempo" viewBox="0 0 ${L} ${A}" role="img" aria-label="${nome}">${grade}${nomes}
    <polyline points="${valores.map((v, i) => `${x(i)},${y(v)}`).join(' ')}"/>${
    valores.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="4.5"><title>${esc(rotulos[i])}: ${solto(v)}</title></circle>`).join('')}</svg></div>`;
}
