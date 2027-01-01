// Desempenho com cada arma (motor/armas.py): a tela Armas, com todas as partidas, e a aba Armas da partida aberta.
import { esc, n, qtd } from './util.js';
import { cabecalho, explica, medidor, recolhido, tabela } from './blocos.js';
import { interno, nomeArma, silhueta } from './armas.js';
import { nota, selo, termo } from './termos.js';

const PRINCIPAIS = ['ak47', 'm4a1_silencer', 'm4a1', 'awp', 'deagle', 'usp_silencer', 'glock', 'galilar', 'famas'];
const MINIMO = 10;       // duelos para dizer se o resultado com a arma é bom ou ruim
const MINIMO_FAIXA = 8;  // o mesmo, numa distância só
const PERTO = ['Perto (até 10 m)', 'Média (10 a 20 m)', 'Longe (mais de 20 m)'], DE = ['de perto, até 10 m', 'a média distância, de 10 a 20 m', 'de longe, a mais de 20 m'];

const TIPO = { rifle: ['ak47', 'm4a1_silencer', 'm4a1', 'galilar', 'famas', 'aug', 'sg556'], precisao: ['awp', 'ssg08', 'scar20', 'g3sg1'],
  pistola: ['deagle', 'usp_silencer', 'glock', 'hkp2000', 'p250', 'fiveseven', 'tec9', 'cz75a', 'elite', 'revolver'], sub: ['mp9', 'mac10', 'mp7', 'mp5sd', 'ump45', 'p90', 'bizon'],
  escopeta: ['nova', 'xm1014', 'mag7', 'sawedoff'], pesada: ['m249', 'negev'] };
const tipoDe = arma => Object.keys(TIPO).find(t => TIPO[t].includes(arma));

// o que muda de uma arma para outra; as demais ficam só com o texto do tipo
const SOBRE = {
  ak47: 'Um tiro na cabeça mata, mesmo com capacete. O recuo é forte: o primeiro tiro vale mais que a rajada.',
  m4a1_silencer: 'Silenciosa e com pouco recuo, mas o pente é pequeno. Um tiro na cabeça não mata quem está de capacete.',
  m4a1: 'Atira mais rápido e tem pente maior que o da M4A1-S, com mais recuo. Um tiro na cabeça não mata quem está de capacete.',
  awp: 'Mata com um tiro do quadril para cima. Se errar, você fica exposto até poder atirar de novo.',
  deagle: 'Um tiro na cabeça mata, mesmo com capacete, menos de muito longe. Precisa de tempo entre um tiro e outro.',
  usp_silencer: 'Muito precisa parada. Um tiro na cabeça mata quem está sem capacete.',
  glock: 'Fraca de longe e contra colete. Rende mais de perto e com o time junto.',
  galilar: 'Rifle barato, de pente grande. É menos precisa que a AK-47, principalmente de longe.',
  famas: 'Rifle barato dos CT, de pente menor. Rende mais em rajadas curtas.',
  revolver: 'O tiro principal demora a sair depois que você aperta o botão. É difícil contra quem aparece de repente.',
};
const USO = {
  rifle: ['Pare antes de atirar: em movimento, a bala não vai para onde você mira.', 'De longe, dê de 1 a 3 tiros, pare e recomece. De perto, segure a rajada e puxe o mouse para baixo.', 'Ande com a mira na altura da cabeça, já no canto onde o adversário pode aparecer.'],
  precisao: ['Escolha um ângulo e espere o adversário entrar na mira.', 'Atirou, saia do lugar, tendo acertado ou não.', 'De perto, troque para a pistola em vez de arriscar o segundo tiro.'],
  pistola: ['Mire na cabeça: no corpo, são precisos vários tiros.', 'Pare para atirar e espere a mira fechar entre um tiro e outro.', 'Evite duelos longos contra rifles. Chegue perto, com smoke, flash ou um companheiro.'],
  sub: ['Procure duelos de perto: de longe ela perde muita força.', 'Ela continua razoavelmente precisa andando. Use isso para chegar no adversário.', 'Contra rifles, espere num canto em vez de disputar de longe.'],
  escopeta: ['Só vale de muito perto. Espere num canto ou numa passagem estreita.', 'Atire no peito, e não na cabeça: os chumbos se espalham.'],
  pesada: ['Segure uma passagem já com a mira nela.', 'Atire parado e agachado: ela precisa disso para ficar precisa.'],
};
// o que fazer quando uma distância dá prejuízo: [perto, média, longe]
const DISTANCIA = {
  rifle: ['Não ande colado na parede do canto: abra o ângulo de mais longe, com a mira pronta. Se o adversário já está perto, segure a rajada.', 'Pare por completo e capriche no primeiro tiro. Se errar três balas, volte para a cobertura.', 'Dê de 1 a 3 tiros e pare. Se ele tiver AWP, não dispute o ângulo: use smoke ou flash.'],
  precisao: ['Recue para um ângulo mais longo ou esteja com a pistola na mão ao passar por cantos.', 'Fique onde só dê para aparecer um adversário por vez e saia depois do tiro.', 'Mire com a luneta antes de o adversário aparecer e não repita o mesmo ângulo depois de errar.'],
  pistola: ['Leve a mira até a cabeça antes de atirar, em vez de apertar o botão sem parar.', 'Espere a mira fechar entre os tiros e troque de posição.', 'Não dispute de longe com a pistola: espere o adversário chegar ou avance com smoke.'],
};
DISTANCIA.sub = [DISTANCIA.rifle[0], 'Chegue mais perto antes de atirar, com flash ou por outro caminho.', 'Não dispute de longe com esta arma: espere num canto.'];
DISTANCIA.escopeta = [DISTANCIA.precisao[1], DISTANCIA.sub[2], DISTANCIA.sub[2]];
DISTANCIA.pesada = DISTANCIA.rifle;

