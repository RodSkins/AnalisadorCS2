// Replay 2D da partida, desenhado em canvas. A tela é montada uma vez; os rounds são trocados dentro dela.
import { montarChao } from './chao.js';
import { cor, esc, ler, lugar, metros, n as decimal, qtd, relogio, svg } from './util.js';
import { doInventario, imagem, interno, nomeArma } from './armas.js';
import * as fx from './efeitos.js';
import { imagemDoMapa, projetar, TAMANHO } from './radar.js';

// posições dos campos de um jogador no quadro (ver motor/replay.py)
const SID = 0, PX = 1, PY = 2, PZ = 3, YAW = 4, LADO = 5, VIDA = 6, COLETE = 7, CAPACETE = 8, KIT = 9, DINHEIRO = 10, ARMA = 11, INV = 12;
const TEMPO_C4 = 40, ZOOM_SEGUINDO = 2.5;
const ESPERA = 1200;                // ms parado no fim do round antes de passar ao próximo
const ANTES = 5, DEPOIS = 2.5;      // segundos mostrados em volta de cada lance
const TROCA = 5;                    // vingar em até 5 s conta como troca (o mesmo de analise.py)
const FIM = { t_killed: 'terroristas eliminados', ct_killed: 'contraterroristas eliminados', bomb_defused: 'C4 desarmada', bomb_exploded: 'C4 explodiu', time_ran_out: 'tempo esgotado' };
const GRANADA = { smoke: 'Smoke', fogo: 'Molotov', flash: 'Flash', he: 'HE' };
const NOME_LADO = { 2: 'TR', 3: 'CT' };
// valem enquanto o app está aberto; `seguindo` é de uma partida só
const preferencias = { vel: '1', nomes: 'auto', tam: '13', andar: 'auto', trajetos: true, rastro: true, tiro: true, sinal: true, lenta: false, emendar: false };
export const definirVelocidade = v => { preferencias.vel = String(v); };
let seguido = null;

// parte da imagem que tem mapa de verdade: [x, y, largura, altura]
function areaUtil(img) {
  const N = 256, k = TAMANHO / N, o = document.createElement('canvas');
  o.width = o.height = N;
  const g = o.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0, N, N);
  const d = g.getImageData(0, 0, N, N).data;
  let x0 = N, x1 = 0, y0 = N, y1 = 0;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (d[(y * N + x) * 4 + 3] > 20) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  return x1 > x0 ? [x0 * k - 12, y0 * k - 12, (x1 - x0) * k + 28, (y1 - y0) * k + 28] : [0, 0, TAMANHO, TAMANHO];
}

const ALVO = svg('<circle cx="12" cy="12" r="6"/><path d="M12 2v6M12 16v6M2 12h6M16 12h6"/>'), XIS = svg('<path d="M6 6l12 12M18 6L6 18"/>');
const TOCAR = svg('<path d="M7 4v16l13-8z"/>', 'cheio') + '<span class="tx"> Tocar</span>', PAUSAR = svg('<path d="M6 4h4v16H6zM14 4h4v16h-4z"/>', 'cheio') + '<span class="tx"> Pausar</span>';
const CAVEIRA = svg('<path fill-rule="evenodd" d="M12 2a9 9 0 0 0-9 9c0 3.1 1.5 5.3 4 6.7V21h10v-3.3c2.5-1.4 4-3.6 4-6.7a9 9 0 0 0-9-9zM8.4 9.4a2.1 2.1 0 1 1 0 4.2 2.1 2.1 0 0 1 0-4.2zM15.6 9.4a2.1 2.1 0 1 1 0 4.2 2.1 2.1 0 0 1 0-4.2z"/>', 'cheio');
const CEGO = svg('<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6zM4 20 20 4"/>');
const MARCACAO = `<div class="rp" data-e="rp">
  <div class="rounds" data-e="rounds" role="group" aria-label="Rounds"></div>
  <div class="palco"><section class="time" data-e="meuTime" aria-label="Seu time"></section>
    <div class="meio" data-e="meio"><canvas data-e="tela" role="img" aria-label="Mapa do round. A lista do round traz os mesmos acontecimentos em texto."></canvas>
      <div class="camera" role="group" aria-label="Câmera"><button data-e="mais" title="Aproximar" aria-label="Aproximar">+</button><button data-e="menos" title="Afastar" aria-label="Afastar">−</button><button data-e="todo" title="Ver o mapa todo" aria-label="Ver o mapa todo"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg></button></div>
      <div class="placa" data-e="placa"></div><div class="feed" data-e="feed"></div>
      <p class="falha" data-e="falha" role="alert" hidden></p>
      <button class="seguindo" data-e="seguindo" hidden></button></div>
    <section class="time" data-e="timeDele" aria-label="Adversários"></section>
    <section class="explica" data-e="explica" aria-live="polite" hidden></section>
    <aside class="gaveta" data-e="gaveta" aria-label="Lista do round" hidden><header><h3>Lista do round</h3><button data-e="fecharLista">Fechar</button></header><ol data-e="lista"></ol></aside></div>
  <section class="linha" aria-label="Linha do tempo">
    <div class="faixa" data-e="kills"></div>
    <div class="trilha"><div class="marcas" data-e="marcas"></div><input data-e="tempo" type="range" min="0" step="0.05" aria-label="Tempo do round"></div>
    </section>
  <div class="ctrl"><button class="principal tocar" data-e="tocar"></button>
    <button data-e="ant" class="so-ic" title="Seu lance anterior (tecla P)" aria-label="Seu lance anterior"><svg class="ic cheio" viewBox="0 0 24 24" aria-hidden="true"><path d="M19 5v14L9 12zM5 5h2v14H5z"/></svg></button><button data-e="prox" title="Seu próximo lance (tecla N)"><span class="tx">Seu próximo lance </span><svg class="ic cheio" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5v14l10-7zM17 5h2v14h-2z"/></svg></button>
    <button data-e="soMeus" aria-pressed="false" title="Toca só os segundos em volta das suas kills e mortes, na partida toda"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7"/><path d="M12 2v6M12 16v6M2 12h6M16 12h6"/></svg><span class="tx"> Só os meus lances</span></button>
    <select data-e="vel" aria-label="Velocidade" title="Velocidade"><option value="0.5">0,5x</option><option value="1">1x</option><option value="2">2x</option><option value="4">4x</option></select>
    <div class="fim"><button data-e="eu" aria-pressed="false" title="Seguir você (tecla F)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.5 3.5-7 8-7s8 2.5 8 7"/></svg><span class="tx"> Seguir você</span></button><button data-e="bLista" aria-expanded="false" title="Lista do round"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/></svg><span class="tx"> Lista do round</span></button><button data-e="bExibir" aria-expanded="false" title="Exibir"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></svg><span class="tx"> Exibir</span></button><button data-e="cheia" title="Tela cheia"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg><span class="tx"> Tela cheia</span></button>
      <div class="menuzinho" data-e="exibir" hidden>
        <label>Nomes no mapa <select data-e="nomes"><option value="auto">automático</option><option value="todos">todos</option><option value="time">só do seu time</option><option value="nenhum">nenhum</option></select></label>
        <label data-e="campoAndar" title="Automático: o andar de quem você segue ou, sem seguir ninguém, o seu">Andar <select data-e="andar"><option value="auto">automático</option><option value="cima">de cima</option><option value="baixo">de baixo</option></select></label>
        <label>Tamanho dos nomes <input data-e="tam" type="range" min="11" max="22" step="1"></label>
        <label><input type="checkbox" data-e="trajetos"> Trajeto das granadas</label>
        <label><input type="checkbox" data-e="rastro"> Por onde você andou nos últimos 6 s</label>
        <label><input type="checkbox" data-e="tiro"> Linha de quem matou até quem morreu</label>
        <label data-e="campoSinal"><input type="checkbox" data-e="sinal"> Seta ▼ em quem está embaixo de outro lugar</label>
        <label><input type="checkbox" data-e="lenta"> Câmera lenta nos seus lances</label>
        <label><input type="checkbox" data-e="emendar"> Tocar os rounds em seguida</label>
        <p class="suave" data-e="semCegos" hidden>Esta partida não mostra quem ficou cego por flash: ela foi analisada antes de o aplicativo guardar isso.</p>
        <button data-e="bTeclas">Atalhos do teclado</button></div></div></div>
  <div class="balao" data-e="balao" role="tooltip" hidden></div>
  <dialog data-e="dTeclas" aria-labelledby="t-teclas"><h2 id="t-teclas">Atalhos do teclado</h2><dl>
  <dt><kbd>Espaço</kbd></dt><dd>tocar ou pausar</dd><dt><kbd>←</kbd> <kbd>→</kbd></dt><dd>voltar ou avançar 3 segundos</dd><dt><kbd>P</kbd> <kbd>N</kbd></dt><dd>seu lance anterior ou próximo</dd><dt><kbd>F</kbd></dt><dd>seguir você, ou soltar a câmera</dd><dt><kbd>M</kbd></dt><dd>ver o mapa todo</dd><dt><kbd>Esc</kbd></dt><dd>fechar o que estiver aberto</dd></dl>
  <form method="dialog"><button class="principal">Fechar</button></form></dialog></div>`;

