// Tela Raio-X: o que custa duelos, granadas e dinheiro, e o que treinar. Os números vêm prontos de motor/raiox.py.
import { cor, dataHora, esc, lugar, nomeMapa, qtd, relogio } from './util.js';
import { cabecalho, cartoes, explica, faixa, linhaDoTempo, medidor, premier, recolhido, tabela, variacao } from './blocos.js';
import { guardarMedidas, medida as grande, nota as avaliar, rotulo, selo } from './termos.js';
import { silhueta } from './armas.js';
import { balancoDeGranadas } from './granadas.js';
import { imagemDoMapa, projetar, TAMANHO } from './radar.js';
import { n } from './util.js';

const estado = { aba: 0, escopo: '', mapaMira: '', mapaGranada: '', tipo: '' };  // vale enquanto o app está aberto
const ABAS = [['Próximo Degrau', degrau], ['Mira', mira], ['Decisões', decisoes], ['Granada Perdida', granadas], ['Cabeça Fria', cabeca]];
const pct = (a, b) => b ? Math.round(100 * a / b) : null;
const fala = (tipo, texto) => `<div class="fala ${tipo}">${texto}</div>`;
const nota = texto => `<p class="nota">${texto}</p>`;
const mediana = v => { const o = v.toSorted((a, b) => a - b), m = o.length >> 1; return o.length ? o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2 : null; };
const casas = u => u === '%' ? 0 : u === '°' ? 1 : 2;
const medida = (x, v) => n(v, casas(x.unidade), x.unidade);
const ideia = (nome, explica) => `<h2>${nome}</h2>${nota(explica)}`;
const POUCO = 'Ainda há poucos lances medidos para uma conclusão.';

// ---- pedaços

/** Um botão que leva ao instante no replay 2D. `x`: { partida: índice em sel, d }. */
const ver = (r, x, round, seg) => `<button data-abrir="${esc(r.sel[x.partida].id)}" data-round-de="${round}" data-seg-de="${seg}" title="Ver no replay 2D" aria-label="Ver no replay 2D">▶ Rever</button>`;
const quando = (r, x, round, seg) => `${r.sel.length > 1 ? `${esc(nomeMapa(r.sel[x.partida].mapa))} ${dataHora(r.sel[x.partida].quando).slice(0, 5)} · ` : ''}Round ${round + 1}, ${relogio(seg)}`;
const linha = (r, x, round, seg, titulo, detalhe, classe = 'ruim') => `<div class="duelo-linha ${classe}"><span><b>${titulo}</b><small>${quando(r, x, round, seg)}${detalhe && ` · ${detalhe}`}</small></span>${ver(r, x, round, seg)}</div>`;
const A_VISTA = 3, NO_MAXIMO = 30;
const lista = (titulo, itens) => itens.length ? `<div class="cx"><h3>${titulo}</h3>${itens.slice(0, A_VISTA).join('')}${
  recolhido(titulo, `Ver mais ${Math.min(itens.length, NO_MAXIMO) - A_VISTA}`, itens.slice(A_VISTA, NO_MAXIMO).join(''))}${itens.length > NO_MAXIMO ? nota(`Há mais ${itens.length - NO_MAXIMO} fora desta lista. Para ver menos de cada vez, escolha uma partida só, no alto da tela.`) : ''}</div>` : '';

function evolucao(r, ...chaves) {
  const graficos = chaves.map(k => {
    const x = r.medidas[k], pontos = r.evolucao.filter(e => e.medidas[k] !== null);
    return pontos.length < 2 ? '' : linhaDoTempo(x.nome, pontos.map(e => dataHora(e.quando).slice(0, 5)), pontos.map(e => +e.medidas[k].toFixed(casas(x.unidade))), nota(`Por sessão de jogo${x.menor ? '. Aqui, menor é melhor' : ''}.`));
  }).join('');
  return recolhido(`evolucao-${chaves[0]}`, 'Ver a evolução por sessão de jogo', graficos && `<div class="colunas">${graficos}</div>`);
}

const barra = (rotulo, a, b) => medidor(rotulo, pct(a, b), `${a} de ${b}`);
const semDados = r => r.sel.some(m => m.completa) ? '' : fala('', 'Esta parte precisa da demo. As partidas escolhidas foram analisadas antes do Raio-X existir e a demo delas já foi apagada.');

// ---- 1. Próximo Degrau

