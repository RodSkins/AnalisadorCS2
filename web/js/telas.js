// As abas da partida. Cada tela recebe o contexto { p, eu, id, historico } e devolve HTML.
import { esc, fundoDoMapa, lugar, media, metros, n as numero, nomeMapa, qtd, relogio } from './util.js';
import { imagem, interno } from './armas.js';
import { barrasDeArmas, capa, cartoes, confronto, faixa, graficoImpacto, legenda, linhaDoTempo, numeros, premier, tabela, tabelaTime } from './blocos.js';

const fixo = casas => v => numero(v, casas);
const porcento = v => numero(v, 0, '%');
const AVISO_RATING = '<p class="nota">Rating: aproximação do HLTV 2.0 feita pela comunidade, não é o número oficial.</p>';

// só no Premier (tipo 11); as análises antigas não têm a pontuação
function pontuacao({ pontuacao: x }) {
  if (x?.tipo !== 11 || !(x.depois || x.antes)) return '';
  const d = x.depois && x.antes ? x.depois - x.antes : null;
  return `<div class="pontos">${premier(x.depois || x.antes)}${d === null ? '' : ` <span class="${d >= 0 ? 'bom' : 'ruim'}">${d >= 0 ? '+' : ''}${d}</span>`}</div>`;
}

export function topo({ p, eu, data }) {
  const a = p.pontos[eu.time], b = p.pontos[1 - eu.time];
  const [texto, classe] = a > b ? ['Vitória', 'bom'] : a < b ? ['Derrota', 'ruim'] : ['Empate', 'medio'];
  const lados = new Map(eu.economia.map(x => [x.round, x.lado]));
  // um traço por round, com um espaço maior na troca de lado
  const rounds = eu.por_round.map((r, i) => {
    const trocou = i && lados.has(i) && lados.has(i - 1) && lados.get(i) !== lados.get(i - 1);
    return `<i class="${r.venceu ? 'ganhou' : ''}${trocou ? ' trocou' : ''}" title="Round ${i + 1}${lados.has(i) ? `, de ${lados.get(i) === 3 ? 'CT' : 'TR'}` : ''}: ${r.venceu ? 'vencido' : 'perdido'} · ${r.k} kill${r.k === 1 ? '' : 's'}"></i>`;
  }).join('');
  return capa(p.mapa, { alto: `<span class="resultado ${classe}">${texto}</span><time>${data} · ${p.inicios.length} rounds</time>`,
    titulo: `<div class="placar"><b class="${classe}">${a}</b><span>:</span><b>${b}</b></div>${pontuacao(eu)}`,
    itens: [['Rating', numero(eu.rating, 2), faixa(eu.rating, [1.1, .9])], ['K / A / D', `${eu.kills}/${eu.assist}/${eu.mortes}`], ['ADR', numero(eu.adr)], ['Headshot', porcento(eu.hs)], ['KAST', porcento(eu.kast)]],
    pe: `<div class="andamento" role="img" aria-label="Rounds: ${eu.por_round.filter(r => r.venceu).length} vencidos de ${eu.por_round.length}">${rounds}</div>` });
}

// ---- Sua partida

// só o que foi destaque mesmo: entre os melhores da partida e acima da média dela. Pode não haver nenhum
const GERAIS = ['rating', 'kd', 'kills', 'adr'];  // sobem juntas: no máximo duas
function destaques({ p, eu }) {
  const total = p.jogadores.length;
  const itens = [['Rating', 'rating', fixo(2)], ['ADR', 'adr', fixo(0)], ['KAST', 'kast', porcento], ['Headshot', 'hs', porcento],
    ['K/D', 'kd', fixo(2)], ['Kills', 'kills'], ['Assistências', 'assist'], ['Trocas feitas', 'trocas_feitas'],
    ['Aberturas ganhas', 'abertura_ganha'], ['Dano de utilitária', 'dano_util'], ['Inimigos cegados', 'inimigos_cegados']].map(([rotulo, k, formato = String]) => {
    const valores = p.jogadores.map(x => x[k]), v = eu[k], m = media(valores);
    return { k, rotulo, texto: formato(v), lugar: 1 + valores.filter(o => o > v).length, acima: v > m ? v / m : 0 };
  }).filter(x => x.acima && x.lugar <= Math.ceil(total * .3)).sort((a, b) => a.lugar - b.lugar || b.acima - a.acima)
    .filter((x, i, l) => !GERAIS.includes(x.k) || l.slice(0, i).filter(o => GERAIS.includes(o.k)).length < 2).slice(0, 5);
  return itens.length ? `<div class="destaques"><span class="rot">Seus destaques</span>${itens.map(x =>
    `<span class="destaque"><b>${x.lugar}º</b> ${x.rotulo} <span>${x.texto}</span></span>`).join('')}<small>posição entre os ${total} jogadores</small></div>` : '';
}

