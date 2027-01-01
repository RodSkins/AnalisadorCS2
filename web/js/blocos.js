// Pedaços de tela reaproveitados: cada função recebe dados e devolve HTML.
import { esc, fundoDaCapa, n, nomeMapa, qtd, solto } from './util.js';
import { imagem, interno } from './armas.js';
import { nota as avaliar, rotulo, rotuloDeColuna, selo, termo } from './termos.js';

// cores das faixas do Premier no CS2, de 5.000 em 5.000
const PREMIER = ['#b0c3d9', '#8cc6ff', '#6a7dff', '#b57bff', '#ee4df5', '#ff5d5d', '#ffd700'];
export const premier = (pontos, grande) => `<b class="premier${grande ? ' grande' : ''}" style="--tom:${PREMIER[Math.min(6, Math.floor(pontos / 5000))]}" title="Pontuação Premier">${pontos.toLocaleString('pt-BR')}</b>`;
/** Pontos ganhos ou perdidos. */
export const variacao = d => `<b class="${d >= 0 ? 'bom' : 'ruim'}">${d >= 0 ? '▲ +' : '▼ '}${n(d)}</b>`;

/** Cor para limites que não são de nenhum termo; os outros saem de nota(), em termos.js. */
export const faixa = (v, [bom, ruim]) => v === null || v === undefined ? '' : v >= bom ? 'bom' : v < ruim ? 'ruim' : 'medio';

export const numeros = itens => itens.map(([nome, valor, classe = '']) => `<div class="num"><b class="${classe}">${valor}</b><span class="rot">${rotulo(nome)}</span></div>`).join('');

/** Título da tela, o que ela responde e, à direita, o que mais houver. */
export const cabecalho = (titulo, texto, extra = '') => `<header class="cab"><div><h1>${titulo}</h1><p>${texto}</p></div>${extra}</header>`;

/** Imagem grande do mapa no alto da tela. `alto`, `titulo` (ao lado do nome) e `pe` já vêm em HTML; `nivel` é o do título; `itens` como em numeros(). */
export const capa = (mapa, { alto = '', titulo = '', itens = [], pe = '', nivel = 1 }) => `<div class="capa" style="${fundoDaCapa(mapa)}"><div class="entre alto">${alto}</div>
  <div class="entre baixo"><div class="nome"><h${nivel}>${esc(nomeMapa(mapa))}</h${nivel}>${titulo}</div><div class="nums">${numeros(itens)}</div></div>${pe}</div>`;

/** Números lado a lado. Item: [rótulo, valor, classe]. */
export const cartoes = itens => `<div class="fila">${itens.map(([nome, valor, classe = '']) =>
  `<div class="cx med"><div class="nome">${rotulo(nome)}</div><div class="val">${valor} ${selo(classe)}</div></div>`).join('')}</div>`;

/** Explicação longa, fechada até o usuário abrir. */
export const explica = (texto, nome = 'Como isto é medido') => `<details class="legenda"><summary>${nome}</summary><p class="nota">${texto}</p></details>`;

export const tabela = (cabecalho, linhas) => `<div class="rola"><table><tr>${cabecalho.map(c => `<th scope="col">${rotuloDeColuna(c)}</th>`).join('')}</tr>${
  linhas.map(l => `<tr>${l.map(v => `<td class="${v?.classe ?? ''}">${v?.html ?? esc(solto(v))}</td>`).join('')}</tr>`).join('')}</table></div>`;

/** Placar de um time. Coluna: { nome, valor(jogador), formato(valor, jogador) em HTML, limites: termo que dá a cor, maior: valor da barra cheia,
 *  topo: melhor valor da partida, que ganha a estrela, poucos(jogador): amostra pequena, fica em cinza }.
 *  folga: título comprido, coluna mais larga.
 *  grupos: [nome, quantas colunas], para quando são muitas. */
