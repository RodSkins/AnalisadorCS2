// Tela Partidas e demos: a lista de tudo o que foi analisado e do que ainda ocupa espaço no disco.
import { esc, MODOS, qtd, svg, tamanho } from './util.js';

const LIXO = svg('<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>'), FILME = svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 5v14M16 5v14M3 12h18"/>'),
  PAPEL = svg('<path d="M6 3h8l4 4v14H6zM9 12h6M9 16h6"/>'), ALVO = svg('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>');
const porDia = new Intl.DateTimeFormat('pt-BR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }), porHora = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit' });
// a lista é conferida a cada poucos segundos, e formatar datas é a parte cara dela
const feitas = new Map();
const quando = s => { if (!feitas.has(s)) { const d = new Date(s * 1000); feitas.set(s, [porDia.format(d).replace(/^./, x => x.toUpperCase()), porHora.format(d)]); } return feitas.get(s); };
const dia = s => quando(s)[0], hora = s => quando(s)[1];

const pronta = m => m.situacao === 'pronta';
const FILTROS = [['todas', 'Todas', m => !m.treino], ['demo', 'Com demo', m => !m.treino && !m.guardada], ['analise', 'Só análise', m => !m.treino && m.guardada],
  ['falta', 'Por analisar', m => !m.treino && !pronta(m)], ['treino', 'Treinos', m => m.treino]];

function arquivo(m) {
  if (m.guardada) return `<div class="arq">${PAPEL}<span>Só a análise<small>demo já apagada</small></span></div>`;
  const [titulo, detalhe] = m.treino ? [`Demo, ${tamanho(m.tamanho)}`, 'gravação de treino'] : pronta(m) ? ['Análise e demo', `${tamanho(m.tamanho)} no disco`] : [`Demo, ${tamanho(m.tamanho)}`, m.extra || 'ainda não analisada'];
  return `<div class="arq tem">${FILME}<span>${titulo}<small class="${m.situacao === 'erro' ? 'ruim' : ''}" title="${esc(m.erro || '')}">${esc(detalhe)}</small></span></div>`;
}
function botoes(m) {
  const id = esc(m.id), oQue = m.guardada ? 'Apagar a análise' : 'Apagar a demo';
  const principais = m.treino ? '<button data-ver-treino>Ver treino</button>'
    : pronta(m) ? `<button data-abrir-partida="${id}">Abrir análise</button><button data-abrir-replay="${id}">Replay 2D</button>`
      : m.situacao === 'nova' || m.situacao === 'erro' ? `<button data-analisar="${id}">${m.situacao === 'erro' ? 'Tentar de novo' : 'Analisar'}</button>` : '';
  // a demo que está sendo lida não pode ser apagada
  return `<div class="bts">${principais}${m.situacao === 'lendo' ? '' : `<button class="so-ic" data-apagar="${id}" title="${oQue}" aria-label="${oQue}: ${esc(m.titulo)}, ${hora(m.data)}">${LIXO}</button>`}</div>`;
}
const perda = m => m.treino ? 'Apagar a demo? Os números já lidos continuam em Treino.' : m.guardada ? 'Apagar a análise? A partida some da lista e não volta.'
  : pronta(m) ? `Apagar a demo e liberar ${tamanho(m.tamanho)}? A análise e o replay 2D continuam.` : 'Apagar a demo? Ela ainda não foi analisada, e você perde esta partida.';

function linha(m, apagando) {
  const [cor, texto] = { venceu: ['bom', 'Vitória'], perdeu: ['ruim', 'Derrota'], empatou: ['medio', 'Empate'] }[m.classe] || ['', ''];
  const id = esc(m.id);
  return `<li class="jogo" title="${esc(m.nome)}"><div class="mini" style="${m.fundo}">${m.fundo ? '' : m.treino ? ALVO : FILME}</div>
    <div class="nome"><b>${esc(m.titulo)}</b><small>${hora(m.data)}${m.modo ? ` · ${MODOS[m.modo]}` : ''}</small><small class="junto">${m.numeros}</small></div>
    <div class="placar"><small class="${cor}">${texto}</small>${m.placar.replace(':', ' x ')}</div>
    ${apagando === m.id ? `<div class="confirma" role="group" aria-label="Confirmar"><p>${perda(m)}</p><button class="perigo" data-apagar="${id}" data-certeza="1">${m.guardada ? 'Apagar análise' : 'Apagar demo'}</button><button data-apagar="">Cancelar</button></div>`
    : `<div class="kad"><small>${m.numeros}</small></div>${arquivo(m)}${botoes(m)}`}</li>`;
}

/** Partes da tela, em HTML. `itens`: as partidas e os treinos do estado, com os campos de `resumo` (app.js). */
export function partidasEDemos(itens, { filtro, mapa, modo = '', apagando, pastaOk }) {
  const jogos = itens.filter(m => !m.treino), demos = itens.filter(m => !m.guardada), ocupa = tamanho(demos.reduce((s, m) => s + m.tamanho, 0)), prontas = jogos.filter(pronta).length;
  const doFiltro = FILTROS.find(f => f[0] === filtro)[2], mapas = [...new Set(jogos.filter(m => m.fundo).map(m => m.titulo))].sort();
  const vistos = itens.filter(m => doFiltro(m) && (m.treino || (!mapa || m.titulo === mapa) && (!modo || (m.modo ?? 'sem') === modo))).sort((a, b) => b.data - a.data), dias = new Map();
  for (const m of vistos) { const d = dia(m.data); if (!dias.has(d)) dias.set(d, []); dias.get(d).push(m); }
  return {
    resumo: `${qtd(prontas, 'partida')} ${prontas === 1 ? 'analisada' : 'analisadas'} · ${qtd(demos.length, 'demo')} no computador, ${ocupa}`,
    chips: FILTROS.map(([k, nome, f]) => [k, nome, itens.filter(f).length]).filter(([k, , n]) => n || k === 'todas' || k === filtro)
      .map(([k, nome, n]) => `<button class="chip" data-filtro="${k}" aria-pressed="${k === filtro}">${nome} <b>${n}</b></button>`).join(''),
    mapas: ['', ...mapas].map(x => `<option value="${esc(x)}">${esc(x) || 'todos'}</option>`).join(''),
    modos: [['', 'todos'], ...Object.entries(MODOS).filter(([k]) => k === modo || k !== 'braco' || jogos.some(m => m.modo === k)), ...(modo === 'sem' || jogos.some(m => pronta(m) && !m.modo) ? [['sem', 'não identificado']] : [])].map(([k, x]) => `<option value="${k}">${x}</option>`).join(''),
    lista: [...dias].map(([d, l]) => `<h2>${d}</h2><ul>${l.map(m => linha(m, apagando)).join('')}</ul>`).join('')
      || (jogos.length || filtro === 'treino' ? '<div class="vazio"><h3>Nada com este filtro</h3><p>Nenhuma partida combina com o que você escolheu.</p><button data-limpar>Mostrar todas</button></div>'
        : `<div class="vazio"><h3>Nenhuma partida ainda</h3><p>${pastaOk ? 'Busque suas partidas na Steam ou abra uma demo que já está no computador.' : 'A pasta das demos não foi encontrada. Escolha outra em Configurações.'}</p></div>`),
  };
}