/** Um cartão por função, com o número principal; clicar leva à explicação. Os limites são os mesmos de cada seção. */
function resumo(r) {
  const { duelos: d, contatos: c, mortes: m, trocas: t, compras: b, granadas: g, medidas } = r;
  const andando = pct(d.filter(x => x.d[2] > x.d[3]).length, d.length), gratis = pct(m.filter(x => x.d.motivos.length).length, m.length);
  const perdidas = pct(g.filter(x => x.d[6]).length, g.length), erros = b.filter(x => x.d.erro).length;
  const mirar = c.length < 10 ? null : medidas.mira.valor;
  const itens = [
    [1, 'Tiro Parado', n(andando === null ? null : 100 - andando, 0, '%'), 'dos duelos com o primeiro tiro parado', avaliar('parado', andando === null ? null : 100 - andando)],
    [1, 'Controle do Spray', medida(medidas.inicio, medidas.inicio.valor), 'de acerto nas 3 primeiras balas', ''],
    [1, 'Mira Pronta', n(mirar, 1, '°'), 'da mira até a cabeça; menos é melhor', avaliar('mira', mirar)],
    [2, 'Morte de Graça', n(gratis, 0, '%'), 'das suas mortes eram evitáveis', avaliar('gratis', gratis)],
    [2, 'Vingança Rápida', n(pct(t.filter(x => x.d.segundos !== null && x.d.segundos <= 3).length, t.length), 0, '%'), 'dos companheiros vingados em 3 s', ''],
    [2, 'Bolso Inteligente', b.length ? n(erros) : '–', `compra${erros === 1 ? '' : 's'} para rever em ${b.length} rounds`, b.length ? erros ? 'medio' : 'bom' : ''],
    [3, 'Granada Perdida', n(perdidas, 0, '%'), 'das granadas não renderam', ''],
    [4, 'Cabeça Fria', r.cansaco.alerta ? 'Pausar' : 'Tranquilo', 'na última sessão', r.cansaco.alerta ? 'ruim' : 'bom'],
  ];
  return `<h2>Seu resumo</h2><div class="resumo">${itens.map(([aba, nome, valor, texto, classe]) =>
    `<button data-secao="${aba}" data-alvo="${nome}"><span class="nome">${nome}</span><span class="val">${valor} ${nome === 'Cabeça Fria' ? '' : selo(classe)}</span><small>${texto}</small></button>`).join('')}</div>
    ${nota('Sem selo: o app ainda não tem um limite definido para essa medida. Clique num cartão para ver os detalhes.')}`;
}

function degrau(r) {
  const m = r.metas;
  if (!m) return resumo(r) + fala('', 'A pontuação só existe no Premier. Ela aparece aqui quando houver uma partida Premier entre as escolhidas.');
  const { pontuacao: p } = r, ultima = p.at(-1), mudou = ultima.depois !== null && ultima.antes ? ultima.depois - ultima.antes : null;
  const cartao = `<div class="cx"><div class="entre"><h3>Sua pontuação Premier</h3><span class="rot">${ultima.vitorias} vitórias no Premier</span></div>
    <div class="entre degrau"><span>${premier(m.pontos, true)}${mudou === null ? '' : `<span>${variacao(mudou)} na última</span>`}</span><span>${m.falta === 1 ? 'Falta' : 'Faltam'} <b>${n(m.falta)}</b> ${m.falta === 1 ? 'ponto' : 'pontos'} para a faixa de ${premier(m.base)}</span></div>
    <div class="trilho"><i style="width:${100 * (m.pontos - m.base + 5000) / 5000}%"></i></div></div>`;
  const grafico = p.length > 1 ? linhaDoTempo('Pontuação depois de cada partida', p.map(x => `${dataHora(x.quando).slice(0, 5)} ${nomeMapa(x.mapa)}`), p.map(x => x.depois ?? x.antes)) : '';
  const linhas = m.linhas.toSorted((a, b) => b.atraso - a.atraso).map(l => {
    const [classe, texto] = l.atraso > .5 ? ['ruim', 'atrás'] : l.atraso > .1 ? ['medio', 'um pouco atrás'] : l.atraso < -.1 ? ['bom', 'já acima'] : ['', 'igual'];
    return `<tr><td>${rotulo(esc(l.nome))}</td><td><b>${medida(l, l.eu)}</b></td><td>${medida(l, l.faixa)}</td><td class="${classe}">${texto}</td></tr>`;
  }).join('');
  const comparacao = linhas ? `<h2>Você contra a faixa de cima</h2><div class="rola"><table><tr><th>O que foi medido</th><th>Você</th><th>${n(m.base)} a ${n(m.base + 4999)}</th><th>Situação</th></tr>${linhas}</table></div>
    ${nota(`Você: últimos 7 dias, ${m.partidas} partida${m.partidas === 1 ? '' : 's'}. Faixa de cima: ${m.jogadores} jogadores com essa pontuação que estavam nas suas partidas. Quanto mais partidas o app ler, mais firme fica a comparação.`)}`
    : fala('', `Ainda não há jogadores suficientes da faixa de ${n(m.base)} nas suas partidas para comparar.`);
  const total = m.gargalos.reduce((s, g) => s + g.treino.reduce((a, t) => a + t[0], 0), 0);
  const rotina = m.gargalos.length ? `<h2>Aquecimento da semana · ${total} min</h2><div class="colunas">${m.gargalos.map((g, i) => `<div class="cx"><div class="entre"><h3>${i + 1}. ${rotulo(esc(g.nome))}</h3><span class="rot">${medida(g, g.eu)} → ${medida(g, g.faixa)}${g.atraso <= .1 ? ' · quase igual' : ''}</span></div>
    ${g.treino.map(([min, texto]) => `<div class="lin"><b class="medio">${min} min</b><span class="cresce">${esc(texto)}</span></div>`).join('')}</div>`).join('')}</div>${
    m.gargalos.every(g => g.atraso <= .5) ? nota('A distância nessas medidas é pequena: encare como ajuste, não como defeito.') : ''}`
    : linhas && fala('bom', 'Nas medidas comparadas você já está igual ou acima da faixa de cima.');
  return `<div class="${grafico ? 'colunas' : ''}">${cartao}${grafico}</div>${resumo(r)}${rotina}${comparacao}`;
}

