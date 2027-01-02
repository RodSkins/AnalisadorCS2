// Tela Evolução, aberta pela barra lateral: cinco abas sobre o conjunto das partidas do jogador.
// À vista fica o que decide (barras, setas, o que fazer); a explicação vai em caixas recolhidas.
import { dataHora, esc, fundoDoMapa, media, n as numero, nomeMapa, qtd } from './util.js';
import { cabecalho, linhaDoTempo, medidor, tabela } from './blocos.js';
import { comTermos, medida, nota as avaliar, rotulo, selo, TERMOS, valor as comUnidade } from './termos.js';

const v2 = x => numero(x, 2);
const mediaDe = (lista, k) => media(lista.map(h => h[k]).filter(v => v !== null));
const vitorias = lista => lista.filter(h => h.venceu === 1).length;
const diaHora = d => d.replace(/^(\d+)-(\d+)-(\d+)/, '$3/$2/$1');  // no banco é ano-mês-dia, que ordena sozinho
const abre = (titulo, corpo) => `<details class="mais"><summary>${titulo}</summary>${corpo}</details>`;
/** Uma barra por item [nome, texto, largura em %, classe]. */
const barras = itens => `<div class="compara">${itens.map(([nome, texto, largura, classe]) =>
  `<span>${esc(nome)}</span><div class="trilho"><i class="${classe}" style="width:${largura}%"></i></div><b>${texto}</b>`).join('')}</div>`;

// ---- usados também na tela inicial

export const botaoDaSugestao = ({ ir }, classe = '') => {
  const [tela, qual] = ir.split(':');
  return tela ? `<button class="${classe}" data-ver="${tela}" data-qual="${esc(qual)}">${{ raiox: 'Ver no Raio-X', treino: 'Ver como treinar', armas: 'Ver em Armas', granadas: 'Ver suas granadas' }[tela] ?? 'Ver em Mapas'}</button>` : '';
};
export const semSugestao = s => s.partidas < 3 ? 'Ainda há poucas partidas analisadas para sugerir algo com segurança.'
  : 'Nada se destaca como problema agora. Siga jogando e volte depois de algumas partidas.';
export const SETA = { 1: ['▲', 'bom'], 0: ['=', ''], '-1': ['▼', 'ruim'] };
/** Uma linha no Início, só quando a nota varia mais do que a sorte explica: não é problema de todo jogador nem de toda fase. */
export const oscilacaoCurta = o => o?.nivel && o.causas.length ? `<div class="fala oscila"><span><b>Sua nota vai de ${v2(o.pior.rating)} a ${v2(o.melhor.rating)} de uma partida para a outra.</b> O que mais muda é ${esc(minuscula(o.causas[0].nome))}: ${
  o.causas[0].boas} nas suas melhores partidas e ${o.causas[0].ruins} nas piores.</span> <button data-ver="evolucao" data-qual="${OSCILO}">Ver o motivo</button></div>` : '';
const minuscula = t => t[0].toLowerCase() + t.slice(1);

const SELOS = { firme: '● Firme', provavel: '◐ Provável', cedo: '○ Ainda cedo para dizer' };
/** O quanto dá para confiar no que está escrito (motor/confianca.py). */
export const seloDe = c => c ? `<span class="confianca ${c.nivel}" title="${esc(c.texto)}">${SELOS[c.nivel]}</span>` : '';
const confiar = c => c ? `<p class="confia">${seloDe(c)} ${esc(c.texto)}</p>` : '';
const comoSeMede = () => abre('O que querem dizer os selos', `<ul><li>${seloDe({ nivel: 'firme', texto: '' })} é muito difícil ser só sorte. Pode treinar em cima disso.</li><li>${seloDe({ nivel: 'provavel', texto: '' })} não parece sorte, mas ainda falta confirmar em mais partidas.</li><li>${seloDe({ nivel: 'cedo', texto: '' })} pode ser verdade ou só sorte. Não mude muita coisa por causa disso.</li></ul>
  <p><b>A conta:</b> em cada partida, o app vê quantos dos outros jogadores você superou naquela medida. Depois calcula a chance de um jogador qualquer, sorteado em cada partida, chegar a um resultado tão diferente da média. Abaixo de 5%, o selo é Provável. Como são muitos pontos testados juntos, o Firme passa por mais uma exigência (correção de Benjamini-Hochberg): de cada 10, no máximo 1 deve ser engano.</p>
  <p>O selo compara você com quem jogou as suas partidas e não diz a causa. Fica sem selo o que está na média e a compra, que é contagem de erros. Quanto mais partidas, mais pontos saem do "Ainda cedo".</p>`);