function comparativo({ eu, historico, arquivo }) {
  const antes = historico.slice(0, Math.max(0, historico.findIndex(h => h.demo === arquivo))).slice(-30);
  const linhas = [['Rating (aprox.)', 'rating', 2], ['Kills', 'kills', 0], ['K/D', 'kd', 2], ['ADR', 'adr', 0], ['KAST', 'kast', 0, '%'],
    ['Headshot', 'hs', 0, '%'], ['Dano de utilitária', 'dano_util', 0]].map(([rotulo, k, casas, fim = '']) => {
    const m = media(antes.map(h => h[k]).filter(v => v !== null));
    const agora = +eu[k].toFixed(casas), passado = m === null ? null : +m.toFixed(casas);
    const classe = passado === null || agora === passado ? '' : agora > passado ? 'bom' : 'ruim';
    return `<div class="lin"><span class="cresce">${rotulo}</span><b class="valor ${classe}">${numero(agora, casas, fim)}</b>
      <span class="valor" style="color:var(--texto-2)">${numero(passado, casas, fim)}</span></div>`;
  }).join('');
  return `<div class="cx"><div class="entre"><h3>Você nesta partida</h3><span class="rot">${
    antes.length ? `Média das anteriores (${antes.length})` : 'Sem partidas anteriores'}</span></div>${linhas}</div>`;
}

// ---- cartões de lances: recorte do radar, o que aconteceu e os botões. `mortes`: índices em p.mortes, para o recorte

const FEITOS = { 2: '2 KILLS', 3: '3 KILLS', 4: '4 KILLS', 5: 'ACE' };

function cartaoDeLance({ p, eu, guardada }, { n, seg, classe, selo, titulo, etiquetas, corpo, mortes }) {
  const r = eu.por_round[n], lado = eu.economia.find(x => x.round === n);
  return `<article class="lance ${classe}">${p.radar && mortes.length ? `<canvas width="560" height="300" data-recorte="${mortes.join(',')}" role="img" aria-label="Posições do lance no mapa"></canvas>` : ''}
    <div class="selo">${selo}</div><div class="corpo"><div class="entre"><b class="titulo">${titulo}</b><span class="rot">Round ${n + 1} · ${relogio(seg)}</span></div>
    <div class="etiquetas">${[lado && `<span class="${lado.lado === 3 ? 'ct' : 'tr'}">${lado.lado === 3 ? 'CT' : 'TR'}</span>`, `<span class="${r?.venceu ? 'bom' : 'ruim'}">${r?.venceu ? 'Round vencido' : 'Round perdido'}</span>`,
    lado && lado.compra !== 'Completa' && `<span>${esc(lado.compra)}</span>`, ...etiquetas.map(x => `<span>${x}</span>`)].filter(Boolean).join('')}</div>${corpo}
    <div class="botoes"><button class="principal" data-replay="${n}" data-seg="${seg}"${p.radar ? '' : ' disabled'}>▶ Replay 2D</button>
    ${guardada ? '' : `<button data-jogo="${Math.max(0, Math.trunc(p.inicios[n] + (seg - 5) * 64))}">No jogo</button>`}</div></div></article>`;
}

const nomeDe = (p, sid) => esc(p.jogadores.find(x => x.sid === sid)?.nome ?? '?');
const comArma = m => `${imagem(interno(m.arma), m.arma)}${m.hs ? imagem('headshot', 'headshot') : ''}`;

