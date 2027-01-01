// Aba Clutches da partida: quem ficou sozinho no fim do round e no que deu (motor/clutches.py).
import { dataHora, esc, n, nomeMapa, qtd, relogio } from './util.js';
import { medidor, recolhido } from './blocos.js';
import { termo } from './termos.js';

const LADO = { 2: ['tr', 'TR'], 3: ['ct', 'CT'] };
const ganhos = l => l.filter(c => c.venceu).length;
const barra = (nome, l) => l.length ? medidor(nome, 100 * ganhos(l) / l.length, `${ganhos(l)} de ${l.length}`) : medidor(nome, null, 'nenhum');

/** Uma linha por clutch, para o total de todas as partidas. */
function linha(c) {
  const [classe, lado] = LADO[c.lado] || ['', ''], cor = c.venceu ? 'bom' : 'ruim';
  return `<div class="duelo-linha ${cor}"><span><b>1 contra ${c.contra}: <span class="${cor}">${c.venceu ? 'ganhou' : 'perdeu'}</span></b>
    <small>${esc(nomeMapa(c.mapa))}, ${dataHora(c.quando).slice(0, 10)} · Round ${c.round + 1}${lado && `, de <span class="${classe}">${lado}</span>`} · ${qtd(c.kills, 'kill')} no clutch${c.venceu ? '' : c.vivo ? ' · sobreviveu' : ' · morreu'}</small></span>
    <button data-clutch="${esc(c.id)}" data-no-round="${c.round}" data-no-seg="${c.seg}"${c.radar ? '' : ' disabled'} title="Ver no replay 2D desde ${relogio(c.seg)} de round">▶ Rever</button></div>`;
}

const RESULTADO = c => c.venceu ? ['bom', 'Ganhou'] : c.vivo ? ['medio', 'Guardou'] : ['ruim', 'Perdeu'];
/** Um clutch: abre o replay no instante em que ele ficou sozinho. */
function cartao(c, nome) {
  const [classe, texto] = RESULTADO(c);
  return `<button class="cartao-clutch ${classe}" data-replay="${c.round}" data-seg="${c.seg}"${c.radar ? '' : ' disabled'} title="Ver no replay 2D"
    aria-label="${esc(nome)}, round ${c.round + 1}, 1 contra ${c.contra}: ${texto.toLowerCase()}, ${qtd(c.kills, 'kill')}. Ver no replay 2D"><b>1 x ${c.contra}</b><span>${qtd(c.kills, 'kill')}</span><small>Round ${c.round + 1}</small><em>${texto}</em></button>`;
}

/** `dela`: { jogador: clutches } da partida (rota clutches). `lado`: 0, 2 (TR) ou 3 (CT). */
export function clutches({ p, eu }, dela, lado = 0) {
  const de = Object.fromEntries(p.jogadores.map(x => [x.sid, (dela[x.sid] || []).filter(c => !lado || c.lado === lado)]));
  const time = t => {
    // você primeiro; depois, quem teve mais
    const jogadores = p.jogadores.filter(x => x.time === t).sort((a, b) => (b === eu) - (a === eu) || de[b.sid].length - de[a.sid].length), l = jogadores.flatMap(x => de[x.sid]);
    const g = ganhos(l), guardou = l.filter(c => !c.venceu && c.vivo).length, perdeu = l.length - g - guardou;
    return `<div class="cx"><h2 class="${t === eu.time ? 'meu' : 'dele'}">${t === eu.time ? 'Seu time' : 'Adversários'}</h2>
      ${l.length ? `<div class="entre"><b class="bom">${qtd(g, 'ganho')}</b><span>${guardou ? `<b class="medio">${qtd(guardou, 'guardado')}</b> · ` : ''}<b class="ruim">${qtd(perdeu, 'perdido')}</b></span></div>
      <div class="divisao"><i class="v-bom" style="flex:${g}"></i><i class="v-medio" style="flex:${guardou}"></i><i class="v-ruim" style="flex:${perdeu}"></i></div>
      <p class="nota">${n(100 * g / l.length, 0, '%')} ganhos. Depois de ficarem sozinhos, os jogadores fizeram ${qtd(l.reduce((s, c) => s + c.kills, 0), 'kill')}.</p>` : '<p class="nota">Ninguém ficou sozinho contra o outro time.</p>'}
      ${recolhido(`clutches-${t === eu.time ? 'meus' : 'deles'}`, 'Ver os clutches de cada jogador', jogadores.map(x => `<div class="clutches-de ${x === eu ? 'eu' : ''}"><b title="${esc(x.nome)}">${esc(x.nome)}</b><div>${de[x.sid].map(c => cartao(c, x.nome)).join('') || '<span class="suave">nenhum</span>'}</div></div>`).join(''))}</div>`;
  };
  const meus = de[eu.sid], g = ganhos(meus);
  return `<div class="entre"><h2>${termo('clutch', 'Clutches')} da partida: ${meus.length ? `você ganhou ${g} de ${meus.length}` : 'você não ficou sozinho em nenhum'}</h2>
    <div class="escolha" role="group" aria-label="Lado">${[[0, 'TR e CT'], [2, 'De TR'], [3, 'De CT']].map(([k, nome]) => `<button data-lado-clutch="${k}" aria-pressed="${k === lado}">${nome}</button>`).join('')}</div></div>
    ${meus.length ? `<div class="meus-clutches">${meus.map(c => cartao(c, eu.nome)).join('')}</div>` : ''}<p class="nota">Cada cartão é uma vez em que você ficou sozinho contra um ou mais adversários. "Guardou" é quem perdeu o round, mas saiu vivo com a arma. Clique para ver no replay.</p>
    <div class="colunas">${time(eu.time)}${time(1 - eu.time)}</div><div data-geral></div>`;
}

/** O total do jogador em todas as partidas, fechado no fim da aba. */
export function clutchesGerais({ partidas, lista: l }) {
  if (!l.length) return '';
  const g = ganhos(l), p = l.length - g, porMapa = Object.entries(Object.groupBy(l, c => c.mapa)).sort((a, b) => b[1].length - a[1].length);
  return `<details class="mais"><summary>Ver seus clutches em todas as partidas: ${qtd(g, 'ganho')} e ${qtd(p, 'perdido')}</summary>
    <p class="nota">${n(100 * g / l.length, 0, '%')} de clutches ganhos em ${qtd(partidas, 'partida')}.${l.length < 10 ? ' Ainda são poucos: tome como indício.' : ''}</p>
    <div class="trio"><div class="cx"><h2>Contra quantos</h2>${[1, 2, 3, 4, 5].map(k => barra(`1 contra ${k}`, l.filter(c => c.contra === k))).join('')}</div>
      <div class="cx"><h2>Por lado</h2>${[2, 3].map(k => barra(`De ${LADO[k][1]}`, l.filter(c => c.lado === k))).join('')}</div>
      <div class="cx"><h2>Por mapa</h2>${porMapa.map(([m, x]) => barra(esc(nomeMapa(m)), x)).join('')}</div></div>
    ${l.map(linha).join('')}</details>`;
}