export function tabelaTime(nomeDoTime, meu, colunas, linhas, eu, grupos = null) {
  // a primeira coluna de cada grupo leva a linha que separa os assuntos, do título até a última linha
  const comecos = new Set((grupos || []).map((_, i) => grupos.slice(0, i).reduce((s, g) => s + g[1], 0))), inicio = i => comecos.has(i) ? 'inicio' : '';
  const corpo = linhas.map(x => `<tr class="${x.sid === eu ? 'eu' : ''}"><td title="${esc(x.nome)}">${meu ? esc(x.nome) : `<button type="button" class="ver-rival" data-rival="${esc(x.sid)}" title="Ver a mira e os duelos contra ${esc(x.nome)}">${esc(x.nome)}</button>`}</td>${
    colunas.map(({ valor, formato, limites, maior, topo, poucos }, i) => {
      const v = valor(x), falta = v === null || v === undefined, incerto = poucos?.(x), melhor = !incerto && !falta && v === topo;
      return `<td class="${incerto ? 'incerto' : limites ? avaliar(limites, v) : ''} ${maior ? 'barra-dado' : ''} ${inicio(i)}"${
        maior ? ` style="--pct:${(Math.max(v || 0, 0) / maior).toFixed(2)}"` : ''}>${melhor ? '<i class="estrela" title="Melhor da partida">★</i>' : ''}${formato ? formato(v, x) : falta ? '–' : solto(v)}</td>`;
    }).join('')}</tr>`).join('');
  // em tabela de largura fixa, só <col> alarga uma coluna que fica abaixo dos grupos
  const larguras = `<colgroup><col>${colunas.map(c => `<col${c.folga ? ' class="folga"' : ''}>`).join('')}</colgroup>`;
  const alto = grupos ? `<tr class="grupos"><th></th>${grupos.map(([nome, q]) => `<th colspan="${q}" scope="colgroup">${nome}</th>`).join('')}</tr>` : '';
  return `<div class="cx"><h2 class="${meu ? 'meu' : 'dele'}">${nomeDoTime}</h2><div class="rola"><table class="times ${colunas.length > 8 ? 'larga' : ''}" style="--time:var(--${meu ? 'meu-time' : 'adversario'})">${larguras}${alto}<tr><th scope="col">Jogador</th>${
    colunas.map((c, i) => `<th scope="col" class="${inicio(i)}">${rotuloDeColuna(c.nome)}</th>`).join('')}</tr>${corpo}</table></div></div>`;
}
/** Uma vez embaixo dos placares. */
export const CORES_DO_PLACAR = '<p class="nota"><b class="bom">Verde ▲</b>: bom. <b class="medio">Amarelo</b>: razoável. <b class="ruim">Vermelho ▼</b>: a melhorar. <i class="estrela">★</i>: o melhor da partida. Clique no nome de uma coluna para ver o que ela quer dizer, ou no nome de um adversário para comparar a mira dele com a sua.</p>';

export function barrasDeArmas(contagem, titulo = 'Kills por arma') {
  const itens = Object.entries(contagem).sort((a, b) => b[1] - a[1]);
  const maior = Math.max(1, ...itens.map(i => i[1]));
  return `<div class="cx"><h3>${esc(titulo)}</h3>${itens.map(([nome, n]) =>
    `<div class="barra-arma"><span>${imagem(interno(nome), nome, 'icone')}</span><div><i style="width:${100 * n / maior}%"></i></div><b>${n}</b></div>`).join('')}</div>`;
}

/** Nome, barra, porcentagem e um texto miúdo. */
const abertos = new Set();
export const guardarAberto = (nome, aberto) => aberto ? abertos.add(nome) : abertos.delete(nome);
/** Parte recolhida da tela. Continua como o jogador deixou quando a tela é refeita (o app avisa por guardarAberto). `sempre`: já vem aberta. */
export const recolhido = (nome, titulo, corpo, sempre = false) => corpo ? `<details class="mais" data-guarda="${nome}"${sempre || abertos.has(nome) ? ' open' : ''}><summary>${titulo}</summary>${corpo}</details>` : '';
export const medidor = (nome, v, miudo) => `<div class="medidor"><span>${nome}</span><div class="trilho"><i style="width:${v ?? 0}%"></i></div><b>${n(v, 0, '%')}</b><small>${miudo}</small></div>`;