function highlight(ctx, n) {
  const { p, eu } = ctx, indices = p.mortes.flatMap((m, i) => m.round === n && m.de === eu.sid && m.inimigo ? [i] : []);
  if (!indices.length) return '';
  const kills = indices.map(i => p.mortes[i]), k = Math.min(kills.length, 5), dura = kills.at(-1).seg - kills[0].seg, hs = kills.filter(m => m.hs).length;
  const clutch = eu.clutches.find(c => c.round === n && c.venceu);
  return cartaoDeLance(ctx, { n, seg: kills[0].seg, classe: `feito k${k}`, selo: FEITOS[k], mortes: indices,
    titulo: clutch ? `Clutch 1v${clutch.contra} vencido` : `${kills.length} kills em ${numero(dura, 1)} s`,
    etiquetas: [clutch && `${kills.length} kills em ${numero(dura, 1)} s`, hs && `${hs} de headshot`].filter(Boolean),
    corpo: `<ol class="feitas">${kills.map(m => `<li><time>${relogio(m.seg)}</time>${comArma(m)}<span>${nomeDe(p, m.em)}</span></li>`).join('')}</ol>` });
}

// a mesma morte pode ter mais de um motivo para rever: vira um cartão só
function paraRever(ctx) {
  const { p, eu } = ctx, grupos = Object.values(Object.groupBy(eu.momentos, ([n, seg]) => `${n}|${seg.toFixed(1)}`));
  // o que mais custou vem primeiro: abrir o round morrendo e, depois, morrer com mais granadas
  const peso = g => g.reduce((s, x) => s + (/Primeira morte/.test(x[2]) ? 10 : +(x[2].match(/com (\d+) granadas/)?.[1] ?? 1)), 0);
  return grupos.sort((a, b) => peso(b) - peso(a)).map(g => {
    const [n, seg] = g[0], textos = g.map(x => x[2]), i = p.mortes.findIndex(m => m.round === n && m.em === eu.sid && Math.abs(m.seg - seg) < .1);
    const flash = textos.find(t => /flash cegou/.test(t));
    if (flash || i < 0) return cartaoDeLance(ctx, { n, seg, classe: 'rever flash', selo: '⚡', titulo: esc(flash || textos[0]), etiquetas: [], mortes: [],
      corpo: flash ? '<p>Avise antes de jogar ou estoure mais alto, para o companheiro virar o rosto.</p>' : '' });
    const m = p.mortes[i], granadas = textos.join(' ').match(/com (\d+) granadas/)?.[1], primeira = textos.some(t => /Primeira morte/.test(t));
    const dist = metros(m.pem, m.pde), meu = m.lem && lugar(m.lem), dele = m.lde && lugar(m.lde);
    return cartaoDeLance(ctx, { n, seg, classe: 'rever', selo: '☠', mortes: m.de ? [i] : [], titulo: primeira ? 'Primeira morte do round, sem troca' : `Morreu com ${granadas} granadas`,
      etiquetas: [primeira && granadas && `${granadas} granadas sem usar`, dist !== null && `${Math.round(dist)} m`].filter(Boolean),
      corpo: `<p class="quem">${m.de ? `${comArma(m)}<span>${nomeDe(p, m.de)}</span>` : 'Sem assassino'}</p><p>${[meu && `Você: <b>${esc(meu)}</b>`, dele && `Ele: <b>${esc(dele)}</b>`].filter(Boolean).join(' · ')}</p>
        <p>${primeira ? 'Dava para esperar uma flash ou um companheiro por perto?' : 'Alguma dessas granadas abriria o espaço antes do duelo?'}</p>` });
  });
}

// os 3 principais à vista; o resto a um clique
const lances = (nome, l) => l.length ? `<h2>${nome}</h2><div class="lances">${l.slice(0, 3).join('')}</div>${
  l.length > 3 ? `<details class="mais"><summary>Ver mais ${l.length - 3}</summary><div class="lances">${l.slice(3).join('')}</div></details>` : ''}` : '';