// ---- 1. O que melhorar (motor/sugestoes.py)

/** O que fazer na partida e no treino, lado a lado: a primeira dica de cada. */
const conselhos = ({ fazer, treino }) => `<div class="conselhos">${[['No jogo', fazer[0]], ['No treino', treino[0]]].filter(x => x[1]).map(([nome, t]) =>
  `<div><b>${nome}</b><p>${comTermos(t)}</p></div>`).join('')}</div>`;
const maisConselhos = ({ fazer, treino }) => { const l = [...fazer.slice(1), ...treino.slice(1)]; return l.length ? `<p><b>Faça também:</b></p><ul>${l.map(t => `<li>${comTermos(t)}</li>`).join('')}</ul>` : ''; };

/** Uma bolinha por partida: cheia onde o problema apareceu. */
const repeticao = ([ruins, total, ultimas]) => `<p class="repete"><span aria-hidden="true">${'<i class="sim"></i>'.repeat(ruins)}${'<i></i>'.repeat(total - ruins)}</span>${
  ruins === total ? `Em todas as ${ultimas ? 'últimas ' : ''}${total} partidas` : `Em ${ruins} das ${ultimas ? 'últimas ' : ''}${total} partidas`}</p>`;
function sugestao(x, i) {
  return `<article class="cx sugestao ${i ? '' : 'forte'}">${i ? '' : '<span class="rot">Comece por esta</span>'}<h3>${esc(x.titulo)}</h3>${seloDe(x.confianca)}${barras(x.barras)}${x.nota ? `<small>${x.nota}</small>` : ''}${x.vezes ? repeticao(x.vezes) : ''}
    ${conselhos(x)}${botaoDaSugestao(x, i ? '' : 'principal')}${abre('Saber mais', `${confiar(x.confianca)}<p>${comTermos(x.porque)}</p>${maisConselhos(x)}`)}</article>`;
}
function melhorar({ s }) {
  const pausa = s.pausa ? `<div class="fala ruim"><b>Sinal de cansaço na última sessão:</b> ${esc(s.pausa.motivo)}. Uma pausa ajuda mais do que outra partida.</div>` : '';
  const fortes = s.fortes.length ? `<h2>Onde você já vai bem</h2><div class="etiquetas">${s.fortes.map(f => `<span class="bom">${esc(f.texto)} ${seloDe(f.confianca)}</span>`).join('')}</div>` : '';
  const todos = s.pontos.flatMap(g => g.itens), conta = e => todos.filter(x => x.estado === e).length, aMelhorar = conta('ruim');
  const resumo = todos.length ? `<div class="fala resumo-pontos"><span>O app analisou <b>${qtd(todos.length - conta('sem'), 'ponto')}</b> do seu jogo: <b class="ruim">${aMelhorar} a melhorar</b>, <b class="bom">${conta('bom')} ${conta('bom') === 1 ? 'bom' : 'bons'}</b> e o resto na média ou só às vezes abaixo dela. Aqui ficam só os mais urgentes.</span>
    <button data-evo="1">Ver todos os pontos</button></div>` : '';
  return `${pausa}${resumo}${s.lista.length ? `<div class="sugestoes largas">${s.lista.map(sugestao).join('')}</div>` : `<div class="dica">${semSugestao(s)}</div>`}${fortes}
    ${s.lista.length ? `<p class="nota">Conta das suas últimas ${qtd(s.partidas, 'partida')}. Só aparece aqui o que se repete.${s.partidas < 5 ? ' Com tão poucas partidas, tome como indício.' : ''}</p>${comoSeMede()}` : ''}`;
}

