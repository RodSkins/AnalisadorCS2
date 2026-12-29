// Aba Clutches da partida: quem ficou sozinho no fim do round e no que deu (motor/clutches.py).
import { dataHora, esc, n, nomeMapa, qtd, relogio } from './util.js';
import { medidor, tabela } from './blocos.js';
import { termo } from './termos.js';

const LADO = { 2: ['tr', 'TR'], 3: ['ct', 'CT'] };
const ganhos = l => l.filter(c => c.venceu).length;
const barra = (nome, l) => l.length ? medidor(nome, 100 * ganhos(l) / l.length, `${ganhos(l)} de ${l.length}`) : medidor(nome, null, 'nenhum');

/** Uma linha por clutch. `quem` e `onde` vêm antes do resultado e do round; `alvo` são os atributos do botão. */
function linha(c, alvo, quem = '', onde = '') {
  const [classe, lado] = LADO[c.lado] || ['', ''], cor = c.venceu ? 'bom' : 'ruim';
  return `<div class="duelo-linha ${cor}"><span><b>${quem}1 contra ${c.contra}: <span class="${cor}">${c.venceu ? 'ganhou' : 'perdeu'}</span></b>
    <small>${onde}Round ${c.round + 1}${lado && `, de <span class="${classe}">${lado}</span>`} · ${qtd(c.kills, 'kill')} no clutch${c.venceu ? '' : c.vivo ? ' · sobreviveu' : ' · morreu'}</small></span>
    <button ${alvo}${c.radar ? '' : ' disabled'} title="Ver no replay 2D desde ${relogio(c.seg)} de round">▶ Rever</button></div>`;
}

const placar = l => { const g = ganhos(l), p = l.length - g; return `<div class="contra"><div><b class="bom">${g === 1 ? 'Ganho' : 'Ganhos'}</b><strong>${g}</strong></div><span>x</span><div><b class="ruim">${p === 1 ? 'Perdido' : 'Perdidos'}</b><strong>${p}</strong></div></div>`; };

/** `dela`: { jogador: clutches } da partida (rota clutches). */
export function clutches({ p, eu }, dela) {
  const meus = dela[eu.sid] || [], naPartida = c => `data-replay="${c.round}" data-seg="${c.seg}"`;
  const todos = p.jogadores.flatMap(x => (dela[x.sid] || []).map(c => ({ ...c, x }))).sort((a, b) => a.round - b.round || a.seg - b.seg);
  const time = t => `<div class="cx"><h2 class="${t === eu.time ? 'meu' : 'dele'}">${t === eu.time ? 'Seu time' : 'Adversários'}</h2>${tabela(['Jogador', 'Ganhou', 'Perdeu', 'Maior ganho'],
    p.jogadores.filter(x => x.time === t).map(x => { const l = dela[x.sid] || [], g = ganhos(l); return { x, g, perdeu: l.length - g, maior: Math.max(0, ...l.filter(c => c.venceu).map(c => c.contra)) }; })
      .sort((a, b) => b.g - a.g || b.maior - a.maior || a.perdeu - b.perdeu)
      .map(({ x, g, perdeu, maior }) => [{ html: x === eu ? `<b>${esc(x.nome)}</b>` : esc(x.nome) }, { html: g, classe: g ? 'bom' : '' }, { html: perdeu, classe: perdeu ? 'ruim' : '' }, maior ? `1 contra ${maior}` : '–']))}</div>`;
  return `<div class="cx"><h2>Seus ${termo('clutch', 'clutches')} nesta partida</h2>${meus.length ? placar(meus) + meus.map(c => linha(c, naPartida(c))).join('')
    : '<p>Você não ficou sozinho contra adversários em nenhum round desta partida.</p>'}</div>
    <div class="colunas">${time(eu.time)}${time(1 - eu.time)}</div>
    ${todos.length ? `<details class="mais"><summary>Ver todos os clutches da partida (${todos.length})</summary>${todos.map(c => linha(c, naPartida(c), `${esc(c.x.nome)}, `)).join('')}</details>` : ''}
    <div data-geral></div>`;
}

/** O total do jogador em todas as partidas, fechado no fim da aba. */
export function clutchesGerais({ partidas, lista: l }) {
  if (!l.length) return '';
  const g = ganhos(l), p = l.length - g, porMapa = Object.entries(Object.groupBy(l, c => c.mapa)).sort((a, b) => b[1].length - a[1].length);
  return `<details class="mais"><summary>Ver em todas as partidas: ${qtd(g, 'ganho')} e ${qtd(p, 'perdido')}</summary>
    <p class="nota">${n(100 * g / l.length, 0, '%')} de clutches ganhos em ${qtd(partidas, 'partida')}.${l.length < 10 ? ' Ainda são poucos: tome como indício.' : ''}</p>
    <div class="trio"><div class="cx"><h2>Contra quantos</h2>${[1, 2, 3, 4, 5].map(k => barra(`1 contra ${k}`, l.filter(c => c.contra === k))).join('')}</div>
      <div class="cx"><h2>Por lado</h2>${[2, 3].map(k => barra(`De ${LADO[k][1]}`, l.filter(c => c.lado === k))).join('')}</div>
      <div class="cx"><h2>Por mapa</h2>${porMapa.map(([m, x]) => barra(esc(nomeMapa(m)), x)).join('')}</div></div>
    ${l.map(c => linha(c, `data-clutch="${esc(c.id)}" data-no-round="${c.round}" data-no-seg="${c.seg}"`, '', `${esc(nomeMapa(c.mapa))}, ${dataHora(c.quando).slice(0, 10)} · `)).join('')}</details>`;
}