/** `escolhido`: round com os detalhes abertos em `detalhe` (HTML). */
export function graficoImpacto(rounds, escolhido, detalhe) {
  const teto = Math.max(1, ...rounds.map(r => Math.abs(r.impacto)));
  const colunas = rounds.map(({ impacto: v, venceu }, i) => {
    const barra = `<i style="height:${Math.round(100 * Math.abs(v) / teto)}%"></i>`, texto = `Round ${i + 1}, ${venceu ? 'vencido' : 'perdido'}: impacto ${v >= 0 ? '+' : ''}${n(v, 2)}`;
    return `<button data-ver-round="${i}" aria-pressed="${i === escolhido}" title="${texto}" aria-label="${texto}"><span class="cima bom">${v > 0 ? barra : ''}</span>`
      + `<b class="${venceu ? 'bom' : 'ruim'}">${i + 1}</b><span class="baixo ruim">${v < 0 ? barra : ''}</span></button>`;
  }).join('');
  return `<div class="cx"><h2>Seu ${termo('impacto', 'impacto')} em cada round</h2><p class="nota">Para cima, você ajudou; para baixo, custou ao time. Número verde: round vencido. Clique num round para ver o que aconteceu.</p>
    <div class="rola"><div class="impacto">${colunas}</div></div>${detalhe}</div>`;
}

export function confronto(a, b, da, db) {
  const saldo = da.kills - db.kills;
  const barra = (rotulo, x, y) => {
    const total = x + y || 1;
    return `<div class="duelo"><b class="meu" style="text-align:right">${x}</b><div><div class="rot">${rotulo}</div><div class="divisao">
      <div style="width:${100 * x / total}%;background:var(--meu-time)"></div><div style="width:${100 * y / total}%;background:var(--adversario)"></div>
      </div></div><b class="dele">${y}</b></div>`;
  };
  return `<div class="cx"><div class="contra"><div><b class="meu">${esc(a)}</b><strong>${da.kills}</strong></div><span>x</span><div><b class="dele">${esc(b)}</b><strong>${db.kills}</strong></div></div>
    <p class="resultado-duelo">${saldo > 0 ? `Você levou a melhor: ${qtd(saldo, 'kill')} a mais.` : saldo < 0 ? `${esc(b)} levou a melhor: ${qtd(-saldo, 'kill')} a mais.` : 'Duelo empatado.'}</p>
    ${barra('Dano', da.dano, db.dano)}${barra('Kills na cabeça', da.hs, db.hs)}</div>`;
}

/** Linha com um ponto por partida ou sessão. Os textos são HTML por cima do desenho, para não encolherem com ele. */
export function linhaDoTempo(nome, rotulos, valores, nota = '') {
  let min = Math.min(...valores), max = Math.max(...valores);
  const folga = (max - min) * .15 || Math.abs(max) * .1 || 1;
  min = Math.max(0, min - folga); max += folga;
  const x = i => valores.length > 1 ? 100 * i / (valores.length - 1) : 50, y = v => 100 * (v - min) / (max - min);
  const casas = max - min < 1.5 ? 2 : max - min < 5 ? 1 : 0, ultimo = valores.length - 1;
  const grade = [0, .5, 1].map(f => min + (max - min) * f).map(v => `<div class="grade-y" style="bottom:${y(v)}%"><span>${n(v, casas)}</span></div>`).join('');
  const salto = Math.ceil(valores.length / 5);
  const lado = i => i < 2 ? 'comeco' : i > ultimo - 2 ? 'fim' : '';
  const pontos = valores.map((v, i) => `<button type="button" class="ponto ${lado(i)}" style="left:${x(i)}%;bottom:${y(v)}%" aria-label="${esc(rotulos[i])}: ${solto(v)}">${
    i === ultimo ? `<em>${solto(v)}</em>` : ''}<span>${esc(rotulos[i])}: <b>${solto(v)}</b></span></button>${
    (ultimo - i) % salto ? '' : `<span class="nome-x ${i === 0 ? 'comeco' : i === ultimo ? 'fim' : ''}" style="left:${x(i)}%">${esc(rotulos[i])}</span>`}`).join('');
  return `<div class="cx grafico"><h3>${rotulo(nome)}</h3>${nota}<div class="desenho">${grade}<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline points="${
    valores.map((v, i) => `${x(i)},${100 - y(v)}`).join(' ')}"/></svg>${pontos}</div></div>`;
}