const vencidos = x => x.kills + x.mortes ? 100 * x.kills / (x.kills + x.mortes) : null;
const parte = ([a, b]) => b ? 100 * a / b : null;
const nome = arma => esc(nomeArma(arma));
const comA = arma => `${arma === 'revolver' ? 'o' : arma === 'elite' ? 'as' : 'a'} ${nome(arma)}`;
const icone = arma => interno(arma) ? silhueta(arma, 'icone') : '';  // a R8 não tem desenho

/** O que os números de uma arma pedem: [peso, texto], do mais urgente para o menos. O peso é quantos duelos o erro envolve. */
function correcoes(arma, x) {
  const l = [], tipo = tipoDe(arma);
  x.distancias.forEach(([k, m], i) => {
    if (k + m >= MINIMO_FAIXA && m - k >= 3 && k / (k + m) < .4) l.push([m - k, `Com ${comA(arma)}, ${DE[i]}, você tem ${qtd(k, 'kill')} e ${qtd(m, 'morte')}. ${DISTANCIA[tipo][i]}`]);
  });
  const [p, medidos] = x.parado;
  if (tipo !== 'sub' && tipo !== 'escopeta' && medidos >= MINIMO_FAIXA && p / medidos < .55) l.push([medidos - p, `Com ${comA(arma)}, em ${medidos - p} de ${medidos} duelos seu primeiro tiro saiu em movimento. Toque na tecla oposta para parar e só então atire.`]);
  if ((tipo === 'rifle' || tipo === 'pistola') && x.kills >= MINIMO && x.hs / x.kills < .35) l.push([x.kills / 4, `Só ${x.hs} das suas ${x.kills} kills com ${comA(arma)} foram na cabeça. Deixe a mira mais alta antes de o adversário aparecer.`]);
  return l.sort((a, b) => b[0] - a[0]);
}

const lista = itens => `<ul>${itens.map(i => `<li>${i}</li>`).join('')}</ul>`;
const maos = x => `Você morreu ${x.mortes === 1 ? '1 vez' : `${x.mortes} vezes`} com faca, granada ou C4 na mão. Volte para a arma antes de passar por um lugar onde pode haver adversário.`;

function cartao(arma, x, escolhida) {
  const v = x && vencidos(x), total = x ? x.kills + x.mortes : 0;
  return `<button data-ver-arma="${arma}" aria-pressed="${arma === escolhida}"><span class="entre"><span class="nome">${nome(arma)}</span>${icone(arma)}</span>
    ${total ? `<span class="val">${n(v, 0, '%')} ${total >= MINIMO ? selo(nota('duelo_arma', v)) : ''}</span><small>dos duelos vencidos${total < MINIMO ? ' · ainda são poucos' : ''}</small><small>${qtd(x.kills, 'kill')} · ${qtd(x.mortes, 'morte')}</small>`
    : '<span class="val">–</span><small>sem duelos nas partidas analisadas</small>'}</button>`;
}