// ---- 2. Todos os pontos

const ESTADOS = { ruim: '▼ A melhorar', olho: '● Às vezes ruim', medio: '= Na média', bom: '▲ Bom', sem: 'Sem dados' };
/** Tudo o que o app analisa, por assunto. Cada linha abre com a comparação e o que fazer. */
function pontos({ s }) {
  if (!s.pontos.length) return `<div class="dica">${semSugestao(s)}</div>`;
  const noMapa = ([m, lugares]) => `<button data-ver="mapas" data-qual="${esc(m)}" class="com-mapa" style="${fundoDoMapa(m)}"><b>${esc(nomeMapa(m))}</b><small>${lugares === 1 ? '1 lugar' : `${lugares} lugares`} para rever ›</small></button>`;
  // o problema de mapa se explica melhor na tela Mapas: aqui ficam só os mapas
  const linha = x => x.mapas ? `<details class="ponto-jogo"><summary><span>${esc(x.nome)}</span><b>${esc(x.eu)}</b><em class="${x.estado}">${ESTADOS[x.estado]}</em></summary><div class="dentro">${confiar(x.confianca)}
      <p>Clique num mapa para ver em quais lugares você perde duelos e como jogar neles.</p><div class="escolha-mapa">${x.mapas.map(noMapa).join('')}</div></div></details>` : `<details class="ponto-jogo"><summary><span>${esc(x.nome)}${x.confianca && x.confianca.nivel !== 'cedo' ? ` ${seloDe(x.confianca)}` : ''}</span><b>${x.eu || ''}</b><em class="${x.estado}">${ESTADOS[x.estado]}</em></summary><div class="dentro">${confiar(x.confianca)}
      ${x.barras ? `${barras(x.barras)}${x.nota ? `<small>${x.nota}</small>` : ''}${x.vezes && x.estado === 'ruim' ? repeticao(x.vezes) : ''}` : ''}${x.nota ? '' : `<p>${comTermos(x.porque)}</p>`}
      ${x.fazer ? `${conselhos(x)}${maisConselhos(x)}${botaoDaSugestao(x)}` : ''}</div></details>`;
  return `<p class="nota">Clique num ponto para ver a comparação e como treinar. "Às vezes ruim" é o que ficou abaixo da referência, mas não se repete na maioria das partidas. Os selos Firme e Provável marcam o que não parece sorte.</p>${comoSeMede()}
    <div class="grupos-pontos">${s.pontos.map(g => { const q = g.itens.filter(x => x.estado === 'ruim').length;
    return `<section class="cx"><div class="entre"><h3>${g.nome}</h3>${q ? `<span class="clara">${q} a melhorar</span>` : ''}</div>${g.itens.map(linha).join('')}</section>`; }).join('')}</div>
    <p class="nota">Conta das suas últimas ${qtd(s.partidas, 'partida')}. A referência são jogadores da faixa acima da sua no Premier ou os outros jogadores das suas partidas.</p>`;
}

// ---- 3. Estou evoluindo?

