// O que cada sigla e cada número querem dizer: o cartão de explicação, a régua e a tela Glossário saem daqui.
import { el, esc, n } from './util.js';

// chave: [grupo, sigla, nome, o que é, como ler, limites [ruim, bom] ou null, casas, unidade]
// os limites são os mesmos que o app usa para colorir; sem limite conhecido, fica null e o número não ganha selo
export const TERMOS = {
  rating: ['Notas gerais', '', 'Rating', 'Nota geral da sua atuação, juntando kills, mortes, dano e participação nos rounds.', '1,00 é a média dos jogadores. Acima de 1,10 é muito bom. Aqui é uma aproximação do Rating 2.0 do site HLTV, não o número oficial.', [.9,1.1], 2, ''],
  adr: ['Notas gerais', 'ADR', 'Dano por round', 'Do inglês Average Damage per Round: quanto de vida você tira dos adversários, em média, a cada round.', 'Um adversário tem 100 de vida. Fazer 80 é quase uma kill por round, mesmo sem dar o último tiro.', [65,80], 0, ''],
  kast: ['Notas gerais', 'KAST', 'Rounds em que você ajudou', 'Do inglês Kill, Assist, Survived, Traded: porcentagem dos rounds em que você matou, deu assistência, sobreviveu ou teve sua morte vingada.', 'Mostra regularidade. Quem tem KAST baixo passa muitos rounds sem contribuir.', [65,72], 0, '%'],
  kd: ['Notas gerais', 'K/D', 'Kills por morte', 'Do inglês Kill/Death: suas kills divididas pelas suas mortes.', '1,00 quer dizer que você mata uma vez para cada vez que morre.', [.9,1.1], 2, ''],
  hs: ['Notas gerais', 'HS', 'Kills na cabeça', 'Do inglês Headshot: porcentagem das suas kills em que o tiro final foi na cabeça.', 'Mais alto indica mira na altura certa. Quem usa muito AWP costuma ter menos, e isso não é defeito.', null, 0, '%'],
  premier: ['Notas gerais', '', 'Pontuação Premier', 'Os pontos do modo Premier do CS2. Sobem quando você vence e caem quando perde.', 'A cor muda a cada 5.000 pontos. A comparação do Raio-X usa jogadores da faixa seguinte à sua.', null, 0, ''],
  impacto: ['Notas gerais', '', 'Impacto no round', 'Conta própria deste app para cada round: kills, assistências, dano e primeira kill somam; morrer desconta.', 'Barra para cima: você ajudou a ganhar. Para baixo: custou ao time. A morte vingada desconta menos.'],
  kill: ['Duelos', 'K', 'Kill', 'Um adversário que você matou.', ''],
  assist: ['Duelos', 'A', 'Assistência', 'Você tirou bastante vida, ou cegou, um adversário que um companheiro matou.', ''],
  morte: ['Duelos', 'D', 'Morte', 'Do inglês Death: quantas vezes você morreu.', 'No quadro "K / A / D" a ordem é kills, assistências e mortes.'],
  saldo: ['Duelos', '+/-', 'Saldo', 'Kills menos mortes.', 'Positivo: você matou mais do que morreu.'],
  abertura: ['Duelos', '', 'Primeiro duelo do round', 'A primeira kill do round. Também chamada de abertura ou entry.', 'Quem ganha esse duelo deixa o time com um jogador a mais. Perder mais do que ganha pede uma flash antes de aparecer.', null, 0, '%'],
  duelo_arma: ['Duelos', '', 'Duelos vencidos com a arma', 'Suas kills com a arma, divididas pela soma das kills e das mortes com ela na mão.', '50% quer dizer que você mata uma vez para cada vez que morre com ela.', [45,55], 0, '%'],
  troca: ['Duelos', '', 'Troca', 'Matar, em poucos segundos, o adversário que acabou de matar um companheiro. Do inglês trade.', 'Uma morte vingada custa menos ao time. Por isso vale andar perto de alguém.'],
  clutch: ['Duelos', '', 'Clutch', 'Ficar sozinho contra um ou mais adversários no fim do round. "1v2" é você contra dois.', 'Vencer já é difícil: quem está em maior número é o favorito.'],
  multi: ['Duelos', '2K, 3K, 4K', 'Várias kills no round', 'Rounds em que você fez 2, 3 ou 4 kills. Cinco kills, o time inteiro, é um ACE.', ''],
  chance_troca: ['Duelos', '', 'Chance de vingar', 'Um companheiro morreu e você viu o assassino pouco antes ou em até 4 segundos depois.', 'Poucas chances em muitas mortes do time indicam que vocês jogam longe uns dos outros.'],
  peek: ['Duelos', '', 'Peek', 'Aparecer num ângulo para procurar um adversário.', 'Aparecer sem flash, contra quem já espera, é a situação mais difícil.'],
  gratis: ['Decisões', '', 'Morte de graça', 'Morte com um motivo que dava para evitar: granada na mão, recarregando, ou longe de todos, sem ninguém vingar.', 'Quanto menos, melhor. O app não enxerga paredes, então não sabe se você tinha cobertura.', [35,20], 0, '%'],
  vinganca: ['Decisões', '', 'Vingança rápida', 'Quando um companheiro cai a até 25 m de você: com que frequência você mata o assassino em até 3 segundos.', 'Nem sempre é possível: pode haver uma parede no caminho.', null, 0, '%'],
  bolso: ['Decisões', '', 'Economia', 'O dinheiro do time. Comprar junto e guardar junto rende mais que cada um por si.', ''],
  pistol: ['Decisões', '', 'Round de pistola', 'O primeiro round de cada metade, quando todos têm só 800 de dinheiro.', ''],
  eco: ['Decisões', '', 'Eco', 'Round em que o time gasta quase nada, para juntar dinheiro para o próximo.', 'Perder um eco é esperado.'],
  forcado: ['Decisões', '', 'Compra forçada', 'Comprar o que der, mesmo sem dinheiro para o equipamento completo.', ''],
  completa: ['Decisões', '', 'Compra completa', 'Rifle ou AWP, colete e granadas.', 'É onde o seu resultado deveria ser melhor.'],
  bonus: ['Decisões', '', 'Round bônus', 'O terceiro round, depois de vencer os dois primeiros. O time joga com as armas baratas que sobraram.', 'Trocar de arma aqui gasta à toa.'],
  parado_rifle: ['Mira', '', 'Rajada de rifle parado', 'Rajadas de rifle em que o primeiro tiro saiu com você parado, em duelo ou não.', 'O Raio-X mede outra coisa: o primeiro tiro de cada duelo, com qualquer arma. Por isso os dois números não batem.', [55,75], 0, '%'],
  parado: ['Mira', '', 'Tiro parado', 'Duelos em que seu primeiro tiro saiu com você parado, ou quase. Em movimento, a bala não vai para onde você mira.', 'Vale como parado até 34% da velocidade da arma, o ponto em que ela ainda é precisa.', [55,75], 0, '%'],
  strafe: ['Mira', '', 'Counter-strafe', 'Tocar a tecla contrária ao movimento para parar na hora: andando com D, um toque em A.', 'É o jeito mais rápido de ficar preciso. Se as duas teclas ficam apertadas juntas, você só desliza.'],
  mira: ['Mira', '', 'Mira pronta', 'Distância entre a sua mira e a cabeça do adversário 0,2 segundo antes de você vê-lo.', 'Medida em graus: 3° a 15 metros são cerca de 80 cm. Quanto menor, menos você precisa corrigir.', [6,3.5], 1, '°'],
  ajuste: ['Mira', '', 'Ajuste de mira', 'Quanto a mira ainda estava longe do adversário meio segundo antes de você acertá-lo.', 'Em graus; quanto menor, melhor.', null, 1, '°'],
  reacao: ['Mira', '', 'Tempo até o primeiro tiro', 'Do instante em que você vê o adversário até atirar. Inclui levar a mira até ele, não só o reflexo.', 'Quanto menor, melhor.', null, 2, ' s'],
  a_vista: ['Mira', '', 'Acerto com adversário à vista', 'De todas as balas que saíram com um adversário na sua tela, quantas acertaram alguém.', 'Deixa de fora os tiros em smoke, parede e canto vazio. Por isso é sempre maior que o acerto total.', null, 0, '%'],
  acerto: ['Mira', '', 'Acerto total', 'De todas as balas da partida, quantas acertaram um adversário.', 'Inclui tiros para segurar passagem e atravessar smoke. Um número baixo nem sempre é mira ruim.', null, 0, '%'],
  cabeca: ['Mira', '', 'Balas na cabeça', 'Das balas que acertaram, quantas foram na cabeça.', 'É diferente de kills na cabeça, que só olha o tiro final.', null, 0, '%'],
  ate_acertar: ['Mira', '', 'Tempo até acertar', 'Do instante em que você vê o adversário até a primeira bala acertar nele.', 'Quanto menor, melhor. Conta a partir de quando o jogo marca o adversário no radar; outros sites contam de antes e mostram tempos maiores.', null, 2, ' s'],
  spray: ['Mira', '', 'Spray', 'Atirar segurando o botão. A arma sobe e balança num desenho fixo, o recuo, que dá para aprender.', 'De perto, segurar compensa. De longe, solte na 3ª ou 4ª bala e recomece.'],
  inicio: ['Mira', '', 'Primeiras balas', 'Acerto das 3 primeiras balas de cada rajada, só em duelos.', 'Se é baixo, o problema é a mira antes de apertar o botão.', null, 1, '%'],
  recuo: ['Mira', '', 'Controle do recuo', 'Acerto da 4ª à 10ª bala da rajada.', 'Se cai muito em relação às primeiras, o problema é o recuo.', null, 1, '%'],
  util: ['Granadas', '', 'Utilitárias', 'Nome dado às granadas: flash, smoke, molotov e HE.', ''],
  flash: ['Granadas', '', 'Flash', 'Granada que cega quem olha para ela.', 'Conta como cegado quem ficou sem ver por mais de 1 segundo.'],
  smoke: ['Granadas', '', 'Smoke', 'Granada de fumaça que fecha a visão por cerca de 22 segundos.', '"Com brecha" é a que deixou um adversário ver alguém do seu time pela beirada.'],
  molotov: ['Granadas', '', 'Molotov', 'Granada de fogo. A dos CT se chama incendiária. Tira os adversários de um canto ou segura a passagem.', ''],
  he: ['Granadas', 'HE', 'Granada explosiva', 'Do inglês High Explosive: tira até 98 de vida de quem está sem colete.', 'Rende mais em adversários que já estão feridos.'],
  dano_util: ['Granadas', '', 'Dano de granada', 'Vida tirada com HE e fogo, somada na partida.', ''],
  perdida: ['Granadas', '', 'Granada perdida', 'Granada que não cegou, não feriu e não fechou nada, ou que atrapalhou o seu time.', 'Quanto menos, melhor.', [40,25], 0, '%'],
  parado_util: ['Granadas', '', 'Dinheiro parado', 'Preço das granadas que você ainda carregava, em média, cada vez que morreu.', 'Um conjunto completo custa de $1.000 a $1.300. Quanto menos sobrar, melhor.', null, 0, ''],
  sobrou: ['Granadas', '', 'Granadas que sobraram', 'Granadas que você ainda carregava quando morreu.', 'É dinheiro gasto que não virou nada.'],
  tr: ['O jogo', 'TR', 'Terroristas', 'O lado que ataca: precisa plantar a bomba ou eliminar o outro time.', ''],
  ct: ['O jogo', 'CT', 'Contra-terroristas', 'O lado que defende os locais da bomba e desarma a C4 se ela for plantada.', 'A maioria dos mapas favorece um pouco os CT.'],
  bomb: ['O jogo', 'A e B', 'Bomb', 'Os dois locais onde a bomba pode ser plantada.', ''],
  c4: ['O jogo', 'C4', 'Bomba', 'Explode 40 segundos depois de plantada.', ''],
  sessao: ['O jogo', '', 'Sessão', 'Partidas jogadas em seguida. Uma pausa de 3 horas começa outra sessão.', ''],
  tilt: ['O jogo', '', 'Tilt', 'Jogar pior por irritação ou cansaço, em geral depois de derrotas seguidas.', 'O app avisa quando há um motivo e pelo menos duas quedas fortes nos seus números.'],
  demo: ['O jogo', '', 'Demo', 'A gravação da partida feita pelo próprio jogo. É dela que saem todos os números daqui.', ''],
  faixa: ['O jogo', '', 'Faixa de cima', 'Jogadores reais das suas partidas que estão na faixa de 5.000 pontos do Premier logo acima da sua.', 'Não é uma média oficial. Fica mais firme quanto mais partidas o app lê.'],
  porkill: ['Treino', '', 'Tiros por kill', 'Quantas balas você gastou, em média, para cada kill.', 'Quanto menor, melhor. Só compare treinos com a mesma arma.'],
  ritmo: ['Treino', '', 'Kills por minuto', 'A velocidade do treino.', ''],
  flick: ['Treino', '', 'Flick', 'Levar a mira até o alvo num movimento só, rápido.', ''],
  prefire: ['Treino', '', 'Prefire', 'Atirar no canto antes de ver o adversário, porque você sabe que ele costuma estar lá.', ''],
  sens: ['Treino', '', 'Sensibilidade', 'Quanto a mira anda para o mesmo movimento do mouse.', 'Só mude se o mesmo erro se repetir em vários treinos.'],
  dispersao: ['Treino', '', 'Dispersão', 'O desvio natural das balas. O mapa de treino permite desligar.', 'Com ela desligada o acerto sobe: não compare com treinos normais.'],
};