// ---- 2. Mira

function tiroParado(r) {
  const d = r.duelos, andando = d.filter(x => x.d[2] > x.d[3]), parados = d.filter(x => x.d[2] <= x.d[3]);
  if (!d.length) return fala('', POUCO);
  const vence = l => { const c = l.filter(x => x.d[6] !== null); return [c.filter(x => x.d[6]).length, c.length]; }, [a, b] = vence(parados), [c, e] = vence(andando);
  const armas = Object.entries(Object.groupBy(d, x => x.d[4])).sort((x, y) => y[1].length - x[1].length).slice(0, 6);
  const p = pct(andando.length, d.length);
  return `<div class="colunas"><div class="cx">${grande('parado', 100 - p, `dos duelos começaram com você parado. Em ${andando.length} de ${d.length}, você ainda se movia.`)}</div>
    ${b >= 8 && e >= 8 ? `<div class="cx"><h3>Duelos que você venceu</h3>${barra('Atirando parado', a, b)}${barra('Atirando andando', c, e)}</div>` : ''}</div>
    <div class="colunas"><div class="cx"><h3>Primeiro tiro parado, por arma</h3>${armas.map(([arma, l]) => barra(silhueta(arma, 'icone'), l.filter(x => x.d[2] <= x.d[3]).length, l.length)).join('')}</div>
    ${lista('Duelos perdidos atirando em movimento', perdidos(r, andando))}</div>${evolucao(r, 'parado')}`;
}
const perdidos = (r, andando) => andando.filter(x => x.d[6] === false).sort((a, b) => b.d[2] / b.d[3] - a.d[2] / a.d[3])
  .map(x => linha(r, x, x.d[0], x.d[1], `${n(x.d[2] / x.d[3], 1)}x o limite de velocidade`, `${silhueta(x.d[4])}${x.d[5] === null ? '' : ` · ${Math.round(x.d[5])} m`}`));

function spray(r) {
  const distancias = [['Até 10 m', 0, 10], ['10 a 20 m', 10, 20], ['Mais de 20 m', 20, Infinity]], partes = [['Balas 1 a 3', 0, 3], ['Balas 4 a 10', 3, 10], ['Da 11ª em diante', 10, 99]];
  const total = (l, de, ate) => { const b = l.map(x => x.d[2].slice(de, ate)).join(''); return [b.split('1').length - 1, b.length]; };
  if (total(r.rajadas, 0, 99)[1] < 30) return fala('', POUCO);
  const longe = r.rajadas.filter(x => x.d[1] > 20), presas = longe.filter(x => x.d[2].length > 10), [a, b] = total(r.rajadas, 0, 3), [c, d] = total(r.rajadas, 3, 10), falas = [];
  if (longe.length >= 8) falas.push(pct(presas.length, longe.length) >= 20
    ? fala('ruim', `De longe você segura o botão por tempo demais: em ${presas.length} de ${longe.length} rajadas a mais de 20 m você passou de 10 balas. Solte na 3ª ou 4ª bala e recomece.`)
    : fala('bom', `De longe você solta o botão na hora certa: ${presas.length ? `só ${presas.length} de ${longe.length} rajadas a mais de 20 m ${presas.length === 1 ? 'passou' : 'passaram'}` : `nenhuma das ${longe.length} rajadas a mais de 20 m passou`} de 10 balas.`));
  if (b >= 40 && d >= 40) falas.push(c / d < a / b * .6
    ? fala('ruim', `O problema está no recuo: o acerto cai de ${pct(a, b)}% nas 3 primeiras balas para ${pct(c, d)}% da 4ª à 10ª.`)
    : a / b < .3 ? fala('ruim', `O problema está no começo: só ${pct(a, b)}% das 3 primeiras balas acertam. Ajuste a mira antes de apertar.`)
      : fala('bom', `Você mantém a rajada: ${pct(a, b)}% de acerto nas 3 primeiras balas e ${pct(c, d)}% da 4ª à 10ª.`));
  return `${falas.join('') || fala('', POUCO)}<div class="trio">${distancias.map(([nome, de, ate]) => {
    const l = r.rajadas.filter(x => x.d[1] >= de && x.d[1] < ate);
    return `<div class="cx"><h3>${nome} · ${l.length} rajadas</h3>${partes.map(([p, i, j]) => barra(p, ...total(l, i, j))).join('')}</div>`;
  }).join('')}</div>${evolucao(r, 'inicio', 'recuo')}`;
}

