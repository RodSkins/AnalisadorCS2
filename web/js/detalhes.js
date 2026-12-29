// Aba Detalhes: os 10 jogadores lado a lado, um assunto por vez. `extra` é a rota detalhes (motor/detalhes.py): null enquanto carrega.
import { esc, n, qtd, relogio } from './util.js';
import { silhueta } from './armas.js';
import { barrasDeArmas, tabela } from './blocos.js';
import { medida, valor as comUnidade } from './termos.js';
import { placar } from './telas.js';

const PARTES = [['geral', 'Geral'], ['mira', 'Mira'], ['atividade', 'Atividade'], ['trocas', 'Trocas'], ['abertura', 'Primeiro duelo']];
const fixo = casas => v => n(v, casas), porcento = v => n(v, 0, '%');
const coluna = (nome, k, formato, limites, melhor) => ({ nome, valor: x => x[k], formato, limites, melhor });
const botoes = (atributo, itens, atual, nome) => `<div class="escolha" role="group" aria-label="${nome}">${itens.map(([k, texto]) =>
  `<button data-${atributo}="${k}" aria-pressed="${k === atual}">${texto}</button>`).join('')}</div>`;
/** "3 (75%)": quantos e a parte do total. */
const parte = (v, total) => `${n(v)}${total ? ` <small>${n(100 * v / total, 0, '%')}</small>` : ''}`;

function geral(ctx) {
  const armas = {};
  for (const m of ctx.p.mortes) if (m.de === ctx.eu.sid && m.inimigo) armas[m.arma] = (armas[m.arma] || 0) + 1;
  return `${placar(ctx, [coluna('Kills', 'kills', null, null, 1), coluna('Assist.', 'assist', null, null, 1), coluna('Mortes', 'mortes'), coluna('K/D', 'kd', fixo(2), 'kd', 1),
    coluna('Rating', 'rating', fixo(2), 'rating', 1), coluna('ADR', 'adr', fixo(0), 'adr', 1), coluna('KAST', 'kast', porcento, 'kast', 1), coluna('HS', 'hs', porcento),
    coluna('2K', 'm2'), coluna('3K', 'm3'), coluna('4K', 'm4'), coluna('5K', 'm5')], 'kills', [['Kills e mortes', 4], ['Rendimento', 4], ['Rounds com várias kills', 4]])}
    ${Object.keys(armas).length ? barrasDeArmas(armas, 'Com que arma você matou') : ''}`;
}

// [medida, menor é melhor]; as que têm limite conhecido ganham cor
const MIRA = [['a_vista'], ['acerto'], ['cabeca'], ['ate_acertar', true], ['reacao', true], ['mira', true], ['parado'], ['recuo']];
function mira(ctx, extra) {
  const { eu } = ctx, { parado, angulo, tiros } = eu.mira;
  const pessoal = `<h2>Sua mira nesta partida</h2><div class="colunas"><div class="cx">${medida('parado_rifle', parado, 'das suas rajadas de rifle começaram com você parado')}</div>
    <div class="cx">${medida('ajuste', angulo, `da sua mira até o adversário, 0,5 s antes do primeiro dano. ${qtd(tiros, 'rajada')} no total`)}</div></div>`;
  if (!extra.completa) {
    return `<div class="dica">${extra.motivo ?? 'Esta partida foi analisada antes de o app medir a mira de todos, e a demo já foi apagada. Aparece só o que ficou guardado.'}</div>
      ${placar(ctx, [{ nome: 'Parado', valor: x => x.mira.parado, formato: porcento, limites: 'parado_rifle', melhor: 1 },
    { nome: 'Ajuste', valor: x => x.mira.angulo, formato: v => n(v, 1, '°'), melhor: -1 }, coluna('Headshot', 'hs', porcento, null, 1)], 'kills')}${pessoal}`;
  }
  const colunas = MIRA.map(([k, menor]) => {
    const de = x => extra.mira[x.sid]?.[k] ?? [null, 0, 1];
    return { nome: `mira:${k}`, valor: x => de(x)[0], formato: v => comUnidade(k, v), limites: k, melhor: menor ? -1 : 1,
      poucos: x => { const [, q, minimo] = de(x); return q < minimo; } };
  });
  return `${placar(ctx, [...colunas, coluna('Headshot', 'hs', porcento)], x => extra.mira[x.sid]?.a_vista[0] ?? 0,
    [['Acertos', 3], ['Rapidez', 2], ['Controle', 3], ['Kills', 1]])}<p class="nota">Números em cinza saíram de poucos lances: tome como indício. Esses números não recebem cor nem ★.</p>${pessoal}`;
}

function atividade(ctx, extra) {
  const { p } = ctx, vivo = x => x.por_round.filter(r => !r.d).length;
  const dano = x => Object.values(p.duelos[x.sid] || {}).reduce((s, d) => s + d.dano, 0);
  const c = (nome, valor, formato) => ({ nome, valor, formato, melhor: 1, barra: true });
  return placar(ctx, [c('Dano total', dano), c('Dano de HE', x => x.util.dano_he), c('Dano de fogo', x => x.util.dano_fogo), c('Cegados', x => x.util.cegados),
    c('Tiros', x => extra.tiros[x.sid] || 0), c('Rounds em que sobreviveu', vivo, (v, x) => parte(v, x.rounds))], dano);
}

