// As abas da partida. Cada tela recebe o contexto { p, eu, id, historico } e devolve HTML.
import { esc, lugar, media, metros, n as numero, nomeMapa, qtd, relogio } from './util.js';
import { imagem, interno } from './armas.js';
import { barrasDeArmas, cabecalho, capa, cartoes, confronto, CORES_DO_PLACAR, graficoImpacto, linhaDoTempo, premier, tabela, tabelaTime, variacao } from './blocos.js';
import { comTermos, medida, nota as avaliar, rotulo, termo, valor as comUnidade } from './termos.js';

const fixo = casas => v => numero(v, casas);
const porcento = v => numero(v, 0, '%');
const AVISO_RATING = '<p class="nota">Rating: aproximação do HLTV 2.0 feita pela comunidade, não é o número oficial.</p>';

// só no Premier (tipo 11); as análises antigas não têm a pontuação
function pontuacao({ pontuacao: x }) {
  if (x?.tipo !== 11 || !(x.depois || x.antes)) return '';
  const d = x.depois && x.antes ? x.depois - x.antes : null;
  return `<div class="pontos">${premier(x.depois || x.antes)}${d === null ? '' : ` ${variacao(d)}`}</div>`;
}

const LADOS = { 2: ['tr', 'TR', 'atacando'], 3: ['ct', 'CT', 'defendendo'] };
/** Um botão por round, separados pelo lado em que o jogador estava. */
function andamento(eu) {
  const lados = new Map(eu.economia.map(x => [x.round, x.lado])), partes = [];
  eu.por_round.forEach((r, i) => {
    const lado = lados.get(i);
    if (!partes.length || (lado && partes.at(-1).lado && lado !== partes.at(-1).lado)) partes.push({ lado, rounds: [] });
    partes.at(-1).lado ??= lado;
    partes.at(-1).rounds.push([r, i]);
  });
  return `<div class="andamento">${partes.map(({ lado, rounds }) => { const [classe, nome, faz] = LADOS[lado] || []; return `<div><small>${nome ? `<b class="${classe}">De ${nome}</b>, ${faz}` : 'Rounds'}: ${
    rounds.filter(([r]) => r.venceu).length} de ${rounds.length} vencidos</small><div class="tracos">${rounds.map(([r, i]) => {
    const texto = `Round ${i + 1}: ${r.venceu ? 'vencido' : 'perdido'}, ${qtd(r.k, 'kill')}`;
    return `<button data-ver-round="${i}" class="${r.venceu ? 'ganhou' : ''}" title="${texto}" aria-label="${texto}">${i + 1}</button>`;
  }).join('')}</div></div>`; }).join('')}</div>`;
}

export function topo({ p, eu, data }) {
  const a = p.pontos[eu.time], b = p.pontos[1 - eu.time];
  const [texto, classe] = a > b ? ['Vitória', 'bom'] : a < b ? ['Derrota', 'ruim'] : ['Empate', 'medio'];
  return capa(p.mapa, { alto: `<span class="resultado ${classe}">${texto}</span><time>${data} · ${p.inicios.length} rounds</time>`,
    titulo: `<div class="placar"><b class="${classe}">${a}</b><span>x</span><b>${b}</b></div>${pontuacao(eu)}`,
    itens: [['Rating', numero(eu.rating, 2), avaliar('rating', eu.rating)], ['Kills', eu.kills], ['Assist.', eu.assist], ['Mortes', eu.mortes], ['ADR', numero(eu.adr), avaliar('adr', eu.adr)], ['KAST', porcento(eu.kast), avaliar('kast', eu.kast)]],
    pe: andamento(eu) });
}

// ---- Sua partida

// só o que foi destaque mesmo: entre os melhores da partida e acima da média dela. Pode não haver nenhum
const GERAIS = ['rating', 'kd', 'kills', 'adr'];  // sobem juntas: no máximo duas
function destaques({ p, eu }) {
  const total = p.jogadores.length;
  const itens = [['Rating', 'rating', fixo(2)], ['Dano por round', 'adr', fixo(0)], ['Rounds em que ajudou', 'kast', porcento], ['Kills na cabeça', 'hs', porcento],
    ['Kills por morte', 'kd', fixo(2)], ['Kills', 'kills'], ['Assistências', 'assist'], ['Companheiros vingados', 'trocas_feitas'],
    ['Primeiros duelos ganhos', 'abertura_ganha'], ['Dano de granada', 'dano_util'], ['Adversários cegados', 'inimigos_cegados']].map(([rotulo, k, formato = String]) => {
    const valores = p.jogadores.map(x => x[k]), v = eu[k], m = media(valores);
    return { k, rotulo, texto: formato(v), lugar: 1 + valores.filter(o => o > v).length, acima: v > m ? v / m : 0 };
  }).filter(x => x.acima && x.lugar <= Math.ceil(total * .3)).sort((a, b) => a.lugar - b.lugar || b.acima - a.acima)
    .filter((x, i, l) => !GERAIS.includes(x.k) || l.slice(0, i).filter(o => GERAIS.includes(o.k)).length < 2).slice(0, 5);
  return itens.length ? `<div class="destaques"><span class="rot">Seus destaques</span>${itens.map(x =>
    `<span class="destaque"><b>${x.lugar}º</b> ${x.rotulo} <span>${x.texto}</span></span>`).join('')}<small>posição entre os ${total} jogadores</small></div>` : '';
}