const dividir = l => l.slice(0, 5).join('') + recolhido('lugares-mira', `Outros lugares (${l.length - 5})`, l.slice(5).join(''));
const erroDe = d => Math.hypot(d[4], d[5]);
function miraPronta(r) {
  const c = r.contatos;
  if (c.length < 10) return fala('', POUCO);
  const chao = c.filter(x => x.d[5] > 3), alto = c.filter(x => x.d[5] < -3), lado = c.filter(x => Math.abs(x.d[4]) > 10), falas = [];
  if (chao.length / c.length >= .15) falas.push(fala('ruim', `Em ${pct(chao.length, c.length)}% dos contatos sua mira estava baixa, mais de 3° abaixo da cabeça.`));
  if (alto.length / c.length >= .15) falas.push(fala('ruim', `Em ${pct(alto.length, c.length)}% dos contatos sua mira estava alta, mais de 3° acima da cabeça.`));
  if (lado.length / c.length >= .2) falas.push(fala('ruim', `Em ${pct(lado.length, c.length)}% dos contatos o adversário apareceu a mais de 10° para o lado: a mira não estava no canto certo.`));
  const zonas = Object.values(Object.groupBy(c.filter(x => x.d[7]), x => `${r.sel[x.partida].mapa}|${x.d[7]}`)).filter(l => l.length >= 3)
    .map(l => ({ mapa: r.sel[l[0].partida].mapa, nome: l[0].d[7], q: l.length, erro: mediana(l.map(x => erroDe(x.d))), altura: mediana(l.map(x => x.d[5])), lado: mediana(l.map(x => Math.abs(x.d[4]))) })).sort((a, b) => b.erro - a.erro);
  return `<div class="cx">${grande('mira', r.medidas.mira.valor, 'da sua mira até a cabeça do adversário, 0,2 s antes de você vê-lo')}</div>
    ${cartoes([['Mira baixa', `${pct(chao.length, c.length)}%`], ['Mira alta', `${pct(alto.length, c.length)}%`],
    ['Longe do canto', `${pct(lado.length, c.length)}%`], ['Até o primeiro tiro', medida(r.medidas.reacao, r.medidas.reacao.valor)]])}
    ${falas.join('') || fala('bom', 'Altura e lado da mira estão bons na maioria dos contatos.')}
    <div class="mapa-duelos"><div><div class="filtros">${escolherMapa(r, 'mapaMira', c)}</div><div class="mapas"><figure><canvas data-mira width="${TAMANHO}" height="${TAMANHO}"></canvas></figure></div>
      ${nota('<b class="bom">Verde</b>: até 3°. <b class="medio">Amarelo</b>: até 8°. <b class="ruim">Vermelho</b>: mais que isso. O ponto cheio é você; o vazio, o adversário.')}</div>
    <div>${zonas.length ? `<h3>Onde a mira chega pior</h3>${dividir(zonas.map(z => `<div class="zona parada"><b>${esc(lugar(z.nome, z.mapa))}</b><b>${n(z.erro, 1, '°')}</b><small>${esc(nomeMapa(z.mapa))} · ${z.q} contatos · ${
      z.lado > 4 ? 'longe do canto' : z.altura > 2 ? 'mira baixa' : z.altura < -2 ? 'mira alta' : 'o erro varia'}</small></div>`))}` : nota('Ainda não há 3 contatos no mesmo lugar.')}</div></div>
    ${evolucao(r, 'mira', 'reacao')}
    ${explica('Contato visual é o instante em que o próprio jogo marca que você viu o adversário. Só entram adversários que apareceram perto de onde você olhava: quem surge pelas costas não conta. Tempo até o primeiro tiro inclui a mira, não só o reflexo.')}`;
}

function mira(r) {
  return semDados(r) || `${ideia('Tiro Parado', 'Em quantos duelos você já estava parado no primeiro tiro. Vale como parado até 34% da velocidade máxima com a arma: até aí, ela ainda é precisa.')}${tiroParado(r)}
    ${ideia('Controle do Spray', 'Acerto conforme a posição da bala na rajada, só em duelos, com armas automáticas.')}${spray(r)}
    ${ideia('Mira Pronta', 'Distância entre a sua mira e a cabeça do adversário, 0,2 s antes de você vê-lo.')}${miraPronta(r)}`;
}

// ---- 3. Decisões