/** Números gerais do jogador, para o cartão e o Glossário; preenchido quando o Início e o Raio-X carregam. */
export const MEUS = {};
/** Ao trocar o jogador padrão. */
export const esquecerNumeros = () => { for (const k of Object.keys(MEUS)) delete MEUS[k]; };
export function guardarPerfil(p) {
  if (p) Object.assign(MEUS, { rating: p.rating, adr: p.adr, kast: p.kast, kd: p.kd, hs: p.hs, abertura: p.aberturas, ajuste: p.angulo, parado_rifle: p.parado });
}
export function guardarMedidas(m) {
  if (m) Object.assign(MEUS, { parado: m.parado.valor, inicio: m.inicio.valor, recuo: m.recuo.valor, mira: m.mira.valor, reacao: m.reacao.valor,
    gratis: m.gratis.valor, vinganca: m.troca.valor, perdida: m.granadas.valor });
}

// como cada rótulo aparece na tela: [termo, por extenso, sigla embaixo]
const ROTULOS = {
  Rating: ['rating'], 'Rating (aprox.)': ['rating'], 'Rating TR': ['rating', 'Rating de TR'], 'Rating CT': ['rating', 'Rating de CT'],
  'K/D': ['kd', 'Kills por morte', 'K/D'], ADR: ['adr', 'Dano por round', 'ADR'], KAST: ['kast', 'Rounds em que ajudou', 'KAST'], 'KAST %': ['kast', 'Rounds em que ajudou (%)'],
  Headshot: ['hs', 'Kills na cabeça', 'HS'], HS: ['hs', 'Na cabeça', 'HS'], 'HS %': ['hs', 'Kills na cabeça (%)'], 'Headshot %': ['hs', 'Kills na cabeça (%)'], 'Na cabeça': ['hs', 'Na cabeça'],
  Premier: ['premier', 'Premier', 'pontos'], 'Dano util.': ['dano_util', 'Dano de granada'], 'Dano de utilitária': ['dano_util'],
  Kills: ['kill', 'Kills'], 'Kills por round': ['kill', 'Kills por round'], 'Assist.': ['assist', 'Assist.'], 'Duelos vencidos': ['duelo_arma', 'Duelos vencidos'], Mortes: ['morte', 'Mortes'],
  '2K': ['multi', '2 kills', '2K'],
  Trocas: ['troca', 'Trocas'], Cegados: ['flash', 'Adversários cegados'],
  Flashes: ['flash', 'Jogou'], Cegou: ['flash', 'Adversários cegados'], 'Seg. cego': ['flash', 'Tempo que cegou adversários', 'segundos'], 'Cegou aliado': ['flash', 'Companheiros cegados'], 'Assist. flash': ['assist', 'Ajudou numa kill'],
  Smokes: ['smoke', 'Jogou'], HEs: ['he', 'Jogou'], 'Dano HE': ['he', 'Dano'], Molotovs: ['molotov', 'Jogou'], 'Dano fogo': ['molotov', 'Dano'], Sobraram: ['sobrou', 'Granadas sem usar'],
  '1º tiro de rifle parado': ['parado_rifle', 'Primeiro tiro de rifle parado'], '1º tiro parado %': ['parado_rifle', 'Primeiro tiro parado (%)'], Parado: ['parado_rifle', 'Parado'], 'Tiro parado': ['parado'],
  'Ajuste de mira (aprox.)': ['ajuste'], 'Distância da mira até a cabeça': ['mira', 'Distância da mira até a cabeça'],
  'Até o primeiro tiro': ['reacao'], 'Primeiro tiro': ['reacao', 'Primeiro tiro'], 'Tempo até o primeiro tiro': ['reacao'],
  'Acerto nas balas 1 a 3': ['inicio', 'Acerto nas balas 1 a 3'], 'Acerto nas balas 4 a 10': ['recuo', 'Acerto nas balas 4 a 10'], 'Kills de headshot': ['hs'],
  'Mortes de graça': ['gratis', 'Mortes de graça'], 'Companheiros vingados em 3 s': ['vinganca', 'Companheiros vingados em 3 s'], 'Granadas perdidas': ['perdida', 'Granadas perdidas'],
  'Tiros/kill': ['porkill'], 'Tiros por kill': ['porkill'], 'Kills/min': ['ritmo'], 'Kills por minuto': ['ritmo'], 'Dispersão': ['dispersao'], Sensibilidade: ['sens'],
  '3K': ['multi', '3 kills', '3K'], '4K': ['multi', '4 kills', '4K'], '5K': ['multi', '5 kills', 'ACE'],
  'mira:a_vista': ['a_vista', 'Com alvo à vista'], 'mira:acerto': ['acerto', 'Todos os tiros'], 'mira:cabeca': ['cabeca', 'Balas na cabeça'], 'mira:ate_acertar': ['ate_acertar', 'Até acertar'],
  'mira:reacao': ['reacao', 'Até atirar'], 'mira:mira': ['mira', 'Mira pronta'], 'mira:parado': ['parado', 'Tiro parado'], 'mira:recuo': ['recuo', 'Recuo'], Ajuste: ['ajuste'],
  'Dano de HE': ['he', 'Dano de HE'], 'Dano de fogo': ['molotov', 'Dano de fogo'], 'Pôde vingar': ['chance_troca', 'Chances'], Tentou: ['chance_troca', 'Tentou'], Vingou: ['troca', 'Vingou'],
  'Podia ser vingado': ['chance_troca', 'Chances'], 'Foi vingado': ['troca', 'Foi vingado'], Disputou: ['abertura', 'Disputou'], 'Morte vingada': ['troca', 'Morte vingada'],
  'Cegou por flash': ['flash', 'Adversários cegados por flash'], 'Aliado por flash': ['flash', 'Companheiros cegados por flash'], 'Tempo por cegado': ['flash', 'Tempo cego por adversário'], 'Flash que virou kill': ['assist', 'Ajudou numa kill'],
  'Dano por HE': ['he', 'Dano por HE'], 'Dano por molotov': ['molotov', 'Dano por molotov'], 'Dinheiro parado': ['parado_util', 'Dinheiro parado'],
  Pistol: ['pistol'], Eco: ['eco'], 'Forçado': ['forcado'], Completa: ['completa'], 'Counter-strafe': ['strafe'], 'Na sessão': ['sessao', 'Na sessão'],
};