export function suaPartida(ctx) {
  const { eu } = ctx;
  const highlights = eu.por_round.map((r, n) => [n, r.k]).filter(([, k]) => k >= 2).sort((a, b) => b[1] - a[1]).map(([n]) => highlight(ctx, n)).filter(Boolean);
  return `<div class="colunas">${comparativo(ctx)}<div class="cx"><h3>O que melhorar</h3>${eu.dicas.map(d => `<div class="dica">${esc(d)}</div>`).join('')}</div></div>
    ${destaques(ctx)}
    ${lances('Lances para rever', paraRever(ctx))}${lances('Seus highlights', highlights)}`;
}

export function comandosDoJogo(id, tick) {
  const partes = id.split(/[\\/]/), baixo = partes.map(x => x.toLowerCase());
  // o playdemo procura a partir da pasta game/csgo
  const i = baixo.findLastIndex((x, n) => x === 'csgo' && baixo[n - 1] === 'game');
  const caminho = (i < 0 ? `replays/${partes.at(-1)}` : partes.slice(i + 1).join('/')).replace(/\.dem$/i, '');
  return `<div class="no-jogo">${i < 0 ? '<p class="nota erro">Para abrir no jogo, copie esta demo para a pasta csgo\\replays do CS2.</p>' : ''}
    1. No console do CS2, cole e aguarde a demo carregar:<code>playdemo "${esc(caminho)}"</code>
    2. Depois, cole para pular até o lance:<code>demo_gototick ${tick}; demoui</code></div>`;
}

// ---- Visão geral e Detalhes

function placar({ p, eu }, colunas, ordem) {
  return [eu.time, 1 - eu.time].map(t => tabelaTime(`${t === eu.time ? 'Seu time' : 'Adversários'} · ${p.pontos[t]}`, t === eu.time, colunas,
    p.jogadores.filter(x => x.time === t).sort((a, b) => b[ordem] - a[ordem]), eu.sid)).join('');
}

export function visaoGeral(ctx) {
  const { jogadores } = ctx.p;
  const col = (nome, k, formato, limites) => [nome, x => x[k], formato, limites, Math.max(...jogadores.map(x => x[k])) || 1];
  const podio = [...jogadores].sort((a, b) => b.rating - a.rating).slice(0, 3).map((x, i) =>
    `<div class="cx podio entre"><div><div class="rot">${i + 1}º lugar</div><b>${esc(x.nome)}</b></div><div class="nota-redonda">${numero(x.rating, 2)}</div></div>`).join('');
  const comPremier = jogadores.some(x => x.pontuacao?.tipo === 11 && x.pontuacao.antes);
  return `<div class="fila">${podio}</div>${placar(ctx, [...(comPremier ? [['Premier', x => x.pontuacao?.antes || 0, v => v ? premier(v) : '–']] : []), col('Rating', 'rating', fixo(2), [1.1, .9]), col('K/D', 'kd', fixo(2), [1.1, .9]),
    col('ADR', 'adr', fixo(0), [80, 65]), col('KAST', 'kast', porcento, [72, 65]), col('Dano util.', 'dano_util')], 'rating')}${legenda(['Premier', 'Rating', 'K/D', 'ADR', 'KAST', 'Dano util.'])}${AVISO_RATING}`;
}