const MOTIVOS = { granada: 'com granada na mão', recarga: 'recarregando', sozinho: 'longe do time, sem ninguém vingar' };
function mortes(r) {
  const m = r.mortes, gratis = m.filter(x => x.d.motivos.length);
  if (!m.length) return fala('', POUCO);
  // a recarga só é conhecida nas partidas com medidas completas
  const contar = k => { const l = k === 'recarga' ? m.filter(x => r.sel[x.partida].completa) : m; return [l.filter(x => x.d.motivos.includes(k)).length, l.length]; };
  return `<div class="cx">${grande('gratis', pct(gratis.length, m.length), `das suas mortes (${gratis.length} de ${m.length}) ${gratis.length === 1 ? 'teve' : 'tiveram'} um motivo que dava para evitar`)}</div>
    <div class="colunas"><div class="cx"><h3>Por quê</h3>${Object.entries(MOTIVOS).map(([k, texto]) => barra(texto[0].toUpperCase() + texto.slice(1), ...contar(k))).join('')}
      ${explica('Longe do time: havia companheiro vivo, mas a mais de 25 m de você, e ninguém matou o assassino em 5 s. O app não enxerga paredes, então não sabe se você tinha cobertura.')}</div>
    ${lista('Mortes de graça mais recentes', gratis.toReversed().map(x => linha(r, x, x.d.round, x.d.seg, x.d.motivos.map(k => MOTIVOS[k]).join(' e ').replace(/^./, c => c.toUpperCase()),
      [x.d.lugar && esc(lugar(x.d.lugar, r.sel[x.partida].mapa)), x.d.aliado !== null && x.d.motivos.includes('sozinho') && `companheiro mais próximo a ${x.d.aliado} m`].filter(Boolean).join(' · '))))}</div>${evolucao(r, 'gratis')}`;
}

function vinganca(r) {
  const t = r.trocas, feitas = t.filter(x => x.d.segundos !== null), boas = feitas.filter(x => x.d.segundos <= 3);
  if (!t.length) return fala('', POUCO);
  const faltou = t.filter(x => x.d.segundos === null).sort((a, b) => a.d.metros - b.d.metros);
  return `${cartoes([['Companheiros que caíram perto', t.length], ['Vingados em até 3 s', `${pct(boas.length, t.length)}%`], ['Seu tempo típico para vingar', feitas.length ? n(mediana(feitas.map(x => x.d.segundos)), 1, ' s') : '–', feitas.length ? faixa(-mediana(feitas.map(x => x.d.segundos)), [-2, -3]) : '']])}
    <div class="colunas">${lista('Mortes que você não vingou, da mais próxima para a mais distante', faltou.map(x => linha(r, x, x.d.round, x.d.seg, `${esc(r.nomes[x.d.quem] || '?')} caiu a ${x.d.metros} m`, '')))}</div>${evolucao(r, 'troca')}
    ${explica('Conta os companheiros que morreram a até 25 m, com você ainda vivo. Se outro companheiro vingou antes, a morte não entra. Nem sempre dava para vingar: podia haver uma parede no caminho.')}`;
}

function bolso(r) {
  const c = r.compras, erros = c.filter(x => x.d.erro), tipos = Object.groupBy(c, x => x.d.tipo);
  return `${erros.length ? fala('ruim', `${erros.length} compra${erros.length > 1 ? 's' : ''} para rever em ${c.length} rounds. ${erros.length > 1 ? `Desses rounds, você venceu ${erros.filter(x => x.d.venceu).length}` : `O round dessa compra foi ${erros[0].d.venceu ? 'vencido' : 'perdido'}`}.`)
    : fala('bom', `Nenhuma compra ruim em ${c.length} rounds: você acompanha a economia do time.`)}
    <div class="colunas"><div class="cx"><h3>O que cada compra rendeu</h3>${tabela(['Compra', 'Rounds', 'Vitórias', 'Kills por round'], ['Pistol', 'Eco', 'Forçado', 'Completa'].filter(k => tipos[k]).map(k =>
    [{ html: rotulo(k) }, tipos[k].length, `${pct(tipos[k].filter(x => x.d.venceu).length, tipos[k].length)}%`, n(tipos[k].reduce((s, x) => s + x.d.kills, 0) / tipos[k].length, 2)]))}</div>
    ${lista('Compras para rever', erros.toReversed().map(x => linha(r, x, x.d.round, 0, esc(x.d.texto), x.d.venceu ? 'round vencido' : 'round perdido', x.d.venceu ? 'medio' : 'ruim')))}</div>
    ${explica(`O app aponta: comprar quando o time está em eco, não comprar quando o time está armado, trocar de arma no round bônus (o 3º, depois de vencer os dois primeiros), rifle sem colete e compra sem granada com dinheiro sobrando.${
      r.sel.every(m => m.completa) ? '' : ' O round bônus só é avaliado nas partidas com medidas completas.'}`)}`;
}

function decisoes(r) {
  return `${ideia('Morte de Graça', 'Mortes que uma decisão melhor evitaria.')}${mortes(r)}
    ${ideia('Vingança Rápida', 'Quando um companheiro cai perto de você, quanto tempo você leva para matar o assassino.')}${vinganca(r)}
    ${ideia('Bolso Inteligente', 'Suas compras comparadas com as do time e com o momento da economia.')}${bolso(r)}`;
}