// [medida, nome curto, menor diferença que conta]
const EVOLUI = [['rating', 'Rating', .08], ['adr', 'Dano por round', 6], ['kast', 'Rounds em que ajudou', 5], ['kd', 'Kills por morte', .1], ['hs', 'Kills na cabeça', 6]];
const NO_GRAFICO = { rating: 'Rating', adr: 'ADR', kast: 'KAST', kd: 'K/D', hs: 'Headshot' };
const RECENTES = 5;
function evoluindo({ historico, medida: escolhida = 'rating' }) {
  if (historico.length < 2) return '<div class="dica">Esta aba precisa de pelo menos 2 partidas analisadas.</div>';
  const compara = historico.length >= 2 * RECENTES, novas = historico.slice(-RECENTES), antigas = historico.slice(0, -RECENTES);
  const cartoes = EVOLUI.map(([k, nome, minimo]) => {
    const agora = mediaDe(compara ? novas : historico, k), antes = compara ? mediaDe(antigas, k) : null, d = antes === null || agora === null ? null : agora - antes;
    const [seta, classe] = d === null ? ['', ''] : SETA[Math.abs(d) < minimo ? 0 : Math.sign(d)];
    return `<button data-medida="${k}" aria-pressed="${k === escolhida}"><span>${nome}</span><b>${comUnidade(k, agora)} <em class="${classe}">${seta}</em></b>${d === null ? '' : `<small>antes: ${comUnidade(k, antes)}</small>`}</button>`;
  }).join('');
  const l = historico.filter(h => h[escolhida] !== null), ordem = l.toSorted((a, b) => b[escolhida] - a[escolhida]);
  const extremo = (nome, h) => `<div class="cx med"><div class="nome">${nome}</div><div class="val">${comUnidade(escolhida, h[escolhida])}</div><p>${nomeMapa(h.mapa)}, ${diaHora(h.data).slice(0, 5)}</p></div>`;
  const painel = l.length ? `<div class="evo-medida"><div class="cx">${medida(escolhida, mediaDe(l, escolhida), `sua média em ${qtd(l.length, 'partida')}`)}</div>${extremo('Sua melhor partida', ordem[0])}${extremo('Sua pior partida', ordem.at(-1))}</div>
    ${linhaDoTempo(NO_GRAFICO[escolhida], l.map(h => `${diaHora(h.data).slice(0, 5)} ${nomeMapa(h.mapa)}`), l.map(h => h[escolhida]))}
    ${abre('O que esse número quer dizer', `<p>${TERMOS[escolhida][3]}</p><p>${TERMOS[escolhida][4]}</p>`)}` : '<p class="nota">Sem dados desta medida.</p>';
  return `<p class="nota">${compara ? `Suas últimas ${RECENTES} partidas, comparadas com as ${antigas.length} anteriores.` : `A média das suas partidas. A comparação com as anteriores aparece a partir de ${2 * RECENTES}.`} Clique num quadro para ver o gráfico dele.</p>
    <div class="evo-escolha" role="group" aria-label="Medida">${cartoes}</div>${painel}`;
}

// ---- 4. Partidas boas e ruins (motor/consistencia.py)

const SORTE = ['Sua nota varia só um pouco mais do que a sorte explica. Não mude tudo por causa de uma partida ruim.',
  'Sua nota varia mais do que a sorte explica: alguma coisa muda no seu jogo de uma partida para a outra.',
  'Sua nota varia bem mais do que a sorte explica: seu jeito de jogar muda bastante de uma partida para a outra.'];