export function detalhes(ctx) {
  const { p, eu } = ctx, col = (nome, k, formato, limites) => [nome, x => x[k], formato, limites];
  const armas = {};
  for (const m of p.mortes) if (m.de === eu.sid && m.inimigo) armas[m.arma] = (armas[m.arma] || 0) + 1;
  const { parado, angulo, tiros } = eu.mira;
  return `${placar(ctx, [col('Kills', 'kills'), col('Assist.', 'assist'), col('Mortes', 'mortes'),
    col('+/-', 'saldo', v => (v >= 0 ? '+' : '') + v, [1, 0]), col('HS', 'hs', porcento), col('2K', 'm2'), ['3K+', x => x.m3 + x.m4 + x.m5],
    col('1ª kill', 'abertura_ganha'), col('1ª morte', 'abertura_perdida'), col('Trocas', 'trocas_feitas'),
    col('Cegados', 'inimigos_cegados'), col('Gran.', 'granadas')], 'kills')}${legenda(['+/-', 'HS', '2K', '3K+', '1ª kill', '1ª morte', 'Trocas', 'Cegados', 'Gran.'])}
    <h2>Mira de ${esc(eu.nome)}</h2>${cartoes([['1º tiro de rifle parado', parado === null ? '–' : `${parado}%`, parado === null ? '' : faixa(parado, [75, 55])],
    ['Ajuste de mira (aprox.)', angulo === null ? '–' : numero(angulo, 1, '°')], ['Rajadas medidas', tiros]])}
    <p class="nota">Ajuste de mira: ângulo até o inimigo 0,5 s antes do seu primeiro dano nele; quanto menor, melhor.</p>
    ${Object.keys(armas).length ? barrasDeArmas(armas) : ''}`;
}

// ---- Utilitárias e Duelos

export function utilitarias({ p, eu }) {
  const colunas = [['Flashes', 'flashes'], ['Cegou', 'cegados'], ['Seg. cego', 'tempo_cego'], ['Cegou aliado', 'aliados_cegados'],
    ['Assist. flash', 'assist_flash'], ['Smokes', 'smokes'], ['HEs', 'hes'], ['Dano HE', 'dano_he'], ['Molotovs', 'molotovs'],
    ['Dano fogo', 'dano_fogo'], ['Sobraram', 'perdidas']].map(([nome, k]) => [nome, x => x.util[k]]);
  const nota = ({ util: u }) => u.dano_he + u.dano_fogo + 10 * u.cegados;
  return [eu.time, 1 - eu.time].map(t => tabelaTime(t === eu.time ? 'Seu time' : 'Adversários', t === eu.time, colunas,
    p.jogadores.filter(x => x.time === t).sort((a, b) => nota(b) - nota(a)), eu.sid)).join('')
    + '<p class="nota">Cegou: inimigos cegos por mais de 1 s. Seg. cego: tempo somado em inimigos. Sobraram: granadas no inventário na hora da morte.</p>';
}

export function duelos({ p, eu, rival }) {
  const rivais = p.jogadores.filter(x => x.time !== eu.time).sort((a, b) => a.nome.localeCompare(b.nome));
  if (!rivais.length) return '<p class="nota">Nenhum adversário nesta demo.</p>';
  const par = (a, b) => p.duelos[a.sid]?.[b.sid] || { kills: 0, hs: 0, dano: 0, armas: {} };
  // começa por quem mais matou você
  const dele = rivais.find(x => x.sid === rival) || rivais.toSorted((a, b) => par(b, eu).kills - par(a, eu).kills)[0];
  const armas = (quem, d) => `<div><h2>Armas de ${esc(quem.nome)} neste duelo</h2>${
    Object.keys(d.armas).length ? barrasDeArmas(d.armas) : '<p class="nota">Nenhuma kill.</p>'}</div>`;
  const da = par(eu, dele), db = par(dele, eu);
  return `<label class="campo" style="margin-bottom:14px">Adversário <select data-rival>${rivais.map(x =>
    `<option value="${x.sid}"${x === dele ? ' selected' : ''}>${esc(x.nome)}</option>`).join('')}</select></label>
    ${confronto(eu.nome, dele.nome, da, db)}<div class="colunas">${armas(eu, da)}${armas(dele, db)}</div>`;
}

// ---- Round a round