function aberta(arma, x, { carreira, treino }) {
  const tipo = tipoDe(arma), meus = x ? correcoes(arma, x).slice(0, 3).map(c => c[1]) : [], total = x ? x.kills + x.mortes : 0;
  const med = (titulo, valor, classe, texto) => `<div class="cx med"><div class="nome">${titulo}</div><div class="val">${valor} ${classe}</div><p>${texto}</p></div>`;
  // a Steam soma as duas M4 numa conta só, e a USP-S com a P2000
  const junta = { m4a1_silencer: ['m4a1', 'M4A1-S e M4A4 juntas'], m4a1: ['m4a1', 'M4A1-S e M4A4 juntas'], usp_silencer: ['hkp2000', 'USP-S e P2000 juntas'], hkp2000: ['hkp2000', 'USP-S e P2000 juntas'] }[arma];
  const c = carreira?.[junta?.[0] ?? arma], tiros = treino?.[arma] ?? 0;
  const falta = !tiros && total >= 20 ? 'Você usa muito esta arma e ainda não gravou treino com ela.' : tiros ? 'dados nos treinos gravados.' : 'Nenhum treino gravado com ela.';
  return `<section class="arma-aberta" aria-label="${nome(arma)}"><h2>${icone(arma)} ${nome(arma)}</h2>
    <div class="cx guia-treino">${SOBRE[arma] ? `<p class="frase">${SOBRE[arma]}</p>` : ''}${meus.length ? `<div class="meus"><h3>O que corrigir, pelos seus números</h3>${lista(meus)}</div>` : total ? `<div class="meus"><p>${total < MINIMO ? `Com só ${qtd(total, 'duelo')}, ainda não dá para dizer o que corrigir.` : nota('duelo_arma', vencidos(x)) === 'ruim' ? 'Você perde mais duelos do que ganha com ela, mas os números não apontam um motivo só. Reveja essas mortes no replay 2D.' : 'Nenhum erro claro com esta arma nas partidas analisadas.'}</p></div>` : ''}${recolhido('uso', 'Como usar esta arma', lista(USO[tipo]), !total)}</div>
    ${x ? `<div class="fila">${med(termo('duelo_arma', 'Duelos vencidos'), n(vencidos(x), 0, '%'), total >= MINIMO ? selo(nota('duelo_arma', vencidos(x))) : '', `${qtd(x.kills, 'kill')} e ${qtd(x.mortes, 'morte')} com ela na mão, em ${qtd(x.partidas, 'partida')}.`)}
      ${med(termo('hs', 'Kills na cabeça'), n(parte([x.hs, x.kills]), 0, '%'), '', `${x.hs} de ${qtd(x.kills, 'kill')}.`)}
      ${med(termo('parado', 'Tiro parado'), n(parte(x.parado), 0, '%'), x.parado[1] >= MINIMO_FAIXA && tipo !== 'sub' && tipo !== 'escopeta' ? selo(nota('parado', parte(x.parado))) : '', x.parado[1] ? `Em ${x.parado[0]} de ${qtd(x.parado[1], 'duelo')}, o primeiro tiro saiu com você parado.` : 'Nenhum duelo medido com ela.')}
      ${med('Treino', n(tiros), '<small>tiros</small>', falta)}</div>
    <div class="cx"><h3>Duelos vencidos em cada distância</h3><p class="nota">De cada 100 duelos, quantos você ganhou. À direita, suas kills e o total de duelos.</p>
      ${x.distancias.map(([k, m], i) => medidor(PERTO[i], k + m ? 100 * k / (k + m) : null, k + m ? `${k} de ${k + m}` : 'nenhum')).join('')}</div>` : ''}
    ${c?.[0] ? `<p class="nota">Na sua carreira inteira (${junta ? `${junta[1]}, ` : ''}todos os modos de jogo, pelos totais da Steam): ${qtd(c[0], 'kill')}${c[2] ? `, e ${n(100 * c[1] / c[2], 0, '%')} dos tiros acertaram` : ''}.</p>` : ''}</section>`;
}

/** Tela Armas. `dados`: rota armas com jogador; `escolhida`: a arma clicada. */
export function arsenal(dados, escolhida) {
  const titulo = cabecalho('Armas', 'Como você se sai com cada arma, em que distância perde e o que corrigir.');
  if (!dados.jogador) return `${titulo}<div class="dica">Primeiro defina seu jogador padrão: abra uma partida, escolha seu nome na barra lateral e clique em "Definir como padrão".</div>`;
  if (!dados.partidas) return `${titulo}<div class="dica">Aparece quando suas partidas forem lidas.</div>`;
  const { sem_arma: semArma, ...armas } = dados.armas, uso = a => armas[a] ? armas[a].kills + armas[a].mortes : 0;
  const maisUsada = [...PRINCIPAIS].sort((a, b) => uso(b) - uso(a))[0], arma = tipoDe(escolhida) ? escolhida : maisUsada;
  const outras = Object.keys(armas).filter(a => !PRINCIPAIS.includes(a) && uso(a)).sort((a, b) => uso(b) - uso(a));
  const urgentes = Object.entries(armas).flatMap(([a, x]) => correcoes(a, x).map(([peso, texto]) => [peso, texto, a])).sort((a, b) => b[0] - a[0]).slice(0, 3);
  const cartoes = l => `<div class="resumo armas-lista">${l.map(a => cartao(a, armas[a], arma)).join('')}</div>`;
  return `${titulo}
    <section class="cx guia-treino"><h2>O que corrigir primeiro</h2>${urgentes.length ? `<ul class="com-botao">${urgentes.map(([, texto, a]) => `<li><span>${texto}</span><button data-ver-arma="${a}">Ver ${nome(a)}</button></li>`).join('')}</ul>`
    : '<p>Nenhum erro claro por enquanto. Com mais partidas, o app consegue apontar onde você perde duelos.</p>'}${semArma?.mortes >= 3 ? `<p>${maos(semArma)}</p>` : ''}</section>
    <h2>Suas principais armas</h2><p class="nota">Em ${qtd(dados.partidas, 'partida')}. Clique numa arma para ver os detalhes e como melhorar com ela.</p>${cartoes(PRINCIPAIS)}
    ${outras.length ? `<details class="mais"${outras.includes(arma) ? ' open' : ''}><summary>Outras armas que você usou (${outras.length})</summary>${cartoes(outras)}</details>` : ''}
    ${aberta(arma, armas[arma], dados)}
    ${explica('A kill conta para a arma que matou. A morte conta para a arma que estava na sua mão quando você morreu, mesmo sem ter atirado. Os duelos vencidos são as kills divididas pela soma das duas. Fogo amigo fica de fora. O tiro parado só é medido nos duelos em que o app conseguiu ler a sua velocidade.')}`;
}