const antesDesta = ({ historico, arquivo }) => historico.slice(0, Math.max(0, historico.findIndex(h => h.demo === arquivo))).slice(-30);

/** Cada número contra a média das partidas anteriores: a barra sai do meio, para a direita quando foi melhor. */
function comparativo(ctx) {
  const { eu } = ctx, antes = antesDesta(ctx);
  const linhas = [['Rating (aprox.)', 'rating', 2], ['Kills', 'kills', 0], ['K/D', 'kd', 2], ['ADR', 'adr', 0], ['KAST', 'kast', 0, '%'],
    ['Headshot', 'hs', 0, '%'], ['Dano de utilitária', 'dano_util', 0]].map(([nome, k, casas, fim = '']) => {
    const m = mediaNum(antes, k);
    const agora = +eu[k].toFixed(casas), passado = m === null ? null : +m.toFixed(casas);
    const classe = passado === null || agora === passado ? '' : agora > passado ? 'bom' : 'ruim';
    const largura = classe ? Math.min(50, 50 * Math.abs(agora - passado) / (Math.abs(passado) || 1)) : 0;
    return `<span>${rotulo(nome)}</span><b class="${classe}">${numero(agora, casas, fim)}</b>
      <div class="diferenca" role="img" aria-label="${{ bom: 'acima da média', ruim: 'abaixo da média' }[classe] || 'igual à média'}"><i class="${classe}" style="width:${largura}%"></i></div><span class="passado">${numero(passado, casas, fim)}</span>`;
  }).join('');
  return `<div class="cx"><h2>Você contra a sua média</h2><div class="comparativo"><small></small><small>nesta</small><small>abaixo | acima</small><small>média</small>${linhas}</div>
    <p class="nota">${antes.length ? `Média das ${qtd(antes.length, 'partida')} antes desta.` : 'Ainda não há partidas anteriores a esta para comparar.'}</p></div>`;
}

// as dicas ficam gravadas na análise de cada partida: reescrever aqui vale também para as antigas, sem reler a demo
const DICAS = {
  'Poucas das suas mortes são trocadas: jogue mais perto de um colega.': 'Poucas das suas mortes foram vingadas: jogue mais perto de um companheiro.',
  'Você perde mais duelos de abertura do que ganha: peça flash antes do primeiro peek.': 'Você perdeu mais primeiros duelos do round do que ganhou: peça uma flash antes de aparecer.',
  'Menos de 1 granada por round: compre e use mais utilitárias.': 'Você jogou menos de 1 granada por round: compre e use mais granadas.',
  'KAST baixo: priorize sobreviver ou ser trocado.': 'Em muitos rounds você morreu sem matar nem ajudar (KAST baixo): tente sobreviver ou jogar perto de quem possa vingar você.',
  'HS% baixo: treine a mira na altura da cabeça.': 'Poucas das suas kills foram na cabeça: treine deixar a mira na altura da cabeça.',
};

/** O que a partida mostrou, em frases, e depois as dicas do motor. */
function leitura(ctx) {
  const { eu } = ctx, antes = mediaNum(antesDesta(ctx), 'rating'), { 2: tr, 3: ct } = eu.rating_lado, falas = [];
  if (antes !== null) falas.push([eu.rating >= antes ? 'bom' : 'ruim', `Seu rating foi ${numero(eu.rating, 2)}, ${eu.rating >= antes ? 'acima' : 'abaixo'} da sua média de ${numero(antes, 2)}.`]);
  if (tr !== undefined && ct !== undefined && Math.abs(tr - ct) > .3) falas.push(['', `Você rendeu mais de ${ct > tr ? 'CT' : 'TR'}: rating ${numero(Math.max(tr, ct), 2)}, contra ${numero(Math.min(tr, ct), 2)} do outro lado.`]);
  return `<div class="cx"><h2>Leitura da partida</h2>${falas.map(([tipo, t]) => `<div class="fala ${tipo}">${comTermos(t)}</div>`).join('')}${
    eu.dicas.length ? `<h3>O que melhorar</h3>${eu.dicas.map(d => `<div class="fala">${comTermos(DICAS[d] ?? d)}</div>`).join('')}` : ''}</div>`;
}

// ---- cartões de lances: recorte do radar, o que aconteceu e os botões. `mortes`: índices em p.mortes, para o recorte

const FEITOS = { 2: '2 kills', 3: '3 kills', 4: '4 kills', 5: 'ACE: 5 kills' };