export function roundARound({ eu }) {
  const notas = [['Rating (aprox.)', eu.rating], ['Rating TR', eu.rating_lado[2]], ['Rating CT', eu.rating_lado[3]]].filter(x => x[1] !== undefined);
  const venceu = v => ({ html: v ? '<b class="bom">vencido</b>' : '<b class="ruim">perdido</b>' }), compras = {};
  for (const r of eu.economia) {
    const c = compras[r.compra] ??= [r.compra, 0, 0, 0];
    c[1]++; c[2] += r.venceu; c[3] += r.kills;
  }
  const economia = eu.economia.length ? `<h2>Economia</h2>${tabela(['Compra', 'Rounds', 'Vitórias', 'Kills'], ['Pistol', 'Eco', 'Forçado', 'Completa'].map(k => compras[k]).filter(Boolean))}
    <details class="mais"><summary>Ver a compra de cada round</summary>${tabela(['Round', 'Lado', 'Equipamento', 'Compra', 'Kills', 'Resultado'], eu.economia.map(r =>
    [r.round + 1, r.lado === 3 ? 'CT' : 'TR', `$${numero(r.valor)}`, r.compra, r.kills, venceu(r.venceu)]))}</details>` : '';
  const clutches = eu.clutches.length ? `<h2>Clutches</h2>${tabela(['Round', 'Situação', 'Resultado'], eu.clutches.map(c =>
    [c.round + 1, `1v${c.contra}`, venceu(c.venceu)]))}` : '';
  return `${cartoes(notas.map(([r, v]) => [r, numero(v, 2), faixa(v, [1.1, .9])]))}${graficoImpacto(eu.por_round)}
    <p class="nota">Impacto é uma conta própria deste app: kills, assistências, dano e abertura somam; morrer desconta, e menos se a morte for trocada.</p>${economia}${clutches}`;
}

// ---- Evolução (aberta pela barra lateral, não depende da partida)

const taxaDeVitorias = lista => {
  const validas = lista.filter(h => h.venceu !== null);
  return validas.length ? `${Math.round(100 * validas.filter(h => h.venceu === 1).length / validas.length)}%` : '–';
};
const mediaDe = (lista, k, casas = 2) => numero(media(lista.map(h => h[k]).filter(v => v !== null)), casas);

// usados também na tela inicial
export const botaoDaSugestao = ({ ir }, classe = '') => {
  const [tela, qual] = ir.split(':');
  return tela ? `<button class="${classe}" data-ver="${tela}" data-qual="${esc(qual)}">${tela === 'raiox' ? 'Ver no Raio-X' : 'Ver em Mapas'}</button>` : '';
};
export const semSugestao = s => s.partidas < 3 ? 'Ainda há poucas partidas analisadas para sugerir algo com segurança.'
  : 'Nada se destaca como problema agora. Siga jogando e volte depois de algumas partidas.';
export const SETA = { 1: ['▲', 'bom'], 0: ['=', ''], '-1': ['▼', 'ruim'] };

/** O que fazer para melhorar, juntando todas as medidas (motor/sugestoes.py). */
export function sugestoes(s) {
  const cartoes = s.lista.map((x, i) => `<article class="cx sugestao ${x.forte ? 'forte' : ''}"><div class="entre"><h3>${i + 1}. ${esc(x.titulo)}</h3>${x.forte ? '<span class="rot">Prioridade</span>' : ''}</div><p>${esc(x.porque)}</p>
      <ul>${x.fazer.map(t => `<li>${esc(t)}</li>`).join('')}</ul>${botaoDaSugestao(x)}</article>`).join('');
  const linhas = [
    s.tendencia.length && `Últimas 5 partidas contra as anteriores: ${s.tendencia.map(t => `${t.nome} <b class="${SETA[t.rumo][1]}">${SETA[t.rumo][0]} ${t.agora}</b> (antes ${t.antes})`).join(' · ')}`,
    s.fortes.length && `Continue assim: você ${esc(s.fortes.join(', '))}.`,
    s.treino >= 3 && `Seu último treino salvo no 5e_aimhub foi há ${s.treino} dias.`].filter(Boolean);
  return `<h2>O que fazer para melhorar</h2>${s.pausa ? `<div class="fala ruim"><b>Na última sessão, sinal de cansaço:</b> ${esc(s.pausa.motivo)}. Uma pausa ajuda mais que outra partida.</div>` : ''}
    ${cartoes ? `<div class="sugestoes">${cartoes}</div>` : `<div class="dica">${semSugestao(s)}</div>`}
    ${linhas.map(t => `<p class="nota">${t}</p>`).join('')}${cartoes ? `<p class="nota">Tirado de ${s.partidas} partida${s.partidas === 1 ? '' : 's'} analisada${s.partidas === 1 ? '' : 's'}, da mais urgente para a menos.${s.partidas < 5 ? ' Com tão poucas, tome como indício.' : ''}</p>` : ''}`;
}