export const termo = (chave, texto = TERMOS[chave][2]) => `<button type="button" class="termo" data-termo="${chave}">${texto}</button>`;
/** O rótulo por extenso e clicável; os que não estão no dicionário voltam como vieram. */
export const rotulo = r => { const x = ROTULOS[r]; return x ? termo(x[0], x[1]) : r; };
/** O mesmo, com a sigla embaixo: para cabeçalho de tabela. */
export const rotuloDeColuna = r => rotulo(r) + (ROTULOS[r]?.[2] ? `<small>${ROTULOS[r][2]}</small>` : '');

/** Texto vindo do motor, com a primeira vez de cada termo do jogo clicável. */
export function comTermos(texto) {
  const vistos = new Set();
  return esc(texto).replace(/\b(TR|CT|flash|smoke|molotov|peek|clutch|tilt|spray)\b/g, t => {
    if (vistos.has(t)) return t;
    vistos.add(t);
    return termo(t.toLowerCase(), t);
  });
}

export const valor = (chave, v) => n(v, TERMOS[chave][6] ?? 0, TERMOS[chave][7] ?? '');
export function nota(chave, v) {
  const limites = TERMOS[chave][5];
  if (!limites || v === null || v === undefined) return '';
  const parte = (v - limites[0]) / (limites[1] - limites[0]);  // serve também para "menor é melhor", com os limites invertidos
  return parte >= 1 ? 'bom' : parte < 0 ? 'ruim' : 'medio';
}
const SELOS = { bom: '▲ Bom', medio: '● Razoável', ruim: '▼ A melhorar' };
export const selo = classe => SELOS[classe] ? `<small class="selo-nota ${classe}">${SELOS[classe]}</small>` : '';