function trocas(ctx, extra) {
  const c = (nome, lista, i) => ({ nome, valor: x => extra.trocas[x.sid]?.[lista][i] ?? 0, melhor: i === 2 ? 1 : 0, barra: true,
    formato: (v, x) => i ? parte(v, extra.trocas[x.sid]?.[lista][0]) : n(v) });
  return `${placar(ctx, [c('Pôde vingar', 'vingar', 0), c('Tentou', 'vingar', 1), c('Vingou', 'vingar', 2), c('Podia ser vingado', 'vingado', 0), c('Tentaram', 'vingado', 1), c('Foi vingado', 'vingado', 2)],
    x => extra.trocas[x.sid]?.vingar[2] ?? 0, [['Quando um companheiro morreu', 3], ['Quando o próprio jogador morreu', 3]])}
    <p class="nota">Chances: mortes que dava para vingar, porque ${extra.completa ? 'um companheiro vivo viu o assassino pouco antes ou em até 4 segundos depois' : 'havia um companheiro vivo a até 8 metros (sem a demo, não dá para saber quem viu o assassino)'}. Tentou: atirou nesse tempo. As porcentagens são sobre as chances.</p>`;
}

/** A primeira kill de cada round: quem abriu, em quem, e se a morte foi vingada em até 5 s. */
export function aberturas(p) {
  const vistos = new Set();
  return p.mortes.flatMap((m, i) => {
    if (!m.inimigo || !m.de || vistos.has(m.round)) return [];
    vistos.add(m.round);
    return [{ ...m, vingada: p.mortes.slice(i + 1).some(v => v.round === m.round && v.em === m.de && v.inimigo && v.seg - m.seg <= 5) }];
  });
}
const maisComum = l => { const g = Object.entries(Object.groupBy(l, x => x)).sort((a, b) => b[1].length - a[1].length)[0]; return g?.[0]; };
function abertura(ctx, lado) {
  const { p } = ctx, nomes = Object.fromEntries(p.jogadores.map(x => [x.sid, x.nome]));
  const lados = Object.fromEntries(p.jogadores.map(x => [x.sid, new Map(x.economia.map(e => [e.round, e.lado]))]));
  const todas = aberturas(p), de = {};
  for (const x of p.jogadores) {
    const vale = m => !lado || lados[x.sid].get(m.round) === lado;
    const ganhou = todas.filter(m => m.de === x.sid && vale(m)), perdeu = todas.filter(m => m.em === x.sid && vale(m));
    de[x.sid] = { ganhou, perdeu, total: ganhou.length + perdeu.length, rounds: lado ? [...lados[x.sid].values()].filter(l => l === lado).length : x.rounds };
  }
  const c = (nome, valor, total, melhor) => ({ nome, valor: x => valor(de[x.sid]), formato: (v, x) => v === null ? '–' : parte(v, total(de[x.sid])), melhor, barra: true });
  const arma = l => { const a = maisComum(l.map(m => m.arma)); return a ? silhueta(a, 'icone') : '–'; };
  const sigla = (sid, r) => { const l = lados[sid]?.get(r); return l ? ` <small class="${l === 3 ? 'ct' : 'tr'}">${l === 3 ? 'CT' : 'TR'}</small>` : ''; };
  const linhas = todas.filter(m => !lado || lados[ctx.eu.sid].get(m.round) === lado).map(m => [m.round + 1, { html: esc(nomes[m.de] ?? '?') + sigla(m.de, m.round), classe: 'texto' },
    { html: silhueta(m.arma, 'icone'), classe: 'texto' }, { html: esc(nomes[m.em] ?? '?') + sigla(m.em, m.round), classe: 'texto' }, relogio(m.seg), m.vingada ? 'sim' : 'não',
    { html: `<button data-replay="${m.round}" data-seg="${m.seg}"${p.radar ? '' : ' disabled'} aria-label="Ver o round ${m.round + 1} no replay 2D" title="Ver no replay 2D">▶</button>` }]);
  return `${botoes('lado', [[0, 'TR e CT'], [2, 'De TR'], [3, 'De CT']], lado, 'Lado')}
    ${placar(ctx, [c('Disputou', d => d.total, d => d.rounds), c('Ganhou', d => d.total ? d.ganhou.length : null, d => d.total, 1), c('Morte vingada', d => d.perdeu.length ? d.perdeu.filter(m => m.vingada).length : null, d => d.perdeu.length),
    { nome: 'Vítima mais comum', valor: x => maisComum(de[x.sid].ganhou.map(m => m.em)), formato: v => v ? `<span class="corta" title="${esc(nomes[v] ?? '?')}">${esc(nomes[v] ?? '?')}</span>` : '–' },
    { nome: 'Arma com que matou', valor: x => arma(de[x.sid].ganhou), formato: v => v }, { nome: 'Arma que matou o jogador', valor: x => arma(de[x.sid].perdeu), formato: v => v }], x => de[x.sid].ganhou.length)}
    <div class="cx lista-aberturas"><h2>O primeiro duelo de cada round</h2>${linhas.length ? tabela(['Round', 'Quem matou', 'Arma', 'Quem morreu', 'Tempo', 'Vingada', 'Replay'], linhas) : '<p class="nota">Nenhum primeiro duelo deste lado.</p>'}</div>`;
}

/** `qual`: a parte aberta; `lado`: 0, 2 (TR) ou 3 (CT), só no primeiro duelo. */
export function detalhes(ctx, qual, lado, extra) {
  const precisa = { mira, atividade, trocas }[qual];
  const corpo = qual === 'abertura' ? abertura(ctx, lado) : !precisa ? geral(ctx) : !extra ? '<div class="espera">Contando tiros e trocas...</div>'
    : extra.erro ? `<div class="dica">Não consegui montar esta parte: ${esc(extra.erro)}</div>` : precisa(ctx, extra);
  return botoes('parte', PARTES, qual, 'Assunto') + corpo;
}