const diaHora = d => d.replace(/^(\d+)-(\d+)-(\d+)/, '$3/$2/$1');  // no banco é ano-mês-dia, que ordena sozinho
const corDoRating = v => ({ html: `<b class="${v === null ? '' : faixa(v, [1.1, .9])}">${numero(v, 2)}</b>` });

/** Tela da barra lateral, com todas as partidas já abertas do jogador. `nome` pode faltar. */
export function evolucao(historico, nome = '') {
  if (!historico.length) return '<div class="espera">A evolução aparece aqui depois que suas partidas forem lidas.</div>';
  const grupos = Object.entries(Object.groupBy(historico, h => h.mapa)).sort((a, b) => b[1].length - a[1].length);
  const forma = historico.slice(-10).map(h => {
    const [letra, classe] = { 1: ['V', 'bom'], 0: ['D', 'ruim'], 0.5: ['E', 'medio'] }[h.venceu] || ['–', ''];
    return `<span class="${classe}" title="${esc(`${diaHora(h.data)} · ${nomeMapa(h.mapa)}`)}">${letra}</span>`;
  }).join('');
  const topo = `<div class="partida evolucao com-mapa" style="${fundoDoMapa(historico.at(-1).mapa)}">
    <div class="bloco resultado">EVOLUÇÃO</div>${nome ? `<div class="bloco">${esc(nome)}</div>` : ''}<div class="bloco forma" aria-label="Últimas partidas, da mais antiga para a mais nova">${forma}</div>
    <div class="nums">${numeros([['Partidas', historico.length], ['Vitórias', taxaDeVitorias(historico)], ['Rating', mediaDe(historico, 'rating')],
      ['ADR', mediaDe(historico, 'adr', 0)], ['K/D', mediaDe(historico, 'kd')]])}</div></div>`;
  const rotulos = historico.map((h, i) => `${i + 1}. ${nomeMapa(h.mapa)}`);
  const graficos = historico.length < 2
    ? '<div class="dica">Os gráficos aparecem com pelo menos 2 partidas do mesmo jogador. Abra outra partida no Início.</div>'
    : `<div class="colunas">${[['adr', 'ADR'], ['kd', 'K/D'], ['kast', 'KAST %'], ['hs', 'HS %']].map(([k, titulo]) =>
      linhaDoTempo(titulo, rotulos, historico.map(h => h[k]))).join('')}</div>`;
  const mediaNum = (l, k) => media(l.map(h => h[k]).filter(v => v !== null));
  const porMapa = tabela(['Mapa', 'Partidas', 'Vitórias', 'Rating', 'Rating TR', 'Rating CT', 'ADR', 'KAST'], grupos.map(([mapa, g]) =>
    [nomeMapa(mapa), g.length, taxaDeVitorias(g), ...['rating', 'rating_tr', 'rating_ct'].map(k => corDoRating(mediaNum(g, k))), mediaDe(g, 'adr', 0), porcento(mediaNum(g, 'kast'))]));
  const partidas = tabela(['Data', 'Mapa', 'Resultado', 'Rating', 'K/D', 'ADR', 'HS', 'KAST'], historico.toReversed().map(h => {
    const [texto, classe] = { 1: ['Vitória', 'bom'], 0: ['Derrota', 'ruim'], 0.5: ['Empate', 'medio'] }[h.venceu] || ['–', ''];
    return [diaHora(h.data), nomeMapa(h.mapa), { html: `<b class="${classe}">${texto}</b>` }, corDoRating(h.rating), numero(h.kd, 2), numero(h.adr), porcento(h.hs), porcento(h.kast)];
  }));
  return `${topo}<div data-sugestoes></div><h2>Como você vem jogando</h2>${graficos}<h2>Por mapa e lado</h2>${porMapa}
    <details class="mais"><summary>Ver ${qtd(historico.length, 'partida')} uma a uma</summary>${partidas}</details>`;
}