/** Uma coluna por partida: a altura é o rating e, embaixo, o que mais muda entre as boas e as ruins. */
function graficoOscilacao({ lista, causas: [causa], metade }) {
  const ordem = lista.map(x => x.rating).sort((a, b) => b - a), teto = Math.max(ordem[0], .01), boa = ordem[metade - 1], ruim = ordem.at(-metade);
  return `<div class="cx"><p class="cores-oscila"><span><i class="bom"></i>suas ${metade} melhores</span><span><i class="ruim"></i>suas ${metade} piores</span></p>
    <div class="rola"><div class="oscilacao" style="min-width:${lista.length * 62}px">${lista.map(x =>
    `<div title="${esc(`${nomeMapa(x.mapa)}, ${dataHora(x.data)}`)}"><b>${v2(x.rating)}</b><span class="${x.rating >= boa ? 'bom' : x.rating <= ruim ? 'ruim' : ''}"><i style="height:${Math.max(3, Math.round(100 * x.rating / teto))}%"></i></span><small>${nomeMapa(x.mapa)}</small>${
      causa ? `<em>${numero(x.causa, causa.casas, causa.unidade)}</em>` : ''}</div>`).join('')}</div></div>
    <p class="nota">Barra: seu ${rotulo('Rating')} em cada partida, da mais antiga para a mais nova.${causa ? ` Número embaixo: ${esc(minuscula(causa.nome))}.` : ''}</p></div>`;
}
const NOMES_DOS_MOMENTOS = { comeco: ['Rounds 1 a 4', 'Round 5 em diante'], placar: ['Perdendo por 3 ou mais', 'Placar parelho', 'Ganhando por 3 ou mais'], anterior: ['Depois de morrer', 'Depois de sobreviver'],
  abriu: ['Primeira da sessão', 'As seguintes'], treinou: ['Treinou antes', 'Não treinou'] };
const GRUPO_DO_MOMENTO = { comeco: 'comeco', perdendo: 'placar', ganhando: 'placar', morreu: 'anterior', viveu: 'anterior' };
const barrasDoMomento = (m, grupo) => m[grupo].map(([v, quantos], i) => medidor(NOMES_DOS_MOMENTOS[grupo][i], v, qtd(quantos, grupo === 'abriu' || grupo === 'treinou' ? 'partida' : 'duelo'))).join('');