/** Onde o número cai entre ruim, razoável e bom. A direita é sempre melhor. */
export function regua(chave, v) {
  const classe = nota(chave, v);
  if (!classe) return '';
  const [ruim, bom] = TERMOS[chave][5], x = Math.min(98, Math.max(2, 37.5 + 25 * (v - ruim) / (bom - ruim)));
  return `<div class="regua" role="img" aria-label="${valor(chave, v)}: ${SELOS[classe].slice(2)}. Limites: ${valor(chave, ruim)} e ${valor(chave, bom)}">
    <div class="faixas"><i></i><i></i><i></i><b style="left:${x}%"></b></div><div class="limites"><span>${valor(chave, ruim)}</span><span>${valor(chave, bom)}</span></div></div>`;
}
/** Número grande com nome, selo, explicação curta e régua. */
export const medida = (chave, v, explica) => `<div class="med"><div class="nome">${termo(chave)}${TERMOS[chave][1] ? ` <span class="sigla">${TERMOS[chave][1]}</span>` : ''}</div>
  <div class="val">${valor(chave, v)} ${selo(nota(chave, v))}</div><p>${explica}</p>${regua(chave, v)}</div>`;

// ---- cartão de explicação

const seuNumero = chave => MEUS[chave] === undefined || MEUS[chave] === null ? ''
  : `<p>Seu número geral: <b class="numero">${valor(chave, MEUS[chave])}</b> ${selo(nota(chave, MEUS[chave]))}</p>${regua(chave, MEUS[chave])}`;