/** Aba Armas da partida. `dela`: {arma: medidas} do jogador nesta partida; `geral`: o mesmo em todas, ou null enquanto não chega. */
export function armasDaPartida(eu, dela, geral, padrao) {
  const { sem_arma: semArma, ...armas } = dela, usadas = Object.entries(armas).filter(([, x]) => x.kills + x.mortes).sort((a, b) => b[1].kills + b[1].mortes - a[1].kills - a[1].mortes);
  const voce = eu.sid === padrao;
  if (!usadas.length) return `<div class="dica">${esc(eu.nome)} não matou nem morreu com arma na mão nesta partida.</div>`;
  const conta = ([a, x]) => `<b>${nome(a)}</b>: ${qtd(x.kills, 'kill')} e ${qtd(x.mortes, 'morte')}`, saldo = ([, x]) => x.kills - x.mortes;
  const melhor = usadas.reduce((a, b) => saldo(b) > saldo(a) ? b : a), pior = usadas.reduce((a, b) => saldo(b) < saldo(a) ? b : a), frases = [];
  if (saldo(melhor) > 0) frases.push(`Onde deu certo: ${conta(melhor)}.`);
  if (saldo(pior) <= -2) {
    const [a, x] = pior, i = x.distancias.reduce((m, d, k) => d[1] - d[0] > x.distancias[m][1] - x.distancias[m][0] ? k : m, 0), [k, m] = x.distancias[i];
    frases.push(`Onde custou caro: ${conta(pior)}.${m - k >= 2 ? ` O pior foi ${DE[i]}: ${qtd(k, 'kill')} e ${qtd(m, 'morte')}. ${DISTANCIA[tipoDe(a)][i]}` : ''}`);
  }
  if (semArma?.mortes) frases.push(maos(semArma));
  const total = a => { const g = geral?.armas[a], q = g ? g.kills + g.mortes : 0; return q >= MINIMO ? { html: `${n(vencidos(g), 0, '%')} <small>em ${q}</small>` } : geral ? { html: '<span class="suave">poucos</span>' } : '...'; };
  return `<h2>${voce ? 'Suas armas' : `Armas de ${esc(eu.nome)}`} nesta partida</h2>
    ${frases.length ? `<div class="cx guia-treino">${lista(frases)}</div>` : ''}
    <div class="cx">${tabela(['Arma', 'Kills', 'Mortes com ela na mão', 'Duelos vencidos', 'Na cabeça', 'Tiro parado', 'Duelos vencidos em todas as partidas'], usadas.map(([a, x]) => [
    { html: `<span class="nome-arma">${icone(a)} ${nome(a)}</span>` }, x.kills, x.mortes, n(vencidos(x), 0, '%'), x.kills ? `${x.hs} de ${x.kills}` : '–', x.parado[1] ? `${x.parado[0]} de ${x.parado[1]}` : '–', total(a)]))}
      <p class="nota">Uma partida só tem poucos duelos por arma: compare com a última coluna, que junta todas, antes de concluir.</p></div>
    ${voce ? `<button data-ver="armas" data-qual="${usadas[0][0]}">Ver ${nome(usadas[0][0])} em todas as partidas</button>` : ''}
    ${explica('A morte conta para a arma que estava na mão na hora, mesmo sem ter atirado. Duelos vencidos: kills divididas por kills mais mortes. Tiro parado: em quantos duelos medidos o primeiro tiro saiu com o jogador parado.')}`;
}