function cartaoDeLance({ p, eu, guardada }, { n, seg, classe, selo, titulo, etiquetas, corpo, mortes }) {
  const r = eu.por_round[n], lado = eu.economia.find(x => x.round === n);
  return `<article class="lance ${classe}">${p.radar && mortes.length ? `<canvas width="560" height="300" data-recorte="${mortes.join(',')}" role="img" aria-label="Posições do lance no mapa"></canvas>` : ''}
    <div class="selo">${selo}</div><div class="corpo"><div class="entre"><b class="titulo">${titulo}</b><span class="rot">Round ${n + 1} · ${relogio(seg)}</span></div>
    <div class="etiquetas">${[lado && `<span class="${lado.lado === 3 ? 'ct' : 'tr'}">${lado.lado === 3 ? 'CT' : 'TR'}</span>`, `<span class="${r?.venceu ? 'bom' : 'ruim'}">${r?.venceu ? 'Round vencido' : 'Round perdido'}</span>`,
    lado && lado.compra !== 'Completa' && `<span>${esc(lado.compra)}</span>`, ...etiquetas.map(x => `<span>${x}</span>`)].filter(Boolean).join('')}</div>${corpo}
    <div class="botoes"><button class="principal" data-replay="${n}" data-seg="${seg}"${p.radar ? '' : ' disabled'}>Ver no replay 2D</button>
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
    etiquetas: [clutch && `${kills.length} kills em ${numero(dura, 1)} s`, hs && `${hs} na cabeça`].filter(Boolean),
    corpo: `<ol class="feitas">${kills.map(m => `<li><time>${relogio(m.seg)}</time>${comArma(m)}<span>${nomeDe(p, m.em)}</span></li>`).join('')}</ol>` });
}

// a mesma morte pode ter mais de um motivo para rever: vira um cartão só
function paraRever(ctx) {
  const { p, eu } = ctx, grupos = Object.values(Object.groupBy(eu.momentos, ([n, seg]) => `${n}|${seg.toFixed(1)}`));
  // o que mais custou vem primeiro: abrir o round morrendo e, depois, morrer com mais granadas
  const peso = g => g.reduce((s, x) => s + (/Primeira morte/.test(x[2]) ? 10 : +(x[2].match(/com (\d+) granadas/)?.[1] ?? 1)), 0);
  return grupos.sort((a, b) => peso(b) - peso(a)).map(g => {
    const [n, seg] = g[0], textos = g.map(x => x[2]), i = p.mortes.findIndex(m => m.round === n && m.em === eu.sid && Math.abs(m.seg - seg) < .1);
    const cegou = textos.join(' ').match(/flash cegou (\d+)/)?.[1], flash = cegou && `Sua flash cegou ${qtd(+cegou, 'companheiro')}`;
    if (flash || i < 0) return cartaoDeLance(ctx, { n, seg, classe: 'rever flash', selo: 'Flash em aliado', titulo: esc(flash || textos[0]), etiquetas: [], mortes: [],
      corpo: flash ? '<p>Avise antes de jogar, para o companheiro virar o rosto, ou faça a flash estourar mais alto.</p>' : '' });
    const m = p.mortes[i], granadas = textos.join(' ').match(/com (\d+) granadas/)?.[1], primeira = textos.some(t => /Primeira morte/.test(t));
    const dist = metros(m.pem, m.pde), meu = m.lem && lugar(m.lem), dele = m.lde && lugar(m.lde);
    return cartaoDeLance(ctx, { n, seg, classe: 'rever', selo: 'Sua morte', mortes: m.de ? [i] : [], titulo: primeira ? 'Você foi a primeira morte do round, e ninguém vingou' : `Você morreu com ${granadas} granadas`,
      etiquetas: [primeira && granadas && `${granadas} granadas sem usar`, dist !== null && `${Math.round(dist)} m`].filter(Boolean),
      corpo: `<p class="quem">${m.de ? `${comArma(m)}<span>${nomeDe(p, m.de)}</span>` : 'Sem assassino'}</p><p>${[meu && `Você: <b>${esc(meu)}</b>`, dele && `${nomeDe(p, m.de)}: <b>${esc(dele)}</b>`].filter(Boolean).join(' · ')}</p>
        <p>${primeira ? 'Dava para esperar uma flash ou um companheiro por perto?' : 'Alguma dessas granadas abriria o espaço antes do duelo?'}</p>` });
  });
}

// os 3 principais à vista; o resto a um clique
const lances = (nome, texto, l) => l.length ? `<h2>${nome}</h2><p class="nota">${texto}</p><div class="lances">${l.slice(0, 3).join('')}</div>${
  l.length > 3 ? `<details class="mais"><summary>Ver mais ${l.length - 3}</summary><div class="lances">${l.slice(3).join('')}</div></details>` : ''}` : '';

export function suaPartida(ctx) {
  const { eu } = ctx;
  const highlights = eu.por_round.map((r, n) => [n, r.k]).filter(([, k]) => k >= 2).sort((a, b) => b[1] - a[1]).map(([n]) => highlight(ctx, n)).filter(Boolean);
  return `<div class="colunas">${comparativo(ctx)}${leitura(ctx)}</div>
    ${destaques(ctx)}
    ${lances('Lances para rever', 'Da morte que mais custou ao time para a que menos custou.', paraRever(ctx))}${lances('Seus melhores lances', 'Rounds com 2 kills ou mais.', highlights)}`;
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

// ---- Visão geral (Detalhes fica em detalhes.js)

/** Os dois times. `ordem`: chave ou função. Coluna como em tabelaTime(), com `melhor` 1 (maior) ou -1 (menor) para a estrela e `barra`. */
export function placar({ p, eu }, colunas, ordem, grupos) {
  const chave = typeof ordem === 'function' ? ordem : x => x[ordem];
  const prontas = colunas.map(c => {
    const valores = p.jogadores.filter(x => !c.poucos?.(x)).map(c.valor).filter(v => typeof v === 'number');
    // sem ninguém se destacando (todos em zero, ou quase todos iguais), não há estrela
    const topo = !c.melhor || !valores.length ? undefined : c.melhor > 0 ? Math.max(...valores) : Math.min(...valores);
    return { ...c, maior: c.barra ? Math.max(1e-9, ...p.jogadores.map(x => c.valor(x) || 0)) : 0,
      topo: (c.melhor > 0 && !topo) || valores.filter(v => v === topo).length > 2 ? undefined : topo };
  });
  return [eu.time, 1 - eu.time].map(t => tabelaTime(`${t === eu.time ? 'Seu time' : 'Adversários'}: ${p.pontos[t]}`, t === eu.time, prontas,
    p.jogadores.filter(x => x.time === t).sort((a, b) => chave(b) - chave(a)), eu.sid, grupos)).join('') + CORES_DO_PLACAR;
}

export function visaoGeral(ctx) {
  const { jogadores } = ctx.p;
  const col = (nome, k, formato, limites) => ({ nome, valor: x => x[k], formato, limites, melhor: 1, barra: true });
  const podio = [...jogadores].sort((a, b) => b.rating - a.rating).slice(0, 3).map((x, i) =>
    `<div class="cx podio entre"><div><div class="rot">${i + 1}º da partida</div><b>${esc(x.nome)}</b></div><div class="nota-redonda" title="Rating">${numero(x.rating, 2)}</div></div>`).join('');
  const comPremier = jogadores.some(x => x.pontuacao?.tipo === 11 && x.pontuacao.antes);
  return `<div class="fila">${podio}</div>${placar(ctx, [...(comPremier ? [{ nome: 'Premier', valor: x => x.pontuacao?.antes || 0, formato: v => v ? premier(v) : '–' }] : []), col('Rating', 'rating', fixo(2), 'rating'), col('K/D', 'kd', fixo(2), 'kd'),
    col('ADR', 'adr', fixo(0), 'adr'), col('KAST', 'kast', porcento, 'kast'), col('Dano util.', 'dano_util')], 'rating')}${AVISO_RATING}`;
}

// ---- Utilitárias e Duelos

const TIPOS = [['flash', 'Flashes', 'flashes'], ['he', 'HEs', 'hes'], ['smoke', 'Smokes', 'smokes'], ['fogo', 'Molotovs', 'molotovs']];
/** Quantas granadas de cada tipo o time jogou, numa barra só. */
function barraDeGranadas(jogadores) {
  const partes = TIPOS.map(([classe, nome, k]) => [classe, nome, jogadores.reduce((s, x) => s + x.util[k], 0)]), total = partes.reduce((s, x) => s + x[2], 0);
  return total ? `<div class="granadas"><b>${qtd(total, 'granada')}</b><div>${partes.filter(x => x[2]).map(([classe, nome, q]) =>
    `<span class="g-${classe}" style="flex:${q}" title="${nome}: ${q} (${Math.round(100 * q / total)}%)"><b>${q}</b> ${nome}</span>`).join('')}</div></div>` : '';
}

/** `modo`: 'total' ou 'media' (o que cada granada rendeu); `extra`: rota detalhes, para o dinheiro que sobrou. */
export function utilitarias({ p, eu }, modo = 'total', extra = null) {
  const cada = (a, b) => u => u[b] ? u[a] / u[b] : null, c = (nome, valor, casas = 0, fim = '') => ({ nome, valor: x => valor(x.util, x), formato: v => numero(v, casas, fim) });
  const sobra = { nome: 'Dinheiro parado', valor: x => extra?.sobras?.[x.sid] ?? null, formato: v => v === null ? '–' : `$${numero(v)}` };
  const colunas = modo === 'media'
    ? [c('Cegou por flash', cada('cegados', 'flashes'), 2), c('Aliado por flash', cada('aliados_cegados', 'flashes'), 2), c('Tempo por cegado', cada('tempo_cego', 'cegados'), 1, ' s'),
      c('Flash que virou kill', u => u.flashes ? 100 * u.assist_flash / u.flashes : null, 0, '%'), c('Dano por HE', cada('dano_he', 'hes'), 1), c('Dano por molotov', cada('dano_fogo', 'molotovs'), 1), sobra]
    : [...['Flashes:flashes', 'Cegou:cegados', 'Seg. cego:tempo_cego', 'Cegou aliado:aliados_cegados', 'Assist. flash:assist_flash', 'Smokes:smokes', 'HEs:hes', 'Dano HE:dano_he', 'Molotovs:molotovs',
      'Dano fogo:dano_fogo', 'Sobraram:perdidas'].map(x => { const [nome, k] = x.split(':'); return { nome, valor: y => y.util[k], folga: k === 'tempo_cego' }; }), sobra];
  const grupos = modo === 'media' ? [['Flash', 4], ['Explosiva (HE)', 1], ['Fogo', 1], ['Ao morrer', 1]] : [['Flash', 5], ['Smoke', 1], ['Explosiva (HE)', 2], ['Fogo', 2], ['Ao morrer', 2]];
  const nota = ({ util: u }) => u.dano_he + u.dano_fogo + 10 * u.cegados;
  return `<div class="escolha" role="group" aria-label="Contas">${[['total', 'Total da partida'], ['media', 'O que cada granada rendeu']].map(([k, nome]) => `<button data-modo-util="${k}" aria-pressed="${k === modo}">${nome}</button>`).join('')}</div>${
    [eu.time, 1 - eu.time].map(t => { const time = p.jogadores.filter(x => x.time === t);
      return barraDeGranadas(time) + tabelaTime(t === eu.time ? 'Seu time' : 'Adversários', t === eu.time, colunas, time.sort((a, b) => nota(b) - nota(a)), eu.sid, grupos); }).join('')
  }<p class="nota">Do jogador que mais rendeu com granadas para o que menos rendeu. Clique no nome de uma coluna para ver o que ela quer dizer, ou no nome de um adversário para comparar a mira dele com a sua.</p>`;
}

// de onde vem cada medida de mira: [termo, menor é melhor, o que foi contado, valor na análise da partida (as outras vêm da rota detalhes)]
const MIRA = [['a_vista', false, 'tiro'], ['cabeca', false, 'acerto'], ['ate_acertar', true, 'contato'], ['parado', false, 'duelo'], ['mira', true, 'contato'], ['reacao', true, 'contato'], ['inicio', false, 'bala'], ['recuo', false, 'bala'],
  ['parado_rifle', false, 'rajada', x => [x.mira.parado, x.mira.tiros, 15]], ['ajuste', true, '', x => [x.mira.angulo]], ['hs', false, 'kill', x => [x.kills ? x.hs : null, x.kills, 10]]];
/** Uma linha da comparação. `dois`: [valor, amostras, mínimo] de cada um; só aponta o melhor quando os dois têm lances suficientes. */
function linhaDeMira(chave, menor, unidade, dois) {
  const vale = dois.every(([v, q, minimo]) => v !== null && !(q < minimo)), [a, b] = dois.map(x => x[0]), melhor = !vale || a === b ? -1 : a < b === menor ? 0 : 1;
  return [{ html: termo(chave) }, ...dois.map(([v, q, minimo], i) => ({ classe: i === melhor ? 'bom' : '',
    html: `<b>${comUnidade(chave, v)}</b>${unidade && v !== null ? `<small>${qtd(q, unidade)}${q < minimo ? ', poucos' : ''}</small>` : ''}` }))];
}
/** A mira dos dois na partida, lado a lado. `extra`: rota detalhes; null enquanto carrega. */
function miras(eu, dele, extra) {
  const tem = extra?.mira?.[eu.sid];
  const linhas = MIRA.filter(([chave, , , daPartida]) => daPartida || tem?.[chave]).map(([chave, menor, unidade, daPartida]) =>
    linhaDeMira(chave, menor, unidade, [eu, dele].map(x => daPartida ? daPartida(x) : extra.mira[x.sid]?.[chave] ?? [null, 0, 1])));
  return `<div class="cx miras"><h2>Mira na partida toda</h2><p class="nota">Contra todos os adversários. <b class="bom">▲</b> é quem foi melhor; com poucos lances, o app não aponta o melhor.</p>
    ${tabela(['Medida', 'Você', esc(dele.nome)], linhas)}${extra && !tem && !extra.erro ? '<p class="nota">As outras medidas precisam da demo: esta partida foi analisada antes do Raio-X existir e a demo já foi apagada.</p>' : ''}</div>`;
}
/** Só o que aconteceu entre os dois: acerto, rapidez e flashes. */
function entreVoces(eu, dele, extra) {
  if (!extra?.completa) return '';
  const dois = [[eu, dele], [dele, eu]].map(([a, b]) => extra.contra[a.sid]?.[b.sid] || { tiros: 0, acertos: 0, mira: null, ate_acertar: null, cegou: 0, tempo_cego: 0, cego_morreu: 0 });
  const flash = (nome, f) => [{ html: nome }, ...dois.map(d => ({ html: f(d) }))];
  return `<div class="cx miras"><h2>Só entre vocês</h2><p class="nota">São poucos lances: serve para entender esta partida, não para comparar os dois.</p>${tabela(['Medida', 'Você', esc(dele.nome)], [
    linhaDeMira('a_vista', false, '', dois.map(d => [d.tiros ? 100 * d.acertos / d.tiros : null])).map((x, i) => i ? { ...x, html: x.html + (dois[i - 1].tiros ? `<small>${dois[i - 1].acertos} de ${qtd(dois[i - 1].tiros, 'tiro')}</small>` : '') } : x),
    linhaDeMira('ate_acertar', true, '', dois.map(d => [d.ate_acertar])), linhaDeMira('mira', true, '', dois.map(d => [d.mira])),
    flash(`${termo('flash', 'Vezes em que cegou')} o outro`, d => `<b>${d.cegou}</b>${d.cegou ? `<small>${numero(d.tempo_cego, 1)} s no total</small>` : ''}`),
    flash('Vezes em que o outro morreu ainda cego', d => `<b>${d.cego_morreu}</b>`)])}</div>`;
}

const par = (p, a, b) => p.duelos[a.sid]?.[b.sid] || { kills: 0, hs: 0, dano: 0, armas: {} };
/** Você contra cada adversário; clicar num nome abre os detalhes embaixo. */
function contraTodos({ p, eu }, rivais, dele, extra) {
  const contra = extra?.completa ? extra.contra : null, d = (a, b) => contra[a.sid]?.[b.sid];
  const dano = Math.max(1, ...rivais.flatMap(x => [par(p, eu, x).dano, par(p, x, eu).dano]));
  const barra = (v, cor, classe = '') => `<td class="barra-dado ${classe}" style="--pct:${(v / dano).toFixed(2)};--time:var(--${cor})">${v}</td>`;
  const lado = (a, b, melhor) => `<td class="inicio ${melhor ? 'bom' : ''}">${a}</td><td>${b}</td>`, acerto = x => x?.tiros ? `${numero(100 * x.acertos / x.tiros, 0, '%')}` : '–';
  const linhas = rivais.map(x => {
    const a = par(p, eu, x), b = par(p, x, eu);
    return `<tr class="${x === dele ? 'eu' : ''}"><td><button type="button" class="ver-rival" data-rival="${esc(x.sid)}" aria-pressed="${x === dele}" title="${esc(x.nome)}">${esc(x.nome)}</button></td>
      ${lado(a.kills, b.kills, a.kills > b.kills)}${barra(a.dano, 'meu-time', 'inicio')}${barra(b.dano, 'adversario')}${lado(a.hs, b.hs)}${
      contra ? `${lado(acerto(d(eu, x)), acerto(d(x, eu)))}${lado(...[d(eu, x), d(x, eu)].map(y => y?.cegou ? `${y.cegou}x` : '0'))}` : ''}</tr>`;
  }).join('');
  const grupos = [['Kills', 'kill'], ['Dano'], ['Kills na cabeça', 'hs'], ...(contra ? [['Acerto à vista', 'a_vista'], ['Cegou', 'flash']] : [])];
  return `<div class="cx"><h2>Você contra cada adversário</h2><p class="nota">Clique num nome para ver as armas, a mira e as flashes entre vocês.</p><div class="rola"><table class="times contra-todos"><tr class="grupos"><th></th>${
    grupos.map(([nome, chave]) => `<th colspan="2" scope="colgroup">${chave ? termo(chave, nome) : nome}</th>`).join('')}</tr><tr><th scope="col">Adversário</th>${
    grupos.map(() => '<th scope="col" class="inicio">Você</th><th scope="col">Rival</th>').join('')}</tr>${linhas}</table></div></div>`;
}

export function duelos(ctx, extra = null) {
  const { p, eu, rival } = ctx, rivais = p.jogadores.filter(x => x.time !== eu.time).sort((a, b) => a.nome.localeCompare(b.nome));
  if (!rivais.length) return '<p class="nota">Nenhum adversário nesta demo.</p>';
  // começa por quem mais matou você
  const porPerigo = rivais.toSorted((a, b) => par(p, b, eu).kills - par(p, a, eu).kills);
  const dele = rivais.find(x => x.sid === rival) || porPerigo[0], da = par(p, eu, dele), db = par(p, dele, eu);
  const armas = (d, titulo) => Object.keys(d.armas).length ? barrasDeArmas(d.armas, titulo) : `<div class="cx"><h3>${esc(titulo)}</h3><p class="nota">Nenhuma kill.</p></div>`;
  const perto = entreVoces(eu, dele, extra), geral = miras(eu, dele, extra);
  return `${contraTodos(ctx, porPerigo, dele, extra)}${confronto(eu.nome, dele.nome, da, db)}
    <div class="colunas">${armas(da, 'Com que arma você matou')}${armas(db, `Com que arma ${dele.nome} matou você`)}</div>${perto ? `<div class="colunas">${perto}${geral}</div>` : geral}`;
}

// ---- Round a round

/** O que aconteceu num round: compra, resultado e cada duelo do jogador. */
function detalheDoRound({ p, eu }, i) {
  const r = eu.por_round[i], e = eu.economia.find(x => x.round === i), duelos = p.mortes.filter(m => m.round === i && ((m.de === eu.sid && m.inimigo) || m.em === eu.sid));
  return `<div class="detalhe"><div class="entre"><h3>Round ${i + 1}: <span class="${r.venceu ? 'bom' : 'ruim'}">${r.venceu ? 'vencido' : 'perdido'}</span></h3><button data-replay="${i}" data-seg="0"${p.radar ? '' : ' disabled'}>Ver no replay 2D</button></div>
    <p>${e ? `De ${LADOS[e.lado][1]}. Compra: ${rotulo(e.compra)}, com $${numero(e.valor)} em equipamento. ` : ''}${qtd(r.k, 'kill')}, ${qtd(r.a, 'assistência')} e ${r.d ? 'você morreu' : 'você sobreviveu'}.</p>
    ${duelos.length ? `<ol class="feitas">${duelos.map(m => `<li><time>${relogio(m.seg)}</time>${comArma(m)}<span>${m.em === eu.sid ? `<b class="ruim">Morreu</b>${m.de ? ` para ${nomeDe(p, m.de)}` : ''}` : `<b class="bom">Matou</b> ${nomeDe(p, m.em)}`}${
      (l => l ? ` · ${esc(lugar(l))}` : '')(m.em === eu.sid ? m.lem : m.lde)}</span></li>`).join('')}</ol>` : ''}</div>`;
}

export function roundARound(ctx) {
  const { eu } = ctx, pior = eu.por_round.reduce((b, r, i, l) => r.impacto < l[b].impacto ? i : b, 0), round = ctx.roundVisto ?? pior;
  const venceu = v => ({ html: v ? '<b class="bom">vencido</b>' : '<b class="ruim">perdido</b>' }), compras = {};
  for (const r of eu.economia) {
    const c = compras[r.compra] ??= [r.compra, 0, 0, 0];
    c[1]++; c[2] += r.venceu; c[3] += r.kills;
  }
  const compra = k => ({ html: rotulo(k) });
  const economia = eu.economia.length ? `<div class="cx"><h2>${termo('bolso')}: o que cada compra rendeu</h2>${tabela(['Compra', 'Rounds', 'Vitórias', 'Kills'],
    ['Pistol', 'Eco', 'Forçado', 'Completa'].filter(k => compras[k]).map(k => [compra(k), ...compras[k].slice(1)]))}
    <details class="mais"><summary>Ver a compra de cada round</summary>${tabela(['Round', 'Lado', 'Equipamento', 'Compra', 'Kills', 'Resultado'], eu.economia.map(r =>
    [r.round + 1, r.lado === 3 ? 'CT' : 'TR', `$${numero(r.valor)}`, compra(r.compra), r.kills, venceu(r.venceu)]))}</details></div>` : '';
  const lados = [2, 3].map(k => { const [classe, nome, faz] = LADOS[k]; return `<div class="cx lado-jogador" style="--lado:var(--${classe})"><h3>De ${nome}, ${faz}</h3>${
    eu.rating_lado[k] === undefined ? '<p class="nota">Sem rounds deste lado.</p>' : medida('rating', eu.rating_lado[k], 'deste lado, nesta partida')}</div>`; }).join('');
  return `<div class="colunas">${lados}</div>${graficoImpacto(eu.por_round, round, detalheDoRound(ctx, round))}
    ${economia}${AVISO_RATING}`;
}

// ---- Evolução (aberta pela barra lateral, não depende da partida)

const taxaDeVitorias = lista => {
  const validas = lista.filter(h => h.venceu !== null);
  return validas.length ? `${Math.round(100 * validas.filter(h => h.venceu === 1).length / validas.length)}%` : '–';
};
const mediaNum = (lista, k) => media(lista.map(h => h[k]).filter(v => v !== null));
const mediaDe = (lista, k, casas = 2) => numero(mediaNum(lista, k), casas);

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
  const cartoes = s.lista.map((x, i) => `<article class="cx sugestao ${x.forte ? 'forte' : ''}">${x.forte ? '<span class="rot">Comece por esta</span>' : ''}<h3>${i + 1}. ${esc(x.titulo)}</h3><p>${comTermos(x.porque)}</p>
      <ul>${x.fazer.map(t => `<li>${comTermos(t)}</li>`).join('')}</ul>${botaoDaSugestao(x)}</article>`).join('');
  const tendencia = s.tendencia.length ? `<h2>Últimas 5 partidas comparadas com as anteriores</h2><div class="fila">${s.tendencia.map(t =>
    `<div class="cx med"><div class="nome">${rotulo(t.nome)}</div><div class="val">${t.agora} <small class="${SETA[t.rumo][1]}">${{ 1: '▲ subiu', 0: '= igual', '-1': '▼ caiu' }[t.rumo]}</small></div><p>antes: ${t.antes}</p></div>`).join('')}</div>` : '';
  return `${tendencia}<h2>O que fazer para melhorar</h2>${s.pausa ? `<div class="fala ruim"><b>Na última sessão, sinal de cansaço:</b> ${esc(s.pausa.motivo)}. Uma pausa ajuda mais que outra partida.</div>` : ''}
    ${cartoes ? `<div class="sugestoes">${cartoes}</div>` : `<div class="dica">${semSugestao(s)}</div>`}
    ${s.fortes.length ? `<div class="fala bom"><b>Continue assim:</b> você ${esc(s.fortes.join(', '))}.</div>` : ''}${s.treino >= 3 ? `<p class="nota">Seu último treino salvo no 5e_aimhub foi há ${s.treino} dias.</p>` : ''}${cartoes ? `<p class="nota">Sugestões tiradas de ${s.partidas} partida${s.partidas === 1 ? '' : 's'} analisada${s.partidas === 1 ? '' : 's'}, da mais urgente para a menos urgente.${s.partidas < 5 ? ' Com tão poucas partidas, tome como indício.' : ''}</p>` : ''}`;
}

const diaHora = d => d.replace(/^(\d+)-(\d+)-(\d+)/, '$3/$2/$1');  // no banco é ano-mês-dia, que ordena sozinho
const corDoRating = v => ({ html: numero(v, 2), classe: avaliar('rating', v) });

/** Tela da barra lateral, com todas as partidas já abertas do jogador. `nome` pode faltar. */
export function evolucao(historico, nome = '') {
  if (!historico.length) return '<div class="espera">A evolução aparece aqui depois que suas partidas forem lidas.</div>';
  const grupos = Object.entries(Object.groupBy(historico, h => h.mapa)).sort((a, b) => b[1].length - a[1].length);
  const forma = historico.slice(-10).map(h => {
    const [letra, classe] = { 1: ['V', 'bom'], 0: ['D', 'ruim'], 0.5: ['E', 'medio'] }[h.venceu] || ['–', ''];
    return `<span class="${classe}" title="${esc(`${diaHora(h.data)} · ${nomeMapa(h.mapa)}`)}">${letra}</span>`;
  }).join('');
  const vitorias = historico.filter(h => h.venceu === 1).length;
  const topo = `${cabecalho('Evolução', `${nome ? `${esc(nome)}: ` : ''}${qtd(historico.length, 'partida')}, ${qtd(vitorias, 'vitória')}. Veja se você está melhorando, em quê e em quais mapas.`,
    `<div class="forma" role="img" aria-label="Últimas partidas, da mais antiga para a mais nova">${forma}</div>`)}
    ${cartoes([['Vitórias', taxaDeVitorias(historico)], ...[['Rating', 'rating', 2], ['ADR', 'adr', 0], ['K/D', 'kd', 2]].map(([r, k, casas]) =>
    [r, mediaDe(historico, k, casas), avaliar(k, mediaNum(historico, k))])])}`;
  const rotulos = historico.map(h => `${diaHora(h.data).slice(0, 5)} ${nomeMapa(h.mapa)}`);
  // todos os gráficos já vão prontos; os botões só escolhem qual aparece
  const medidas = [['rating', 'Rating', 'Rating'], ['adr', 'ADR', 'Dano por round'], ['kast', 'KAST', 'Rounds em que ajudou'], ['kd', 'K/D', 'Kills por morte'], ['hs', 'Headshot', 'Na cabeça']];
  const graficos = historico.length < 2
    ? '<div class="dica">Os gráficos aparecem com pelo menos 2 partidas do mesmo jogador. Abra outra partida no Início.</div>'
    : `<div class="escolha" role="group" aria-label="Medida">${medidas.map(([k, , curto], i) => `<button data-medida="${k}" aria-pressed="${!i}">${curto}</button>`).join('')}</div>
      ${medidas.map(([k, nome], i) => { const l = historico.map((h, j) => [rotulos[j], h[k]]).filter(x => x[1] !== null);
    return `<div data-grafico="${k}"${i ? ' hidden' : ''}>${l.length ? linhaDoTempo(nome, l.map(x => x[0]), l.map(x => x[1])) : '<p class="nota">Sem dados desta medida.</p>'}</div>`; }).join('')}`;
  const porMapa = tabela(['Mapa', 'Partidas', 'Vitórias', 'Rating', 'Rating TR', 'Rating CT', 'ADR', 'KAST'], grupos.map(([mapa, g]) =>
    [nomeMapa(mapa), g.length, taxaDeVitorias(g), ...['rating', 'rating_tr', 'rating_ct'].map(k => corDoRating(mediaNum(g, k))), mediaDe(g, 'adr', 0), porcento(mediaNum(g, 'kast'))]));
  const partidas = tabela(['Data', 'Mapa', 'Resultado', 'Rating', 'K/D', 'ADR', 'HS', 'KAST'], historico.toReversed().map(h => {
    const [texto, classe] = { 1: ['Vitória', 'bom'], 0: ['Derrota', 'ruim'], 0.5: ['Empate', 'medio'] }[h.venceu] || ['–', ''];
    return [diaHora(h.data), nomeMapa(h.mapa), { html: `<b class="${classe}">${texto}</b>` }, corDoRating(h.rating), numero(h.kd, 2), numero(h.adr), porcento(h.hs), porcento(h.kast)];
  }));
  return `${topo}<div data-sugestoes></div><h2>Partida a partida</h2>${graficos}<h2>Por mapa e lado</h2>${porMapa}
    <details class="mais"><summary>Ver ${qtd(historico.length, 'partida')} uma a uma</summary>${partidas}</details>`;
}