/** Monta o replay em `raiz` e devolve a função que o encerra. `buscarRound(n)` traz os dados de um round; `aoMudar(n)` avisa a troca;
    `emUso()` diz se a tela ainda é a do replay: o mapa e o round demoram a chegar. */
export async function montarReplay(raiz, { p, eu, round: primeiroRound, buscarRound, aoMudar, emUso, comecar = 0 }) {
  const guardados = new Map();
  if (seguido?.p !== p) seguido = null;  // não segura a partida anterior na memória
  // mapa de dois andares: sem a imagem do de baixo, o replay segue só com o de cima
  const [mapa, mapaBaixo, , chao] = await Promise.all([imagemDoMapa(p.mapa), p.radar.corte === null ? null : imagemDoMapa(`${p.mapa}_lower`).catch(() => null), buscar(primeiroRound),
    ler('chao', { mapa: p.mapa }).then(d => montarChao(d, p.radar.corte)).catch(() => null)]);  // sem ele, só falta a marca
  if (!emUso()) return () => {};
  raiz.innerHTML = MARCACAO;
  const e = Object.fromEntries([...raiz.querySelectorAll('[data-e]')].map(x => [x.dataset.e, x]));
  const tela = e.tela, c = tela.getContext('2d'), area = areaUtil(mapa);
  const [X, Y] = projetar(p.radar), { escala, corte } = p.radar;
  const tempoRound = p.jogadores.length <= 4 ? 90 : 115;  // o Braço Direito (2v2) tem rounds de 1:30
  const jogador = Object.fromEntries(p.jogadores.map(x => [x.sid, x]));
  const nome = sid => jogador[sid]?.nome ?? 'Mapa', quem = sid => sid === eu.sid ? 'Você' : nome(sid);
  const meu = m => m.de === eu.sid || m.em === eu.sid;
  // número de cada um: o mesmo no cartão e no mapa; você é o 1
  const times = [eu.time, 1 - eu.time].map(t => p.jogadores.filter(x => x.time === t).sort((a, b) => (b.sid === eu.sid) - (a.sid === eu.sid) || a.nome.localeCompare(b.nome)));
  const numero = Object.fromEntries(times.flatMap(l => l.map((x, i) => [x.sid, i + 1])));
  const doMeuTime = sid => jogador[sid]?.time === eu.time;
  const cores = { 2: cor('mapa-tr'), 3: cor('mapa-ct') }, corDe = lado => cores[lado] || '#ffffff';
  const chave = m => m.round * 1e4 + m.seg;
  const lances = p.mortes.filter(meu).sort((a, b) => chave(a) - chave(b));

  let round = primeiroRound, D, duracao, porSid, primeiro, mortes, tirosDe, cegosDe, plantada, decidido, corDoNome, antes;
  let T = 0, tocando = false, ultimo = 0, pedido = 0, espera = 0, refazer = 0, soMeus = false, vivo = true;
  let vez = 0, carregando = false;  // troca de round em andamento
  let zoom = 1, cx, cy, K = 1, meioY = 0, arrasto = null, arrastou = false, seguindo = seguido?.sid ?? null, apontado = null;
  let vezLance = 0;
  let aberto = null;      // a kill explicada no quadro
  let parar = null;       // instante em que "ver os 5 s antes" volta a parar

  // ---- um round

  // guarda os últimos rounds; uma partida inteira aberta pesaria muito na memória
  function buscar(r) {
    let dados = guardados.get(r);
    guardados.delete(r);
    dados ??= buscarRound(r).catch(erro => { guardados.delete(r); throw erro; });
    guardados.set(r, dados);
    if (guardados.size > 5) guardados.delete(guardados.keys().next().value);
    return dados;
  }
  /** Troca de round. Devolve false se falhou ou se outra troca foi pedida no meio. */
  async function carregar(r, seg = 0) {
    const minha = ++vez;
    clearTimeout(espera); carregando = true; e.falha.hidden = true;
    let dados;
    try { dados = await buscar(r); } catch (erro) {
      if (minha === vez && vivo) { carregando = false; if (soMeus) alternarMeus(false); tocar(false); e.falha.hidden = false; e.falha.textContent = `Não consegui abrir o round ${r + 1}: ${erro.message}`; }
      return false;
    }
    if (minha !== vez || !vivo) return false;
    carregando = false; aoMudar(r);
    round = r; D = dados; duracao = (D.quadros.length - 1) * D.passo; decidido = D.decidido; plantada = D.bomba.plantada;
    porSid = D.quadros.map(q => new Map(q.map(j => [j[SID], j]))); primeiro = {}; tirosDe = {}; cegosDe = {};
    for (const q of D.quadros) for (const j of q) primeiro[j[SID]] ??= j;
    for (const [t, sid] of D.disparos) (tirosDe[sid] ??= []).push(t);
    for (const [t, sid, dura] of D.cegos || []) (cegosDe[sid] ??= []).push([t, dura]);
    e.semCegos.hidden = !!D.cegos;
    mortes = p.mortes.filter(m => m.round === r && m.seg <= D.fim).sort((a, b) => a.seg - b.seg);
    corDoNome = Object.fromEntries(p.jogadores.map(x => [x.nome, corDe(primeiro[x.sid]?.[LADO])]));
    antes = Object.fromEntries(p.jogadores.map(x => [x.sid, x.por_round.slice(0, r).reduce((s, y) => [s[0] + y.k, s[1] + y.a, s[2] + y.d], [0, 0, 0])]));
    if (seguindo && !primeiro[seguindo]) seguir(null);
    T = Math.min(seg, duracao); aberto = null; parar = null; ultimo = 0;
    e.tempo.max = duracao;
    for (const b of e.rounds.children) b.setAttribute('aria-pressed', +b.dataset.rd === r);
    montarTimes(); montarLinha(); montarLista(); agendar();
    for (const n of new Set(D.inventarios.flat())) fx.silhueta(doInventario(n));
    clearTimeout(refazer); refazer = setTimeout(agendar, 300);  // silhuetas que chegaram depois do primeiro desenho
    if (r + 1 < p.inicios.length) buscar(r + 1).catch(() => {});  // o próximo já fica pronto
    return true;
  }

  /** Desiste da troca de round que ainda não chegou: o que foi pedido depois vale neste. */
  function ficarNoRound() { if (carregando) { vez++; carregando = false; } }

  function montarRounds() {
    e.rounds.innerHTML = eu.por_round.map((r, i) => {
      const lado = ladoNo(i), virou = i && lado !== ladoNo(i - 1), fez = [r.k && `${r.k}k`, r.d && '×'].filter(Boolean).join(' ');
      const semFim = !p.vencedores[i], texto = `Round ${i + 1}${lado ? `, de ${NOME_LADO[lado]}` : ''}: ${semFim ? 'sem resultado na demo' : r.venceu ? 'vencido' : 'perdido'}. Você fez ${qtd(r.k, 'kill')} e ${r.d ? 'morreu' : 'sobreviveu'}.`;
      return `<button data-rd="${i}" data-dica="${texto}" aria-label="${texto}" class="${virou ? 'virou' : ''}" style="--c:var(--${semFim ? 'borda' : r.venceu ? 'bom' : 'ruim'})">${i + 1}<small>${fez || '·'}</small></button>`;
    }).join('');
  }
  // quem venceu diz de que lado o jogador estava, sem precisar abrir o round
  // (sem resultado na demo, vale o lado do round anterior)
  const ladoNo = i => !p.vencedores[i] ? i ? ladoNo(i - 1) : null : eu.por_round[i].venceu ? p.vencedores[i] : 5 - p.vencedores[i];

  // ---- relógio do jogo: 1:55 até a C4 ser plantada, depois os 40 s dela

  function hora(t) {
    const comC4 = !!plantada && plantada[0] <= decidido && t >= plantada[0], u = Math.min(t, decidido);
    return { comC4, resta: Math.max(0, comC4 ? TEMPO_C4 - (u - plantada[0]) : tempoRound - u) };
  }
  const horaEm = t => relogio(Math.ceil(hora(t).resta));

  // ---- explicação de uma kill

  const quadroEm = t => Math.max(0, Math.min(D.quadros.length - 1, Math.floor(t / D.passo + 1e-6)));
  /** O jogador no último quadro antes do instante, ainda vivo. */
  function estadoAntes(sid, seg) { for (let i = quadroEm(seg), k = 0; i >= 0 && k < 6; i--, k++) { const j = porSid[i].get(sid); if (j && i * D.passo < seg) return j; } return null; }
  function fatos(m) {
    // morte sem autor (queda, C4) também vem marcada como de inimigo
    const l = [], sozinho = !m.de || m.de === m.em, inimigo = m.inimigo && !sozinho, vitima = estadoAntes(m.em, m.seg), autor = sozinho ? null : estadoAntes(m.de, m.seg), i = mortes.indexOf(m);
    if (!inimigo && !sozinho) l.push('Fogo amigo');
    if (i === 0 && inimigo) l.push('Primeira kill do round');
    if (inimigo && m.de === eu.sid) { const q = mortes.slice(0, i + 1).filter(x => x.inimigo && x.de === eu.sid).length; if (q > 1) l.push(`Sua ${q}ª kill no round`); }
    if (vitima) {
      l.push(`${m.em === eu.sid ? 'Você tinha' : `${nome(m.em)} tinha`} ${vitima[VIDA]} de vida`);
      const naMao = doInventario(vitima[ARMA]), estava = m.em === eu.sid ? 'Você estava' : `${nome(m.em)} estava`;
      if (['smoke', 'flash', 'he', 'molotov', 'incendiary', 'decoy'].includes(naMao)) l.push(`${estava} com uma granada na mão`); else if (naMao === 'knife') l.push(`${estava} com a faca na mão`); else if (naMao === 'c4') l.push(`${estava} com a C4 na mão`);
    }
    if (autor && autor[VIDA] < 100) l.push(`${m.de === eu.sid ? 'Você estava' : `${nome(m.de)} estava`} com ${autor[VIDA]} de vida`);
    // companheiro vivo mais perto de quem morreu
    const perto = vitima && m.pem[0] !== null && D.quadros[quadroEm(m.seg)].filter(j => j[SID] !== m.em && j[LADO] === vitima[LADO]).map(j => [metros([j[PX], j[PY], j[PZ]], m.pem), j[SID]]).sort((a, b) => a[0] - b[0])[0];
    if (vitima && m.pem[0] !== null) l.push(perto ? m.em === eu.sid ? `Seu companheiro mais próximo: ${nome(perto[1])}, a ${Math.round(perto[0])} m` : `${nome(m.em)} estava a ${Math.round(perto[0])} m do companheiro mais próximo${perto[1] === eu.sid ? ', você' : ''}` : m.em === eu.sid ? 'Você era o último vivo do time' : `${nome(m.em)} era o último vivo do time`);
    if (!inimigo) return l;
    const troca = mortes.find(x => x.em === m.de && x.seg >= m.seg && x.seg - m.seg <= TROCA && jogador[x.de]?.time === jogador[m.em]?.time);
    l.push(troca ? `${troca.de === eu.sid ? 'Você vingou' : `${nome(troca.de)} vingou`} essa morte em ${decimal(troca.seg - m.seg, 1)} s` : 'Ninguém vingou essa morte em 5 s');
    return l;
  }
  function explicar(m) {
    const longe = m.de === m.em ? null : metros(m.pde, m.pem), onde = [m.de && m.de !== m.em && m.lde && `${quem(m.de)}: ${lugar(m.lde, p.mapa)}`, m.lem && `${m.em === eu.sid ? 'você' : nome(m.em)}: ${lugar(m.lem, p.mapa)}`].filter(Boolean).join(', ');
    const titulo = frase(m), k = lances.indexOf(m);
    return `<h3 class="${m.em === eu.sid ? 'ruim' : m.de === eu.sid && m.inimigo ? 'bom' : ''}">${esc(titulo)}</h3>${soMeus ? '' : '<button class="fechar" data-fechar aria-label="Fechar explicação">✕</button>'}
      <p>${horaEm(m.seg)} · ${esc(nomeArma(m.arma))}${m.hs ? ', na cabeça' : ''}${longe === null ? '' : ` · ${Math.round(longe)} m`}${onde ? ` · ${esc(onde)}` : ''}</p>
      <ul>${fatos(m).map(t => `<li>${esc(t)}</li>`).join('')}</ul>
      ${soMeus ? '' : `<div class="botoes"><button class="principal" data-antes>Ver os 5 segundos antes</button>${k >= 0 && k < lances.length - 1 ? '<button data-prox>Seu próximo lance</button>' : ''}</div>`}`;
  }
  /** Vai ao instante da kill, parado, com a explicação aberta. */
  async function irPara(m) {
    if (soMeus) alternarMeus(false);
    tocar(false);
    if (m.round === round) ficarNoRound(); else if (!await carregar(m.round)) return;
    T = Math.min(m.seg + .05, duracao); aberto = m; parar = null;
    // sem seguir ninguém, a câmera enquadra os dois
    if (!seguindo && m.pem[0] !== null) {
      const de = m.pde[0] === null ? m.pem : m.pde, a = [X(de[0]), Y(de[1])], b = [X(m.pem[0]), Y(m.pem[1])];
      const larg = Math.max(200, Math.abs(a[0] - b[0]) + 130, Math.abs(a[1] - b[1]) * 1.6 + 200);
      cx = (a[0] + b[0]) / 2; zoom = Math.max(1, Math.min(4, area[2] / larg)); cy = (a[1] + b[1]) / 2 + 40 / zoom;
    }
    agendar();
  }
  /** Parado num lance, o vizinho dele; senão, o que vem antes ou depois do instante atual. */
  function indiceDoLance(sentido) {
    const aqui = lances.indexOf(aberto), agora = round * 1e4 + T;
    return aqui >= 0 ? aqui + sentido : sentido > 0 ? lances.findIndex(x => chave(x) > agora) : lances.findLastIndex(x => chave(x) < agora - .1);
  }
  async function lance(sentido) {
    const minha = ++vezLance;
    for (let i = indiceDoLance(sentido); lances[i]; i += sentido) {
      const m = lances[i];
      let dados;
      try { dados = await buscar(m.round); } catch { irPara(m); return; }  // irPara mostra o erro
      if (minha !== vezLance || !vivo) return;
      if (m.seg <= dados.fim) { irPara(m); return; }  // kill depois do fim do round não está no replay
    }
  }

  // ---- só os meus lances: trechos em volta de cada um, juntando os que se encostam

  const trechos = [];
  let trechoAtual = 0;
  for (const m of lances) {
    const de = Math.max(0, m.seg - ANTES), ate = m.seg + DEPOIS, u = trechos.at(-1);
    if (u && u.round === m.round && de <= u.ate) u.ate = ate; else trechos.push({ round: m.round, de, ate });
  }
  function alternarMeus(sim) {
    soMeus = sim; e.soMeus.setAttribute('aria-pressed', sim);
    if (!sim) { agendar(); return; }
    aberto = null; parar = null;
    const t = trechos.find(x => x.round > round || (x.round === round && x.ate > T)) || trechos[0];
    if (!t) { soMeus = false; e.soMeus.setAttribute('aria-pressed', false); return; }
    trechoAtual = trechos.indexOf(t);
    if (t.round !== round) carregar(t.round, t.de);
    else { ficarNoRound(); if (T < t.de || T > t.ate) T = Math.min(t.de, duracao); }
    if (!seguindo) seguir(eu.sid);
    tocar(true);
  }
  /** Fim do trecho: passa ao seguinte ou encerra. */
  function pularTrecho() {
    if (T < Math.min(trechos[trechoAtual].ate, duracao)) return;
    // o trecho de uma kill depois do fim do round não está no replay
    do trechoAtual++; while (trechos[trechoAtual]?.round === round && trechos[trechoAtual].de >= duracao);
    const s = trechos[trechoAtual];
    if (!s) { alternarMeus(false); tocar(false); return; }
    if (s.round !== round) carregar(s.round, s.de); else T = s.de;
  }

  /** Quanto falta da flash que cegou o jogador, de 1 a 0; com duas juntas, vale a que acaba por último. */
  function cegueira(sid) {
    let fim = T, falta = 0;
    for (const [t, dura] of cegosDe[sid] || []) if (T >= t && t + dura > fim) { fim = t + dura; falta = (fim - T) / dura; }
    return falta;
  }

  // ---- times

  const partes = {};
  function montarTimes() {
    timesEm = '';
    const montarUm = (alvo, lista, titulo) => {
      const lado = primeiro[lista.find(x => primeiro[x.sid])?.sid]?.[LADO];
      alvo.style.setProperty('--lado', `var(--${lado === 3 ? 'ct' : 'tr'})`);
      alvo.innerHTML = `<h2>${titulo}<small>${NOME_LADO[lado] ? `de ${NOME_LADO[lado]}` : ''}</small></h2>${lista.filter(x => primeiro[x.sid]).map(x => `<button class="jog ${x.sid === eu.sid ? 'eu' : ''}" data-sid="${x.sid}" aria-pressed="false">
        <span class="l1"><span class="nu">${numero[x.sid]}</span><span class="no" title="${esc(x.nome)}">${esc(x.nome)}</span><span class="ce" title="Cego por uma flash" hidden>${CEGO}</span><span class="cv" title="Kills neste round"></span><span class="vi"></span></span><span class="hp"><i></i></span><span class="l2"><span class="it"></span><span class="kda" title="Kills / assistências / mortes na partida"></span><span class="di" title="Dinheiro"></span></span></button>`).join('')}`;
      for (const b of alvo.querySelectorAll('.jog')) partes[b.dataset.sid] = { b, no: b.querySelector('.no'), vi: b.querySelector('.vi'), ce: b.querySelector('.ce'), cv: b.querySelector('.cv'), hp: b.querySelector('.hp i'), it: b.querySelector('.it'), di: b.querySelector('.di'), kda: b.querySelector('.kda'), visto: '' };
    };
    montarUm(e.meuTime, times[0], 'Seu time'); montarUm(e.timeDele, times[1], 'Adversários');
  }
  /** Nome que não cabe ao lado das caveirinhas: fica uma só, com o número. */
  function caber(x) { x.cv.classList.remove('curto'); if (x.no.scrollWidth > x.no.clientWidth) x.cv.classList.add('curto'); }
  let timesEm = '';
  function atualizarTimes(i) {
    const feitas = mortes.filter(m => m.seg <= T), cegos = Object.keys(cegosDe).filter(cegueira), agora = `${i}|${feitas.length}|${seguindo}|${cegos}`;
    if (agora === timesEm) return;  // os dados mudam 4 vezes por segundo; o desenho, 60
    timesEm = agora;
    for (const sid of Object.keys(primeiro)) {
      const x = partes[sid], j = porSid[i].get(sid), vida = j ? j[VIDA] : 0;
      if (!x) continue;
      const kda = [m => m.de === sid, m => m.assist === sid, m => m.em === sid].map((f, k) => antes[sid][k] + feitas.filter(f).length).join('/');
      const kills = feitas.filter(m => m.inimigo && m.de === sid).length, cego = !!j && cegos.includes(sid);
      const visto = [vida, j?.[ARMA], j?.[INV], j?.[COLETE] > 0, j?.[CAPACETE], j?.[KIT], j?.[DINHEIRO], kda, kills, cego, sid === seguindo].join('|');
      if (visto === x.visto) continue;   // só mexe na página quando algo mudou, e o botão nunca é refeito
      x.visto = visto;
      x.b.classList.toggle('morto', !j); x.b.setAttribute('aria-pressed', sid === seguindo);
      x.b.setAttribute('aria-label', `Seguir ${nome(sid)}, ${j ? `${vida} de vida` : 'morto'}${cego ? ', cego por flash' : ''}${kills ? `, ${qtd(kills, 'kill')} no round` : ''}`);
      x.b.classList.toggle('cego', cego); x.ce.hidden = !cego; x.cv.innerHTML = CAVEIRA.repeat(kills) + (kills > 1 ? `<b>${kills}</b>` : '');
      x.vi.textContent = j ? vida : '×'; x.hp.style.width = `${vida}%`; x.hp.className = vida > 50 ? '' : vida > 20 ? 'medio' : 'ruim';
      caber(x);
      x.di.textContent = j ? `$${j[DINHEIRO]}` : ''; x.kda.textContent = kda;
      if (!j) { x.it.textContent = 'morto'; continue; }
      const armas = D.inventarios[j[INV]].filter(n => doInventario(n) !== 'knife' && n !== j[ARMA]);
      x.it.innerHTML = [imagem(doInventario(j[ARMA]), j[ARMA], 'na-mao'), ...armas.map(n => imagem(doInventario(n), n)), j[CAPACETE] ? imagem('vesthelm', 'vesthelm') : j[COLETE] > 0 ? imagem('vest', 'vest') : '', j[KIT] ? imagem('defuse', 'defuse') : ''].join('');
    }
  }

  // ---- linha do tempo e lista

  const frase = m => !m.de ? `${quem(m.em)} morreu para o mapa` : m.de === m.em ? `${quem(m.em)} morreu por conta própria`
    : m.em === eu.sid ? `Você morreu para ${nome(m.de)}` : `${quem(m.de)} matou ${nome(m.em)}`;
  function montarLinha() {
    const pos = t => 100 * Math.min(t, duracao) / (duracao || 1);
    const faixa = (lista, rotulo) => `<span class="rotulo">${rotulo}</span>${lista.map(m => { const t = esc(`${horaEm(m.seg)} · ${frase(m)} com ${nomeArma(m.arma)}`); return `<button class="ev ${meu(m) ? 'meu' : ''}" data-ev="${mortes.indexOf(m)}" data-seg="${m.seg}" style="left:${pos(m.seg)}%;--lado:${corDe(primeiro[m.de]?.[LADO])}" data-dica="${t}" aria-label="${t}">${m.de === eu.sid ? ALVO : m.em === eu.sid ? XIS : ''}</button>`; }).join('')}`;
    // as outras kills do adversário ficam só na lista do round
    e.kills.innerHTML = faixa(mortes.filter(m => (m.inimigo && doMeuTime(m.de)) || meu(m)), 'Kills do time e suas mortes');
    e.marcas.innerHTML = `${plantada ? `<i style="left:${pos(plantada[0])}%;--c:var(--ruim)"></i>` : ''}<i style="left:${pos(decidido)}%;--c:#fff"></i>`;
    afastar();
  }
  /** Kills quase juntas: empurra as marcas para não ficarem uma sobre a outra. */
  function afastar() {
    const l = [...e.kills.querySelectorAll('.ev')], w = e.kills.clientWidth, vao = 28;
    if (!w || !l.length) return;
    const x = l.map(b => w * Math.min(+b.dataset.seg, duracao) / (duracao || 1));
    for (let i = 1; i < x.length; i++) x[i] = Math.max(x[i], x[i - 1] + vao);
    x[x.length - 1] = Math.min(x.at(-1), w);
    for (let i = x.length - 2; i >= 0; i--) x[i] = Math.min(x[i], x[i + 1] - vao);
    l.forEach((b, i) => { b.style.left = `${x[i]}px`; });
  }
  function montarLista() {
    const itens = [...mortes.map((m, i) => [m.seg, `${m.de && m.de !== m.em ? esc(quem(m.de)) : ''} ${imagem(interno(m.arma), m.arma)}${m.hs ? imagem('headshot', 'headshot') : ''} ${esc(m.em === eu.sid ? 'você' : nome(m.em))}`, `data-ev="${i}"`, meu(m)]),
      ...D.efeitos.map(([tipo, ini, , , , autor]) => [ini, `<span class="suave">${GRANADA[tipo]} de ${esc(autor)}</span>`, '', false]),
      ...(plantada ? [[plantada[0], `<b class="ruim">C4 plantada${plantada[3] ? ` no bomb ${esc(plantada[3])}` : ''}</b>`, '', false]] : []),
      ...(D.bomba.desarmada !== null ? [[D.bomba.desarmada, '<b>C4 desarmada</b>', '', false]] : []), ...(D.bomba.explodiu !== null ? [[D.bomba.explodiu, '<b class="ruim">C4 explodiu</b>', '', false]] : []),
      [decidido, `<b>${{ 2: 'TR venceu', 3: 'CT venceu' }[p.vencedores[round]] || 'Fim do round'}</b>`, '', false]].sort((a, b) => a[0] - b[0]);
    e.lista.innerHTML = itens.map(([t, html, ev, minha]) => `<li class="${minha ? 'meu' : ''}" data-t="${t}"><button data-ir="${t}" ${ev}><time>${horaEm(t)}</time><span>${html}</span></button></li>`).join('');
  }

  // ---- desenho do mapa

  const momento = () => { const i = Math.min(Math.floor(T / D.passo + 1e-6), D.quadros.length - 1); return [i, T / D.passo - i]; };
  function posicao(j, i, f) { const n = porSid[i + 1]?.get(j[SID]) || j; return [X(j[PX] + (n[PX] - j[PX]) * f), Y(j[PY] + (n[PY] - j[PY]) * f)]; }
  const trecho = (lista, t) => lista.find(([de, ate]) => t >= de && t < ate);
  const caiu = sid => mortes.findLast(m => m.em === sid && m.seg <= T + D.passo && m.pem[0] !== null);
  /** O andar mostrado é o de baixo? */
  function embaixo(i) {
    if (!mapaBaixo) return false;
    if (e.andar.value !== 'auto') return e.andar.value === 'baixo';
    const sid = seguindo || eu.sid, z = aberto && !seguindo ? aberto.pem[2] : porSid[i].get(sid)?.[PZ] ?? caiu(sid)?.pem[2];
    return z !== undefined && z !== null && z < corte;
  }
  function acompanhar(i, f) {
    const j = porSid[i].get(seguindo), m = !j && caiu(seguindo);
    if (j) [cx, cy] = posicao(j, i, f); else if (m) { cx = X(m.pem[0]); cy = Y(m.pem[1]); }
  }
  function enquadrar() {
    const dpr = devicePixelRatio || 1, w = Math.round(tela.clientWidth * dpr) || TAMANHO, h = Math.round(tela.clientHeight * dpr) || TAMANHO;
    if (tela.width !== w) tela.width = w;
    if (tela.height !== h) tela.height = h;
    const topo = Math.min(76 * dpr, h * .15);
    K = Math.min(w / area[2], (h - topo) / area[3]) * zoom;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h);
    meioY = (h + topo) / 2;
    c.setTransform(K, 0, 0, K, w / 2 - cx * K, meioY - cy * K);
  }
  /** Tamanhos em pixels da tela, para nome e número serem legíveis em qualquer janela e zoom.
      E: nomes. G: granadas e C4, que têm números dentro. R: marcador dos jogadores. L: alcance da luz e do tiro. */
  function tamanhos() {
    const k = (devicePixelRatio || 1) / K, base = Math.max(9, Math.min(10.5, 9 + (tela.clientHeight - 270) / 200)), r = base + Math.min(3, zoom - 1);
    return { E: e.tam.value * k / 15, G: Math.max(1.15, e.tam.value / 15) * k, R: r * k / 11, L: Math.max(.7, 38 * k / 62), numero: Math.max(12, r * 1.2) * k };
  }
  /** No automático, de longe só o seu nome e o de quem você segue ou aponta; de perto, todos. */
  const mostraNome = sid => sid === seguindo || sid === apontado || (e.nomes.value === 'auto' ? sid === eu.sid || zoom >= 2 : e.nomes.value === 'todos' || (e.nomes.value === 'time' && doMeuTime(sid)));
  const autorVisivel = autor => e.nomes.value === 'auto' && zoom < 2 && autor !== eu.nome ? '' : autor;
  function desenharRastro(i, f, R) {
    const sid = seguindo || eu.sid, pts = [];
    for (let k = Math.max(0, i - Math.round(6 / D.passo)); k <= i; k++) { const j = porSid[k].get(sid); if (j) pts.push([X(j[PX]), Y(j[PY])]); }
    const j = porSid[i].get(sid);
    if (!j || pts.length < 2) return;
    pts.push(posicao(j, i, f));
    c.strokeStyle = '#fff'; c.lineWidth = 3 * R; c.lineCap = 'round';
    for (let k = 1; k < pts.length; k++) { c.globalAlpha = .6 * k / pts.length; c.beginPath(); c.moveTo(...pts[k - 1]); c.lineTo(...pts[k]); c.stroke(); }
    c.globalAlpha = 1; c.lineCap = 'butt';
  }
  function desenharEfeitos(E) {
    D.efeitos.forEach(([tipo, ini, dura, x, y, autor], semente) => {
      const total = tipo === 'smoke' || tipo === 'fogo' ? dura : fx.DURA_CLARAO;
      if (T < ini || T >= ini + total) return;
      fx.efeito(c, { tipo, x: X(x), y: Y(y), R: fx.RAIO[tipo] / escala, t: T - ini, dura: total, quem: autorVisivel(autor), time: corDoNome[autor] || '#fff', semente, E });
    });
    // por último, para uma smoke não cobrir o tempo da outra
    for (const [tipo, ini, dura, x, y, autor] of D.efeitos) if ((tipo === 'smoke' || tipo === 'fogo') && T >= ini && T < ini + dura)
      fx.tempo(c, { x: X(x), y: Y(y), R: fx.RAIO[tipo] / escala, t: T - ini, dura, quem: autorVisivel(autor), time: corDoNome[autor] || '#ffffff', E });
  }
  function desenharVoos(E) {
    for (const [tipo, autor, pts] of D.voos) {
      const chegou = pts.at(-1)[0];
      if (T < pts[0][0] || T > chegou + 1.5) continue;
      let j = 0;
      while (j < pts.length - 1 && pts[j + 1][0] <= T) j++;
      let [, x, y] = pts[j];
      const prox = pts[j + 1];
      if (prox) { const f = (T - pts[j][0]) / (prox[0] - pts[j][0] || 1); x += (prox[1] - x) * f; y += (prox[2] - y) * f; }
      fx.voo(c, { tipo, quem: autorVisivel(autor), E, some: T > chegou ? 1 - (T - chegou) / 1.5 : 1, pontos: [...pts.slice(0, j + 1).map(q => [X(q[1]), Y(q[2])]), [X(x), Y(y)]] });
    }
  }
  function desenharBomba(E) {
    const { bomba } = D, caida = trecho(bomba.caidas, T);
    if (caida) fx.c4(c, { x: X(caida[2]), y: Y(caida[3]), E });
    if (!plantada || T < plantada[0]) return;
    const x = X(plantada[1]), y = Y(plantada[2]);
    if (bomba.explodiu !== null && T >= bomba.explodiu) { fx.explodirC4(c, x, y, fx.RAIO.c4 / escala, T - bomba.explodiu); return; }
    const d = trecho(bomba.desarmes, T);
    fx.c4(c, { x, y, E, t: T - plantada[0], tempo: TEMPO_C4, desarme: d ? (T - d[0]) / d[2] : null, desarmada: bomba.desarmada !== null && T >= bomba.desarmada });
  }
  /** De quem matou até quem morreu, por 1,6 s; na kill aberta, o tempo todo. */
  function desenharTiros(R) {
    for (const m of mortes) {
      const t = T - m.seg;
      if (t < 0 || m.pde[0] === null || m.pem[0] === null || m.de === m.em || (t > 1.6 && m !== aberto)) continue;
      const a = [X(m.pde[0]), Y(m.pde[1])], b = [X(m.pem[0]), Y(m.pem[1])];
      c.globalAlpha = m === aberto ? 1 : 1 - t / 1.6; c.lineCap = 'round';
      for (const [cor, w] of [['#0b0a0e', 6 * R], [corDe(primeiro[m.de]?.[LADO]), 3 * R]]) { c.strokeStyle = cor; c.lineWidth = w; c.beginPath(); c.moveTo(...a); c.lineTo(...b); c.stroke(); }
      c.globalAlpha = 1; c.lineCap = 'butt';
    }
  }
  function desenharJogadores(i, f, E, R, baixo) {
    const { L, numero: alturaDoNumero } = tamanhos(), frente = sid => sid === seguindo ? 2 : sid === eu.sid ? 1 : 0;
    // você e quem está sendo seguido ficam por cima dos outros
    const sob = new Set(chao && e.sinal.checked ? D.quadros[i].filter(j => chao.embaixo(j[PX], j[PY], j[PZ])).map(j => j[SID]) : []);
    // quem está embaixo é desenhado antes, como no mapa de verdade
    for (const j of [...D.quadros[i]].sort((a, b) => sob.has(b[SID]) - sob.has(a[SID]) || frente(a[SID]) - frente(b[SID]))) {
      const sid = j[SID], n = porSid[i + 1]?.get(sid) || j, [x, y] = posicao(j, i, f), giro = ((n[YAW] - j[YAW] + 540) % 360 - 180) * f;
      const comNome = mostraNome(sid), outroAndar = corte !== null && j[PZ] < corte !== baixo;
      fx.jogador(c, { x, y, a: -(j[YAW] + giro) * Math.PI / 180, tinta: cores[j[LADO]], vida: j[VIDA], sou: sid === eu.sid, outroAndar, embaixo: sob.has(sid),
        atirando: tirosDe[sid]?.some(t => T >= t && T - t < .12), ferido: porSid[i - 1]?.get(sid)?.[VIDA] > j[VIDA], comC4: D.inventarios[j[INV]].includes('C4 Explosive'),
        arma: comNome ? doInventario(j[ARMA]) : null, nomeArma: comNome ? j[ARMA] : '', nome: comNome ? nome(sid) : '', seguido: sid === seguindo, cego: cegueira(sid), R, E, L });
      c.font = `700 ${alturaDoNumero}px "Segoe UI", sans-serif`; c.textAlign = 'center'; c.fillStyle = outroAndar ? '#fff' : '#0b0a0e'; c.fillText(numero[sid], x, y + alturaDoNumero * .36);
    }
  }

  // ---- o que fica por cima do mapa

  const escrito = {};
  const por = (id, html) => { if (escrito[id] !== html) { escrito[id] = html; e[id].innerHTML = html; } };
  function placa(i, baixo) {
    const venceu = eu.por_round[round].venceu, { comC4, resta } = hora(T), acabou = T >= decidido, d = !acabou && trecho(D.bomba.desarmes, T), vivos = t => D.quadros[i].filter(j => doMeuTime(j[SID]) === t).length;
    const meuLado = primeiro[eu.sid]?.[LADO] === 3 ? 'ct' : 'tr', outro = meuLado === 'ct' ? 'tr' : 'ct';
    const estado = acabou ? `<b class="${venceu ? 'bom' : 'ruim'}">${NOME_LADO[p.vencedores[round]] ? venceu ? 'Vocês venceram' : 'Vocês perderam' : 'Fim do round'}</b>${FIM[D.motivo] ? ` · ${FIM[D.motivo]}` : ''}`
      : d ? `<b>Desarmando, ${decimal(Math.max(0, d[2] - T + d[0]), 1)} s</b>${d[2] === 5 ? ' · com kit' : ''}` : comC4 ? `C4 plantada${plantada[3] ? ` no bomb ${esc(plantada[3])}` : ''}` : `Round ${round + 1} · vivos de cada lado`;
    por('placa', `<span class="vivos" style="color:var(--${meuLado})">${vivos(true)}</span><span class="hora ${comC4 || (!acabou && resta <= 10) ? 'ruim' : ''}">${comC4 ? imagem('c4', 'C4') : ''}${relogio(Math.ceil(resta))}</span><span class="vivos" style="color:var(--${outro})">${vivos(false)}</span><span class="estado">${estado}${mapaBaixo ? ` · andar de ${baixo ? 'baixo' : 'cima'}` : ''}</span>`);
  }
  const feed = () => por('feed', mortes.filter(m => m.seg <= T && T - m.seg < 6).slice(-4).map(m => `<div class="${meu(m) ? 'meu' : ''}"><span style="color:${corDe(primeiro[m.de]?.[LADO])}">${esc(nome(m.de))}</span>${imagem(interno(m.arma), m.arma)}${m.hs ? imagem('headshot', 'headshot') : ''}<span style="color:${corDe(primeiro[m.em]?.[LADO])}">${esc(nome(m.em))}</span></div>`).join(''));
  let explicada = null, explicadaEmMeus = false;
  function quadroDaKill() {
    const m = soMeus ? mortes.findLast(x => meu(x) && T >= x.seg && T - x.seg <= DEPOIS) : !tocando && aberto && Math.abs(T - aberto.seg) < .3 ? aberto : null;
    if (m && (m !== explicada || soMeus !== explicadaEmMeus)) { por('explica', explicar(m)); explicada = m; explicadaEmMeus = soMeus; }
    e.explica.hidden = !m;
  }

  function desenhar() {
    const [i, f] = momento();
    if (seguindo) acompanhar(i, f);
    enquadrar();
    const { E, G, R } = tamanhos();
    const baixo = embaixo(i);
    c.drawImage(baixo ? mapaBaixo : mapa, 0, 0, TAMANHO, TAMANHO);
    for (const m of mortes) if (m.seg <= T && m.pem[0] !== null && !(mapaBaixo && m.pem[2] < corte !== baixo)) fx.morto(c, X(m.pem[0]), Y(m.pem[1]), corDe(primeiro[m.em]?.[LADO]), R, m === aberto ? 1 : Math.max(.35, 1 - (T - m.seg) / 6));
    if (e.rastro.checked) desenharRastro(i, f, R);
    desenharEfeitos(G);
    if (e.trajetos.checked) desenharVoos(G);
    desenharBomba(G);
    if (e.tiro.checked) desenharTiros(R);
    desenharJogadores(i, f, E, R, baixo);
    atualizarTimes(i); placa(i, baixo); feed(); quadroDaKill();
    e.seguindo.hidden = !seguindo;
    if (seguindo) por('seguindo', `Seguindo ${esc(seguindo === eu.sid ? 'você' : nome(seguindo))} ✕`);
    e.eu.setAttribute('aria-pressed', seguindo === eu.sid);
    e.tempo.value = T; e.tempo.setAttribute('aria-valuetext', `${horaEm(T)} no relógio do round`);
    for (const b of e.kills.querySelectorAll('.ev')) b.classList.toggle('depois', +b.dataset.seg > T);
    if (!e.gaveta.hidden) for (const li of e.lista.children) li.classList.toggle('depois', +li.dataset.t > T);
    e.ant.disabled = !lances[indiceDoLance(-1)]; e.prox.disabled = !lances[indiceDoLance(1)];
  }

  // ---- tempo

  function agendar() { pedido ||= requestAnimationFrame(quadro); }
  function quadro(ms) {
    pedido = 0;
    if (!vivo || !D) return;
    if (tocando && carregando) { ultimo = ms; agendar(); return; }
    if (tocando) {
      const perto = e.lenta.checked && mortes.some(m => meu(m) && T > m.seg - 1 && T < m.seg + .6);
      T = Math.min(T + Math.min(250, ms - (ultimo || ms)) / 1000 * e.vel.value * (perto ? .35 : 1), duracao);
      ultimo = ms;
      if (parar !== null && T >= parar) { T = parar; parar = null; tocar(false); }
      else if (soMeus) pularTrecho();
      else if (T >= duracao) { tocar(false); if (round + 1 < p.inicios.length) espera = setTimeout(async () => { if (await carregar(round + 1) && e.emendar.checked) tocar(true); }, ESPERA); }
      if (tocando) agendar();
    }
    desenhar();
  }
  function tocar(sim) {
    clearTimeout(espera);
    if (sim && T >= duracao) T = 0;
    tocando = sim; ultimo = 0; e.tocar.innerHTML = sim ? PAUSAR : TOCAR;
    agendar();
  }
  function irTempo(t) { clearTimeout(espera); ficarNoRound(); if (soMeus) alternarMeus(false); T = Math.max(0, Math.min(duracao, t)); aberto = null; parar = null; agendar(); }

  // ---- câmera

  function seguir(sid) { seguindo = sid; seguido = sid && { p, sid }; if (sid) zoom = Math.max(zoom, ZOOM_SEGUINDO); agendar(); }
  function mapaTodo() { zoom = 1; cx = area[0] + area[2] / 2; cy = area[1] + area[3] / 2; seguir(null); }
  function aproximar(k) { zoom = Math.max(1, Math.min(6, zoom * k)); if (zoom === 1) mapaTodo(); else agendar(); }
  function jogadorEm(ev) {
    const dpr = devicePixelRatio || 1, caixa = tela.getBoundingClientRect(), [i, f] = momento();
    const x = ((ev.clientX - caixa.left) * dpr - tela.width / 2) / K + cx, y = ((ev.clientY - caixa.top) * dpr - meioY) / K + cy;
    let achado = null, perto = Math.max(16 * tamanhos().R, 14 * dpr / K);
    for (const j of D.quadros[i]) { const [a, b] = posicao(j, i, f), d = Math.hypot(a - x, b - y); if (d < perto) { perto = d; achado = j[SID]; } }
    return achado;
  }
  tela.addEventListener('wheel', ev => { ev.preventDefault(); aproximar(ev.deltaY < 0 ? 1.2 : 1 / 1.2); }, { passive: false });
  tela.onpointerdown = ev => { arrasto = [ev.clientX, ev.clientY]; arrastou = false; tela.setPointerCapture(ev.pointerId); };
  tela.onpointercancel = () => { arrasto = null; };
  tela.onpointerup = ev => { const sid = arrasto && !arrastou && jogadorEm(ev); arrasto = null; if (sid) seguir(sid === seguindo ? null : sid); };
  tela.onpointermove = ev => {
    if (!arrasto) { const sid = jogadorEm(ev); tela.style.cursor = sid ? 'pointer' : ''; if (sid !== apontado) { apontado = sid; agendar(); } return; }
    if (!arrastou && Math.hypot(ev.clientX - arrasto[0], ev.clientY - arrasto[1]) < 5) return;
    if (!arrastou && seguindo) seguir(null);
    arrastou = true;
    const dpr = devicePixelRatio || 1;
    cx -= (ev.clientX - arrasto[0]) * dpr / K; cy -= (ev.clientY - arrasto[1]) * dpr / K; arrasto = [ev.clientX, ev.clientY]; agendar();
  };
  tela.onpointerleave = () => { if (apontado) { apontado = null; agendar(); } };
  tela.ondblclick = mapaTodo;
  e.mais.onclick = () => aproximar(1.4); e.menos.onclick = () => aproximar(1 / 1.4); e.todo.onclick = mapaTodo; e.seguindo.onclick = () => seguir(null);
  e.eu.onclick = () => seguir(seguindo === eu.sid ? null : eu.sid);
  for (const t of [e.meuTime, e.timeDele]) t.onclick = ev => { const sid = ev.target.closest('[data-sid]')?.dataset.sid; if (sid) seguir(sid === seguindo ? null : sid); };

  // ---- cliques e teclas

  e.tocar.onclick = () => { if (!tocando) { aberto = null; } parar = null; tocar(!tocando); };
  e.tempo.oninput = () => irTempo(+e.tempo.value);
  e.rounds.onclick = ev => { const b = ev.target.closest('[data-rd]'); if (!b) return; if (soMeus) alternarMeus(false); tocar(false); carregar(+b.dataset.rd); };
  e.kills.onclick = ev => { const b = ev.target.closest('[data-ev]'); if (b) irPara(mortes[b.dataset.ev]); };
  e.lista.onclick = ev => { const b = ev.target.closest('[data-ir]'); if (!b) return; if (b.dataset.ev !== undefined) irPara(mortes[b.dataset.ev]); else irTempo(+b.dataset.ir); };
  e.explica.onclick = ev => {
    const b = ev.target.closest('button');
    if (!b) return;
    if ('fechar' in b.dataset) { aberto = null; agendar(); }
    else if ('prox' in b.dataset) lance(1);
    else if ('antes' in b.dataset) { parar = T; T = Math.max(0, aberto.seg - ANTES); tocar(true); }
    e.tocar.focus({ preventScroll: true });
  };
  e.ant.onclick = () => lance(-1); e.prox.onclick = () => lance(1); e.soMeus.onclick = () => { if (soMeus) { alternarMeus(false); tocar(false); } else alternarMeus(true); };
  const abrirLista = sim => { e.gaveta.hidden = !sim; e.bLista.setAttribute('aria-expanded', sim); agendar(); }, abrirExibir = sim => { e.exibir.hidden = !sim; e.bExibir.setAttribute('aria-expanded', sim); };
  e.bLista.onclick = () => abrirLista(e.gaveta.hidden); e.fecharLista.onclick = () => { abrirLista(false); e.bLista.focus(); };
  e.bExibir.onclick = () => abrirExibir(e.exibir.hidden); e.exibir.oninput = () => { guardarPreferencias(); agendar(); }; e.vel.onchange = guardarPreferencias;
  const ouvintes = new AbortController(), { signal } = ouvintes;  // os que ficam no documento saem junto com o replay
  document.addEventListener('click', ev => { if (!e.exibir.hidden && !e.exibir.contains(ev.target) && !e.bExibir.contains(ev.target)) abrirExibir(false); }, { signal });
  e.cheia.onclick = () => document.fullscreenElement ? document.exitFullscreen() : raiz.requestFullscreen().catch(() => { e.cheia.disabled = true; });
  document.addEventListener('fullscreenchange', () => { e.cheia.querySelector('.tx').textContent = document.fullscreenElement ? ' Sair da tela cheia' : ' Tela cheia'; }, { signal });
  e.bTeclas.onclick = () => { abrirExibir(false); e.dTeclas.showModal(); };
  const TECLAS = { ArrowLeft: () => irTempo(T - 3), ArrowRight: () => irTempo(T + 3), n: () => lance(1), p: () => lance(-1), f: () => e.eu.onclick(), m: mapaTodo,
    Escape: () => { if (!e.exibir.hidden) { abrirExibir(false); e.bExibir.focus(); } else if (!e.gaveta.hidden) { abrirLista(false); e.bLista.focus(); } else { aberto = null; agendar(); } } };
  document.addEventListener('keydown', ev => {
    if (ev.ctrlKey || ev.altKey || ev.metaKey || document.querySelector('dialog[open]')) return;
    const alvo = ev.target, tag = alvo.tagName;
    if (ev.key === ' ' ? tag === 'BUTTON' || tag === 'SELECT' || alvo.type === 'checkbox' : (tag === 'SELECT' || alvo === e.tam) && ev.key !== 'Escape') return;
    const fazer = ev.key === ' ' ? e.tocar.onclick : TECLAS[ev.key] || TECLAS[ev.key.toLowerCase()];
    if (fazer) { ev.preventDefault(); fazer(); }
  }, { signal });
  // texto das marcas, ao passar o mouse ou chegar pelo teclado
  const mostrarDica = ev => {
    const b = ev.target.closest?.('[data-dica]');
    e.balao.hidden = !b;
    if (!b) return;
    e.balao.textContent = b.dataset.dica;
    const caixa = raiz.getBoundingClientRect(), r = b.getBoundingClientRect(), w = e.balao.offsetWidth, h = e.balao.offsetHeight, x = r.left - caixa.left + r.width / 2 - w / 2, y = r.top - caixa.top;
    e.balao.style.left = `${Math.max(0, Math.min(caixa.width - w, x))}px`; e.balao.style.top = `${y > h + 12 ? y - h - 8 : y + r.height + 8}px`;
  };
  e.rp.addEventListener('pointerover', mostrarDica); e.rp.addEventListener('focusin', mostrarDica); e.rp.addEventListener('pointerleave', () => { e.balao.hidden = true; });

  // ---- início

  function guardarPreferencias() { for (const k of Object.keys(preferencias)) { const x = e[k]; preferencias[k] = x.type === 'checkbox' ? x.checked : x.value; } }
  for (const [k, v] of Object.entries(preferencias)) { if (e[k].type === 'checkbox') e[k].checked = v; else e[k].value = v; }
  e.campoAndar.hidden = !mapaBaixo;
  cx = area[0] + area[2] / 2; cy = area[1] + area[3] / 2;
  if (seguindo) zoom = ZOOM_SEGUINDO;
  montarRounds(); tocar(false);
  for (const n of ['c4', ...Object.values(fx.ICONE)]) fx.silhueta(n);
  const tamanho = new ResizeObserver(() => { afastar(); Object.values(partes).forEach(caber); agendar(); });
  const encerrar = () => {
    vivo = false; tocando = false; cancelAnimationFrame(pedido); clearTimeout(refazer); clearTimeout(espera); tamanho.disconnect(); ouvintes.abort();
    if (document.fullscreenElement === raiz) document.exitFullscreen();
  };
  await carregar(primeiroRound, comecar);
  tamanho.observe(e.meio);
  return encerrar;
}