// ---- 4. Granada Perdida

/** "Cegou 0 do outro time e 2 do seu", como vem gravado, em palavras. */
const efeito = texto => {
  const m = texto.match(/^Cegou (\d+) do outro time e (\d+) do seu$/);
  if (!m) return texto;
  const partes = [[+m[1], 'adversário'], [+m[2], 'companheiro']].filter(([q]) => q).map(([q, nome]) => qtd(q, nome));
  return partes.length ? `Cegou ${partes.join(' e ')}` : 'Ninguém ficou cego';
};
const TIPOS = { smoke: 'Smokes', flash: 'Flashes', fogo: 'Molotovs', he: 'HEs' };
function granadas(r) {
  const falta = semDados(r), g = r.granadas;
  if (falta || !g.length) return falta || fala('', POUCO);
  const ruins = g.filter(x => x.d[6]);
  const porTipo = Object.entries(TIPOS).map(([k, nome]) => {
    const l = g.filter(x => x.d[0] === k), motivos = Object.entries(Object.groupBy(l.filter(x => x.d[6]), x => x.d[6]));
    return `<div class="cx"><h3>${nome} · ${l.length}</h3>${motivos.map(([m, q]) => barra(m[0].toUpperCase() + m.slice(1), q.length, l.length)).join('') || nota(l.length ? 'Nenhuma perdida.' : 'Nenhuma jogada.')}</div>`;
  }).join('');
  const vistas = ruins.filter(x => (!estado.tipo || x.d[0] === estado.tipo) && radarDe(r, x) === mapaAtual(r, 'mapaGranada', g));
  return `<div data-balanco><div class="cx"><p>Comparando suas granadas com as dos outros...</p></div></div>
    <h2>${rotulo('Granadas perdidas')}: ${ruins.length} de ${g.length}</h2>${nota('As que não renderam nada ou atrapalharam seu time, por tipo.')}
    <div class="quatro">${porTipo}</div>
    <div class="filtros">${escolherMapa(r, 'mapaGranada', g)}<div class="modos" role="group" aria-label="Granada">${[['', 'Todas'], ...Object.entries(TIPOS)].map(([k, nome]) => `<label><input type="radio" name="tipo" value="${k}"${estado.tipo === k ? ' checked' : ''}> ${nome}</label>`).join('')}</div></div>
    <div class="mapa-duelos"><div class="mapas"><figure><canvas data-granadas width="${TAMANHO}" height="${TAMANHO}"></canvas></figure></div>
      <div>${lista('Perdidas neste mapa', vistas.toReversed().map(x => linha(r, x, x.d[1], x.d[2], `${TIPOS[x.d[0]].slice(0, x.d[0] === 'flash' ? -2 : -1)}: ${esc(x.d[6])}`, x.d[0] === 'he' ? '' : esc(efeito(x.d[7]))))) || nota('Nenhuma granada perdida com esses filtros.')}</div></div>
    ${nota('Manchas: onde as granadas perdidas caíram. Pontos claros: as que renderam.')}${explica('Smoke com brecha é a que deixou um adversário ver alguém do seu time rente à beirada; sem essa prova ela não conta como perdida. Para saber se suas smokes caem no ponto certo, veja Suas granadas, na tela Mapas. Molotov que segurou alguém fora da área conta como boa.')}`;
}

// ---- 5. Cabeça Fria

function cabeca(r) {
  const { alerta, fresca: f, pesada: p, linhas, longas: [resto, fim] } = r.cansaco;
  const aviso = alerta ? fala('ruim', `<b>Hora de pausar.</b> Na última sessão: ${esc(alerta.motivo)}${alerta.quedas.length ? `, com ${esc(alerta.quedas.join('; '))}` : ''}.`) : fala('bom', 'Nenhum sinal de tilt na sua última sessão.');
  const v = (x, casa, u) => n(x, casa, u);
  const comparacao = p.partidas >= 3 ? tabela(['', 'Cabeça fresca', 'Depois de 2 derrotas ou na 3ª partida'], [['Partidas', f.partidas, p.partidas], ['Vitórias', `${pct(f.vitorias, f.partidas)}%`, `${pct(p.vitorias, p.partidas)}%`],
    ['Até o primeiro tiro', v(f.reacao, 2, ' s'), v(p.reacao, 2, ' s')], ['Headshot', v(f.hs, 0, '%'), v(p.hs, 0, '%')], ['Mortes nos primeiros 25 s', v(f.cedo, 0, '%'), v(p.cedo, 0, '%')]])
    : fala('', `Para comparar você descansado e cansado, o app precisa de 3 partidas jogadas depois de 2 derrotas seguidas ou a partir da 3ª da sessão. Por enquanto, há ${p.partidas || 'nenhuma'}.`);
  const longa = resto === null || fim === null ? '' : fala(fim > resto + 10 ? 'ruim' : '', `Partidas de 35 min ou mais: no último terço do jogo, ${fim}% das suas mortes foram nos primeiros 25 s do round. No restante da partida, ${resto}%.`);
  const RES = { 1: 'Vitória', 0: 'Empate', '-1': 'Derrota' };
  return `${ideia('Cabeça Fria', 'Como a sua reação, os seus headshots e as suas mortes no começo do round mudam depois de derrotas ou de muito tempo de jogo.')}${aviso}${comparacao}${longa}
    ${recolhido('partidas-fria', 'Ver partida a partida', tabela(['Data', 'Mapa', 'Na sessão', 'Resultado', 'Duração', 'Primeiro tiro', 'Headshot', 'Mortes cedo'], linhas.toReversed().map(l =>
    [dataHora(l.quando), nomeMapa(l.mapa), `${l.ordem}ª`, RES[l.resultado], `${l.minutos} min`, v(l.reacao, 2, ' s'), v(l.hs, 0, '%'), v(l.cedo, 0, '%')])))}
    ${explica('O alerta exige um motivo (2 derrotas seguidas ou 2 h de jogo) e pelo menos duas quedas fortes contra a sua média; com 3 derrotas seguidas ele aparece de qualquer jeito. Enquanto a sessão for recente, ele também aparece na tela inicial. Uma pausa de 3 h começa outra sessão. A hora é a do arquivo da demo: as baixadas pelo próprio CS2 ficam com a hora do download.')}`;
}