function oscilo({ s }) {
  const o = s.oscila;
  if (!o || o.faltam) return `<div class="dica">Esta aba compara suas partidas boas com as ruins e precisa de 8 analisadas. ${!o ? '' : o.faltam === 1 ? 'Falta 1.' : `Faltam ${o.faltam}.`}</div>`;
  const m = o.momentos, d = m?.destaque, [primeira, ...outras] = o.causas;
  // o momento explica a causa "atirar andando": só aparece junto dela
  const comMomento = d && primeira?.chave === 'parado';
  const causa = (c, semConselho) => `<article class="cx sugestao"><span class="rot">O que muda</span><h3>${esc(c.nome)}</h3>
      <div class="bom-ruim"><div><span>Nas ${c.de} melhores</span><b class="bom">${c.boas}</b></div><div><span>Nas ${c.de} piores</span><b class="ruim">${c.ruins}</b></div></div>
      <p>${esc(c.quer_dizer)}</p>${semConselho ? '' : `<p><b>Faça assim:</b> ${esc(c.fazer)}</p>${botaoDaSugestao(c)}`}</article>`;
  const quando = comMomento ? `<article class="cx sugestao forte"><span class="rot">Quando acontece</span><h3>${esc(d.titulo)}</h3><p>Vezes em que você parou antes de atirar de rifle:</p>${barrasDoMomento(m, GRUPO_DO_MOMENTO[d.chave])}
      <p><b>Faça assim:</b> ${esc(d.fazer)}</p>${botaoDaSugestao(d, 'principal')}</article>` : '';
  const clara = chave => m.claras.some(k => GRUPO_DO_MOMENTO[k] === chave) ? ' <span class="clara">diferença clara</span>' : '';
  const grupo = (nome, chave, nota = '') => `<div class="cx"><h3>${nome}${clara(chave)}</h3>${barrasDoMomento(m, chave)}${nota && `<p class="nota">${nota}</p>`}</div>`;
  // partida inteira: com menos de 3 de um dos lados não há o que comparar
  const porPartida = (nome, chave, falta) => m[chave].some(([x]) => x === null) ? `<div class="cx"><h3>${nome}</h3><p class="nota">${falta} Por enquanto, ${(q => q ? `há ${q}` : 'não há nenhuma')(Math.min(...m[chave].map(x => x[1])))}.</p></div>` : grupo(nome, chave, 'Média das partidas.');
  const momentos = m ? abre('Quando você para e quando atira andando', `<p class="nota">Quanto maior a barra, mais vezes você parou antes de atirar de rifle. São ${m.duelos} duelos em ${m.partidas} das ${o.partidas} partidas: as análises antigas não guardam isso. Com menos de 10 duelos, não tire conclusão.</p>
      <div class="colunas">${[['Começo do jogo', 'comeco'], ['Placar', 'placar', 'Do round 5 em diante.'], ['O que houve no round anterior', 'anterior', 'Do round 5 em diante.']]
        .filter(g => !comMomento || g[1] !== GRUPO_DO_MOMENTO[d.chave]).map(g => grupo(...g)).join('')}${
        porPartida('Ordem na sessão', 'abriu', 'Precisa de 3 partidas de cada: a primeira da sessão e as seguintes.')}${porPartida('Treino antes de jogar', 'treinou', 'Precisa de 3 partidas começadas até 3 horas depois de um treino, e de 3 sem treino.')}</div>`) : '';
  const lados = Object.entries(o.lados), teto = Math.max(...lados.flatMap(x => x[1]), .01);
  const porLado = lados.length ? abre('Sua nota de TR e de CT', `<div class="colunas">${lados.map(([lado, [boa, ruim]]) => `<div class="cx"><h3>De ${lado.toUpperCase()}</h3>${
    barras([[`Nas ${o.metade} melhores`, v2(boa), 100 * boa / teto, 'bom'], [`Nas ${o.metade} piores`, v2(ruim), 100 * ruim / teto, 'ruim']])}</div>`).join('')}</div>`) : '';
  const fora = o.fora.length || o.mapa ? abre('O que não explica a diferença', `${o.fora.length ? `<p>Isto é quase igual nas partidas boas e nas ruins:</p><div class="etiquetas">${o.fora.map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}${
    o.mapa ? `<p>O mapa sozinho também não: na ${nomeMapa(o.mapa.mapa)}, em ${o.mapa.partidas} partidas, sua nota já foi de ${v2(o.mapa.min)} a ${v2(o.mapa.max)}.</p>` : ''}`) : '';
  const variacao = [['dentro do normal', 'bom', 'Todo jogador tem partidas melhores e piores. Use esta aba para ver o que ajuda nas boas.'], ['um pouco acima do normal', 'medio', 'Veja abaixo o que costuma mudar.'], ['bem acima do normal', 'ruim', 'Veja abaixo o que costuma mudar.']][o.nivel];
  return `<div class="fala"><b>Hoje, a diferença entre suas partidas está <span class="${variacao[1]}">${variacao[0]}</span>.</b> ${variacao[2]}</div>${graficoOscilacao(o)}
    ${primeira ? `<div class="sugestoes largas">${causa(primeira, comMomento)}${quando}</div>` : '<div class="dica">Nada do que o app mede muda de forma clara entre suas partidas boas e ruins. Com mais partidas, uma causa pode aparecer.</div>'}
    ${momentos}${outras.length ? abre('O que mais muda', `<div class="sugestoes">${outras.map(c => causa(c)).join('')}</div>`) : ''}${porLado}${fora}
    ${abre('Quanto disso é sorte', `<p>Numa partida de uns 20 rounds, a nota sobe e desce mesmo jogando igual. ${SORTE[o.nivel]}</p><p class="nota">Conta das suas últimas ${o.partidas} partidas. O que muda junto com a nota é uma pista forte, não uma prova.</p>`)}`;
}

// ---- 5. Por mapa

const RESULTADO = { 1: ['Vitória', 'bom'], 0: ['Derrota', 'ruim'], 0.5: ['Empate', 'medio'] };
const corDoRating = v => ({ html: v2(v), classe: avaliar('rating', v) });
function porMapa({ historico }) {
  const grupos = Object.entries(Object.groupBy(historico, h => h.mapa)).sort((a, b) => b[1].length - a[1].length);
  const nosLados = grupos.flatMap(([, g]) => ['rating_tr', 'rating_ct'].map(k => mediaDe(g, k))), teto = Math.max(...nosLados, 1);
  const cartoes = grupos.map(([mapa, g]) => {
    const r = mediaDe(g, 'rating');
    return `<article class="cx sugestao"><h3>${nomeMapa(mapa)}</h3><small>${qtd(g.length, 'partida')}, ${qtd(vitorias(g), 'vitória')}</small>
      <div class="med"><div class="val">${v2(r)} ${selo(avaliar('rating', r))}</div></div>
      ${barras([['TR', 'rating_tr'], ['CT', 'rating_ct']].map(([nome, k]) => { const v = mediaDe(g, k); return [`De ${nome}`, v2(v), 100 * (v ?? 0) / teto, avaliar('rating', v)]; }))}
      ${g.length < 3 ? '<p class="nota">Poucas partidas: ainda não diz muito.</p>' : ''}<button data-ver="mapas" data-qual="${esc(mapa)}">Ver em Mapas</button></article>`;
  }).join('');
  const partidas = tabela(['Data', 'Mapa', 'Resultado', 'Rating', 'K/D', 'ADR', 'HS', 'KAST'], historico.toReversed().map(h => {
    const [texto, classe] = RESULTADO[h.venceu] || ['–', ''];
    return [diaHora(h.data), nomeMapa(h.mapa), { html: `<b class="${classe}">${texto}</b>` }, corDoRating(h.rating), v2(h.kd), numero(h.adr), numero(h.hs, 0, '%'), numero(h.kast, 0, '%')];
  }));
  return `<p class="nota">Seu ${rotulo('Rating')} médio em cada mapa, e quanto dele vem de cada lado.</p><div class="sugestoes">${cartoes}</div>${abre(`Ver ${qtd(historico.length, 'partida')} uma a uma`, partidas)}`;
}

// ---- a tela

// [nome, desenho, se depende das sugestões, que chegam depois]
const ABAS = [['O que melhorar', melhorar, true], ['Todos os pontos', pontos, true], ['Estou evoluindo?', evoluindo], ['Partidas boas e ruins', oscilo, true], ['Por mapa', porMapa]];
export const OSCILO = 3;
export const dependeDasSugestoes = aba => !!ABAS[aba][2];

/** `e`: { aba, medida, nome, historico, s: rota sugestoes ou null enquanto é calculada, erro: por que ela não veio }. */
export function evolucao(e) {
  const { historico, aba, nome, s, erro } = e;
  if (!historico.length) return '<div class="espera">A evolução aparece aqui depois que suas partidas forem lidas.</div>';
  const forma = historico.slice(-10).map(h => {
    const [texto, classe] = RESULTADO[h.venceu] || ['–', ''];
    return `<span class="${classe}" title="${esc(`${texto}, ${diaHora(h.data)}, ${nomeMapa(h.mapa)}`)}">${texto[0]}</span>`;
  }).join(''), [, desenho, espera] = ABAS[aba];
  const corpo = !espera || s ? desenho(e) : erro ? `<p class="nota erro">Não consegui montar esta aba: ${esc(erro)}</p>` : '<p class="nota">Juntando suas partidas...</p>';
  return `${cabecalho('Evolução', `${nome ? `${esc(nome)}: ` : ''}${qtd(historico.length, 'partida')}, ${qtd(vitorias(historico), 'vitória')}.`,
    `<div class="forma" role="img" aria-label="Resultado das últimas partidas, da mais antiga para a mais nova">${forma}</div>`)}
    <div class="abas" role="tablist">${ABAS.map(([t], i) => `<button role="tab" data-evo="${i}" aria-selected="${i === aba}">${t}</button>`).join('')}</div>${corpo}`;
}