const explicacao = chave => { const [, , , o, como] = TERMOS[chave]; return `<p>${o}</p>${como ? `<p class="suave">${como}</p>` : ''}${seuNumero(chave)}`; };

let dono = null;  // botão que abriu o cartão
function fechar(devolverFoco) {
  if (!dono) return;
  el('cartao-termo').hidden = true;
  dono.setAttribute('aria-expanded', 'false');
  if (devolverFoco) dono.focus();
  dono = null;
}
function abrir(botao) {
  const chave = botao.dataset.termo, cartao = el('cartao-termo'), r = botao.getBoundingClientRect();
  fechar();
  dono = botao;
  botao.setAttribute('aria-expanded', 'true');
  cartao.innerHTML = `<h3>${TERMOS[chave][2]}${TERMOS[chave][1] ? ` <span class="sigla">${TERMOS[chave][1]}</span>` : ''}</h3>${explicacao(chave)}`;
  cartao.hidden = false;
  const { offsetWidth: w, offsetHeight: h } = cartao, cabe = r.bottom + h + 16 < innerHeight;
  cartao.style.left = `${Math.max(12, Math.min(r.left, innerWidth - w - 12))}px`;
  cartao.style.top = `${cabe ? r.bottom + 8 : Math.max(12, r.top - h - 8)}px`;
}
/** Liga o cartão na página toda. */
export function ligarTermos() {
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-termo]');
    if (b) { if (b === dono) fechar(); else abrir(b); } else if (!ev.target.closest('#cartao-termo')) fechar();
  });
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') fechar(true); });
  el('principal').addEventListener('scroll', () => fechar());
}

// ---- tela Glossário

const semAcento = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
export function listaDeTermos(busca = '') {
  const b = semAcento(busca.trim()), achados = Object.entries(TERMOS).filter(([, t]) => semAcento(t.slice(0, 5).join(' ')).includes(b));
  if (!achados.length) return `<div class="cx"><h3>Nada encontrado para "${esc(busca)}"</h3><p>Tente a sigla (KAST) ou uma palavra da explicação (granada).</p></div>`;
  return Object.entries(Object.groupBy(achados, ([, t]) => t[0])).map(([grupo, itens]) => `<h2>${grupo}</h2><div class="glossario">${itens.map(([chave, t]) =>
    `<article class="cx"><h3>${t[1] ? `<span class="sigla">${t[1]}</span> ` : ''}${t[2]}</h3>${explicacao(chave)}</article>`).join('')}</div>`).join('');
}