// ---- mapas

// imagem do radar em que o item aparece; nos mapas de dois andares, a do andar dele. Contato tem 11 campos; granada, 8
const radarDe = (r, { partida, d }) => {
  const { mapa, radar } = r.sel[partida], z = d.length > 8 ? d[9][2] : d[5];
  return radar && (radar.corte !== null && z < radar.corte ? `${mapa}_lower` : mapa);
};
const nomeRadar = m => esc(nomeMapa(m.replace('_lower', ''))) + (m.endsWith('_lower') ? ' (andar de baixo)' : '');
const mapasCom = (r, itens) => [...new Set(itens.toReversed().map(x => radarDe(r, x)).filter(Boolean))];
const mapaAtual = (r, chave, itens) => { const m = mapasCom(r, itens); return m.includes(estado[chave]) ? estado[chave] : m[0]; };
const escolherMapa = (r, chave, itens) => { const atual = mapaAtual(r, chave, itens); return `<label class="campo">Mapa <select name="${chave}">${mapasCom(r, itens).map(m => `<option value="${m}"${m === atual ? ' selected' : ''}>${nomeRadar(m)}</option>`).join('')}</select></label>`; };

async function fundo(tela, mapa, forca) {
  const img = await imagemDoMapa(mapa), c = tela.getContext('2d');
  c.globalAlpha = forca; c.drawImage(img, 0, 0, TAMANHO, TAMANHO); c.globalAlpha = 1;
  return c;
}

async function desenharMira(tela, r) {
  const mapa = mapaAtual(r, 'mapaMira', r.contatos);
  if (!mapa) return;
  const { radar } = r.sel.find(m => m.mapa === mapa.replace('_lower', '')), [X, Y] = projetar(radar), c = await fundo(tela, mapa, .7);
  // os piores por cima
  for (const { d } of r.contatos.filter(x => radarDe(r, x) === mapa).sort((a, b) => erroDe(a.d) - erroDe(b.d))) {
    const [x, y, a, b] = [X(d[9][0]), Y(d[9][1]), X(d[10][0]), Y(d[10][1])], erro = erroDe(d);
    c.strokeStyle = c.fillStyle = cor(erro <= 3 ? 'bom' : erro <= 8 ? 'medio' : 'ruim'); c.lineWidth = 2; c.globalAlpha = .55;
    c.beginPath(); c.moveTo(x, y); c.lineTo(a, b); c.stroke(); c.globalAlpha = 1;
    c.beginPath(); c.arc(x, y, 7, 0, 7); c.fill(); c.beginPath(); c.arc(a, b, 5, 0, 7); c.stroke();
  }
}

const CORES = { smoke: '#d6dbe6', flash: '#facc15', fogo: '#ff7a45', he: '#f87171' };
async function desenharGranadas(tela, r) {
  const mapa = mapaAtual(r, 'mapaGranada', r.granadas);
  if (!mapa) return;
  const { radar } = r.sel.find(m => m.mapa === mapa.replace('_lower', '')), [X, Y] = projetar(radar), c = await fundo(tela, mapa, .6), raio = 260 / radar.escala;
  const daqui = r.granadas.filter(x => radarDe(r, x) === mapa && (!estado.tipo || x.d[0] === estado.tipo)).map(x => x.d);
  for (const d of daqui.filter(d => d[6])) {
    const x = X(d[3]), y = Y(d[4]), g = c.createRadialGradient(x, y, 0, x, y, raio);
    g.addColorStop(0, '#ff3b3bb0'); g.addColorStop(.5, '#ff3b3b50'); g.addColorStop(1, '#ff3b3b00');
    c.fillStyle = g; c.beginPath(); c.arc(x, y, raio, 0, 7); c.fill();
  }
  for (const d of daqui.toSorted((a, b) => !!a[6] - !!b[6])) {
    c.globalAlpha = d[6] ? 1 : .45; c.fillStyle = CORES[d[0]]; c.strokeStyle = d[6] ? '#fff' : '#000'; c.lineWidth = 2;
    c.beginPath(); c.arc(X(d[3]), Y(d[4]), d[6] ? 8 : 5, 0, 7); c.fill(); c.stroke();
  }
  c.globalAlpha = 1;
}

// ---- tela

/** Deixa a aba escolhida para quando a tela abrir. */
export const escolherAba = i => { estado.aba = i; };

/** `buscar(escopo)` traz os dados; `abrir(id, round, segundo)` leva ao replay. */
export async function montarRaiox(raiz, buscar, abrir, comparar) {
  const balancos = {};  // comparação das granadas, por conjunto de partidas
  let r = await buscar(estado.escopo), pedido = 0;
  if (estado.escopo && estado.escopo !== 'sessao' && !r.partidas.some(m => m.id === estado.escopo)) estado.escopo = '';
  function desenhar() {
    if (!r.partidas.length) { raiz.innerHTML = fala('', 'O Raio-X aparece quando suas partidas forem lidas e o seu jogador padrão estiver definido (na barra lateral de uma partida).'); return; }
    const faltam = r.sel.filter(m => !m.completa).length;
    if (!estado.escopo) guardarMedidas(r.medidas);  // com filtro, não são os números gerais
    raiz.innerHTML = `${cabecalho('Raio-X', `Onde ${esc(r.nome)} perde duelos, granadas e dinheiro, e o que treinar.`, `<div class="botoes">${r.metas ? premier(r.metas.pontos, true) : ''}
      <label class="campo escopo">Partidas <select name="escopo"><option value="">Todas (${r.partidas.length})</option><option value="sessao"${estado.escopo === 'sessao' ? ' selected' : ''}>Última sessão</option>${r.partidas.map(m =>
      `<option value="${esc(m.id)}"${m.id === estado.escopo ? ' selected' : ''}>${dataHora(m.quando).slice(0, 5)} · ${esc(nomeMapa(m.mapa))} ${m.pontos.join(' x ')}</option>`).join('')}</select></label></div>`)}
      <div class="abas" role="tablist">${ABAS.map(([nome], i) => `<button role="tab" data-secao="${i}" aria-selected="${i === estado.aba}">${nome}</button>`).join('')}</div>
      ${faltam && faltam < r.sel.length && (estado.aba === 1 || estado.aba === 3) ? nota(`${estado.aba === 3 ? 'A comparação usa todas as partidas, e a lista de perdidas, ' : ''}${r.sel.length - faltam} de ${r.sel.length}${estado.aba === 3 ? '' : ' partidas entram aqui'}. As outras foram analisadas antes do Raio-X e a demo já foi apagada.`) : ''}
      <div>${ABAS[estado.aba][1](r)}</div>`;
    const caixa = raiz.querySelector('[data-balanco]'), ids = r.sel.map(m => m.id).join('|');
    if (caixa) (balancos[ids] ??= comparar(ids)).then(b => { caixa.innerHTML = balancoDeGranadas(b, r.sel.length > 1 ? `em ${r.sel.length} partidas` : 'nesta partida'); })
      .catch(erro => { delete balancos[ids]; caixa.innerHTML = `<p class="nota erro">${esc(erro.message)}</p>`; });
    for (const [seletor, pintar] of [['[data-mira]', desenharMira], ['[data-granadas]', desenharGranadas]]) {
      const tela = raiz.querySelector(seletor);
      if (tela) pintar(tela, r).catch(erro => tela.insertAdjacentHTML('beforebegin', `<p class="nota erro">${esc(erro.message)}</p>`));
    }
  }
  raiz.onclick = ev => {
    const b = ev.target.closest('button');
    if (b?.dataset.secao) { 
      estado.aba = +b.dataset.secao; desenhar();
      if (b.dataset.alvo) [...raiz.querySelectorAll('h2')].find(h => h.textContent === b.dataset.alvo)?.scrollIntoView();
    }
    else if (b?.dataset.abrir) abrir(b.dataset.abrir, +b.dataset.roundDe, +b.dataset.segDe);
  };
  raiz.onchange = async ev => {
    if (!(ev.target.name in estado)) return;
    estado[ev.target.name] = ev.target.value;
    if (ev.target.name === 'escopo') {
      const meu = ++pedido;
      try { const novo = await buscar(estado.escopo); if (meu !== pedido) return; r = novo; }
      catch (erro) { raiz.insertAdjacentHTML('afterbegin', `<p class="nota erro">${esc(erro.message)}</p>`); return; }
    }
    desenhar();
  };
  desenhar();
}
