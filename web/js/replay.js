// Replay 2D de um round, desenhado em canvas.
import { cor, esc, relogio } from './util.js';
import { doInventario, imagem, interno } from './armas.js';
import * as fx from './efeitos.js';
import { imagemDoMapa, projetar, TAMANHO } from './radar.js';

// posições dos campos de um jogador no quadro (ver motor/replay.py)
const SID = 0, PX = 1, PY = 2, PZ = 3, YAW = 4, LADO = 5, VIDA = 6, COLETE = 7, CAPACETE = 8, KIT = 9, DINHEIRO = 10, ARMA = 11, INV = 12;
const NOMES = { smoke: '💨 Smoke', fogo: '🔥 Molotov', flash: '⚡ Flash', he: '💣 HE' };
const FIM = { t_killed: 'Terroristas eliminados', ct_killed: 'Contraterroristas eliminados', bomb_defused: 'C4 desarmada',
  bomb_exploded: 'C4 explodiu', time_ran_out: 'Tempo esgotado' };
const TEMPO_C4 = 40;
const ZOOM_SEGUINDO = 2.5;
const ESPERA = 1200;  // ms parado no fim do round antes de passar ao próximo
const preferencias = { nomes: .7, trajetos: true, velocidade: '1', seguindo: null, andar: 'auto' };  // valem enquanto o app está aberto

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

/** Monta o replay em `raiz` e devolve a função que o encerra. `proximo` é chamada quando o round termina de tocar. */
export async function montarReplay(raiz, { p, eu, round, dados, comecar = 0, proximo = null }) {
  // mapa de dois andares: sem a imagem do de baixo, o replay segue só com o de cima
  const [mapa, mapaBaixo] = await Promise.all([imagemDoMapa(p.mapa), p.radar.corte === null ? null : imagemDoMapa(`${p.mapa}_lower`).catch(() => null)]);
  const { quadros, inventarios, passo } = dados, duracao = (quadros.length - 1) * passo;
  const [X, Y] = projetar(p.radar), { escala, corte } = p.radar;
  const jogador = Object.fromEntries(p.jogadores.map(x => [x.sid, x]));
  const nome = sid => jogador[sid]?.nome ?? '?';
  const mortes = p.mortes.filter(m => m.round === round && m.seg <= dados.fim);
  const antes = Object.fromEntries(p.jogadores.map(x => [x.sid, x.por_round.slice(0, round).reduce((s, r) => [s[0] + r.k, s[1] + r.a, s[2] + r.d], [0, 0, 0])]));
  const primeiro = {}, porSid = quadros.map(q => new Map(q.map(j => [j[SID], j])));
  for (const q of quadros) for (const j of q) primeiro[j[SID]] ??= j;
  const tirosDe = {};
  for (const [t, sid] of dados.disparos) (tirosDe[sid] ??= []).push(t);
  const { bomba, decidido } = dados, plantada = bomba.plantada;
  const tempoRound = p.jogadores.length <= 4 ? 90 : 115;  // o Braço Direito (2v2) tem rounds de 1:30
  const vencedor = p.vencedores[round];
  const cores = { 2: cor('mapa-tr'), 3: cor('mapa-ct'), tr: cor('tr'), ct: cor('ct') };

  const corDe = lado => lado === 3 ? cores[3] : cores[2];
  const corDoNome = Object.fromEntries(p.jogadores.map(x => [x.nome, corDe(primeiro[x.sid]?.[LADO])]));
  const marca = (seg, tinta, classe = '', titulo = '') => `<i class="${classe}" title="${titulo}" style="left:${100 * seg / (duracao || 1)}%;background:${tinta}"></i>`;

  raiz.innerHTML = `<div class="rp"><div class="col"><div data-e="tr"></div><div data-e="ct"></div></div>
    <div class="meio"><canvas></canvas><div class="placa" data-e="placa"></div>
    <button class="seguindo" data-e="seguindo" title="Parar de seguir" hidden></button>
    <button class="tocar" data-e="tocar" aria-label="Tocar o round ${round + 1}"><span>▶</span>Round ${round + 1}</button></div><div class="col"><div data-e="kills"></div><div data-e="util"></div></div></div>
    <div class="controles"><output></output><button data-e="play" aria-label="Tocar ou pausar">▶</button>
    <select data-e="vel" aria-label="Velocidade"><option value="0.5">0,5x</option><option value="1">1x</option><option value="2">2x</option><option value="4">4x</option></select>
    <div class="linha"><div class="marcas">${mortes.map(m => marca(m.seg, corDe(primeiro[m.de]?.[LADO]))).join('')}${
      plantada ? marca(plantada[0], cor('ruim'), 'larga', 'C4 plantada') : ''}${marca(decidido, '#fff', 'larga', 'Fim do round')}</div>
    <input data-e="tempo" type="range" min="0" max="${duracao}" step="0.05" aria-label="Tempo do round"></div>
    <label><input data-e="trajetos" type="checkbox"> Trajetos</label>
    ${mapaBaixo ? '<label title="Automático: o andar de quem você segue ou, sem seguir ninguém, o seu">Andar <select data-e="andar"><option value="auto">automático</option><option value="cima">de cima</option><option value="baixo">de baixo</option></select></label>' : ''}
    <label>Nomes <input data-e="nomes" class="nomes" type="range" min="0.4" max="1.3" step="0.05"></label></div>`;
  const e = Object.fromEntries([...raiz.querySelectorAll('[data-e]')].map(x => [x.dataset.e, x]));
  const tela = raiz.querySelector('canvas'), c = tela.getContext('2d'), rel = raiz.querySelector('output');
  e.nomes.value = preferencias.nomes; e.trajetos.checked = preferencias.trajetos; e.vel.value = preferencias.velocidade;
  if (mapaBaixo) e.andar.value = preferencias.andar;

  const area = areaUtil(mapa);
  let T = Math.min(comecar, duracao), tocando = false, ultimo = 0, pedido = 0, vivo = true, espera = 0;
  let zoom = 1, cx, cy, K = 1, meioY = 0, arrasto = null, arrastou = false;
  // quem a câmera acompanha; continua nos próximos rounds da mesma partida
  let seguindo = preferencias.seguindo?.p === p && primeiro[preferencias.seguindo.sid] ? preferencias.seguindo.sid : null;
  const centralizar = () => { zoom = 1; cx = area[0] + area[2] / 2; cy = area[1] + area[3] / 2; };
  centralizar();
  if (seguindo) zoom = ZOOM_SEGUINDO;

  function seguir(sid) {
    seguindo = sid;
    preferencias.seguindo = sid && { p, sid };
    if (sid) zoom = Math.max(zoom, ZOOM_SEGUINDO);
    agendar();
  }
  // posição na imagem do mapa, entre um quadro e o seguinte
  function posicao(j, i, f) {
    const n = porSid[i + 1]?.get(j[SID]) || j;
    return [X(j[PX] + (n[PX] - j[PX]) * f), Y(j[PY] + (n[PY] - j[PY]) * f)];
  }
  const momento = () => { const i = Math.min(Math.floor(T / passo + 1e-6), quadros.length - 1); return [i, T / passo - i]; };
  function acompanhar(i, f) {
    const j = porSid[i].get(seguindo), m = !j && caiu(seguindo);
    if (j) [cx, cy] = posicao(j, i, f);
    else if (m) { cx = X(m.pem[0]); cy = Y(m.pem[1]); }
  }
  const caiu = sid => mortes.findLast(m => m.em === sid && m.seg <= T + passo && m.pem[0] !== null);
  /** O andar mostrado é o de baixo? */
  function embaixo(i) {
    if (!mapaBaixo) return false;
    if (preferencias.andar !== 'auto') return preferencias.andar === 'baixo';
    const sid = seguindo || eu.sid, z = porSid[i].get(sid)?.[PZ] ?? caiu(sid)?.pem[2];
    return z !== undefined && z !== null && z < corte;
  }
  /** Jogador vivo embaixo do ponteiro, ou null. */
  function jogadorEm(ev) {
    const dpr = devicePixelRatio || 1, caixa = tela.getBoundingClientRect(), [i, f] = momento();
    const x = ((ev.clientX - caixa.left) * dpr - tela.width / 2) / K + cx, y = ((ev.clientY - caixa.top) * dpr - meioY) / K + cy;
    let achado = null, perto = Math.max(16 * Math.max(e.nomes.value / Math.sqrt(zoom), .7), 14 * dpr / K);
    for (const j of quadros[i]) {
      const [a, b] = posicao(j, i, f), d = Math.hypot(a - x, b - y);
      if (d < perto) { perto = d; achado = j[SID]; }
    }
    return achado;
  }

  function enquadrar() {
    const dpr = devicePixelRatio || 1, w = Math.round(tela.clientWidth * dpr) || TAMANHO, h = Math.round(tela.clientHeight * dpr) || TAMANHO;
    if (tela.width !== w) tela.width = w;
    if (tela.height !== h) tela.height = h;
    const topo = Math.min(84 * dpr, h * .15);  // espaço da placa do relógio
    K = Math.min(w / area[2], (h - topo) / area[3]) * zoom;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h);
    meioY = (h + topo) / 2;
    c.setTransform(K, 0, 0, K, w / 2 - cx * K, meioY - cy * K);
  }
  const trecho = (lista, t) => lista.find(([de, ate]) => t >= de && t < ate);

  function desenharEfeitos(E) {
    dados.efeitos.forEach(([tipo, ini, dura, x, y, quem], semente) => {
      const total = tipo === 'smoke' || tipo === 'fogo' ? dura : fx.DURA_CLARAO;
      if (T < ini || T >= ini + total) return;
      fx.efeito(c, { tipo, x: X(x), y: Y(y), R: fx.RAIO[tipo] / escala, t: T - ini, dura: total, quem, time: corDoNome[quem] || '#fff', semente, E });
    });
  }
  function desenharVoos(E) {
    for (const [tipo, quem, pts] of dados.voos) {
      const chegou = pts.at(-1)[0];
      if (T < pts[0][0] || T > chegou + 1.5) continue;
      let j = 0;
      while (j < pts.length - 1 && pts[j + 1][0] <= T) j++;
      let [, x, y] = pts[j];
      const prox = pts[j + 1];
      if (prox) { const f = (T - pts[j][0]) / (prox[0] - pts[j][0] || 1); x += (prox[1] - x) * f; y += (prox[2] - y) * f; }
      fx.voo(c, { tipo, quem, E, some: T > chegou ? 1 - (T - chegou) / 1.5 : 1,
        pontos: [...pts.slice(0, j + 1).map(q => [X(q[1]), Y(q[2])]), [X(x), Y(y)]] });
    }
  }
  function desenharBomba(E) {
    const caida = trecho(bomba.caidas, T);
    if (caida) fx.c4(c, { x: X(caida[2]), y: Y(caida[3]), E });
    if (!plantada || T < plantada[0]) return;
    const x = X(plantada[1]), y = Y(plantada[2]);
    if (bomba.explodiu !== null && T >= bomba.explodiu) { fx.explodirC4(c, x, y, fx.RAIO.c4 / escala, T - bomba.explodiu); return; }
    const d = trecho(bomba.desarmes, T);
    fx.c4(c, { x, y, E, t: T - plantada[0], tempo: TEMPO_C4, desarme: d ? (T - d[0]) / d[2] : null,
      desarmada: bomba.desarmada !== null && T >= bomba.desarmada });
  }
  function desenharMortos(R, baixo) {
    for (const m of mortes) {
      if (m.seg > T || m.pem[0] === null || (mapaBaixo && m.pem[2] < corte !== baixo)) continue;
      fx.morto(c, X(m.pem[0]), Y(m.pem[1]), corDe(primeiro[m.em]?.[LADO]), R, Math.max(.35, 1 - (T - m.seg) / 6));
    }
  }
  function desenharJogadores(i, f, E, R, baixo) {
    for (const j of quadros[i]) {
      const sid = j[SID], n = porSid[i + 1]?.get(sid) || j, chave = doInventario(j[ARMA]);
      const [x, y] = posicao(j, i, f), giro = ((n[YAW] - j[YAW] + 540) % 360 - 180) * f;
      fx.jogador(c, { x, y, a: -(j[YAW] + giro) * Math.PI / 180,
        tinta: cores[j[LADO]], vida: j[VIDA], sou: sid === eu.sid, outroAndar: corte !== null && j[PZ] < corte !== baixo,
        atirando: tirosDe[sid]?.some(t => T >= t && T - t < .12), ferido: porSid[i - 1]?.get(sid)?.[VIDA] > j[VIDA],
        comC4: inventarios[j[INV]].includes('C4 Explosive'), arma: chave, nomeArma: j[ARMA], nome: nome(sid), seguido: sid === seguindo, R, E });
    }
  }

  // relógio do jogo: 1:55 até a C4 ser plantada, depois os 40 s dela; para quando o round é decidido
  function tempoDoJogo() {
    const comC4 = plantada && plantada[0] <= decidido && T >= plantada[0], t = Math.min(T, decidido);
    const total = comC4 ? TEMPO_C4 : tempoRound, resta = Math.max(0, comC4 ? TEMPO_C4 - (t - plantada[0]) : tempoRound - t);
    return { comC4, resta, parte: resta / total, texto: relogio(Math.ceil(resta)) };
  }
  function placa(baixo) {
    const { comC4, resta, parte, texto } = tempoDoJogo(), acabou = T >= decidido, d = !acabou && trecho(bomba.desarmes, T);
    const estado = acabou ? `<b style="color:var(--${vencedor === 3 ? 'ct' : 'tr'})">${{ 2: 'TR venceu', 3: 'CT venceu' }[vencedor] || 'Fim do round'}</b>${FIM[dados.motivo] ? ` · ${FIM[dados.motivo]}` : ''}`
      : d ? `<b style="color:var(--ct)">Desarmando ${Math.max(0, d[2] - T + d[0]).toFixed(1).replace('.', ',')}s</b>${d[2] === 5 ? ' · com kit' : ''}`
        : comC4 ? `C4 plantada${plantada[3] ? ` no bomb ${esc(plantada[3])}` : ''}` : `Round ${round + 1}`;
    const urgente = !acabou && resta <= 10;
    por('placa', `<div class="hora ${comC4 ? 'c4' : ''} ${urgente ? 'urgente' : ''}">${comC4 ? imagem('c4', 'C4') : ''}${texto}</div>
      <div class="trilho"><i style="width:${(100 * parte).toFixed(1)}%"></i></div><div class="estado">${estado}${mapaBaixo ? ` · andar de ${baixo ? 'baixo' : 'cima'}` : ''}</div>`);
    rel.textContent = texto; rel.classList.toggle('c4', !!comC4);
  }

  function cartao(j, estaVivo) {
    const sid = j[SID], arma = j[ARMA], feitas = mortes.filter(m => m.seg <= T);
    const armas = inventarios[j[INV]].filter(n => doInventario(n) !== 'knife');
    if (doInventario(arma) === 'knife') armas.push(arma);
    const kda = [m => m.de === sid, m => m.assist === sid, m => m.em === sid].map((f, k) => antes[sid][k] + feitas.filter(f).length);
    const protecao = !estaVivo ? [] : [j[CAPACETE] ? 'vesthelm' : j[COLETE] > 0 && 'vest', j[KIT] && 'defuse'].filter(Boolean);
    const itens = estaVivo ? armas.map(n => `<span class="item ${n === arma ? 'ativo' : ''}">${imagem(doInventario(n), n)}</span>`).join('') : '';
    return `<div class="p ${estaVivo ? '' : 'morto'} ${sid === seguindo ? 'seguido' : ''}" data-sid="${sid}" title="Seguir no mapa"><div class="l vida" style="--hp:${estaVivo ? j[VIDA] : 0}%">
      <span>${estaVivo ? j[VIDA] : '☠'} &nbsp;${sid === eu.sid ? '⭐ ' : ''}${esc(nome(sid))}</span><span>${protecao.map(k => imagem(k, k)).join('')}</span></div>
      <div class="l dados"><span class="bom">$${j[DINHEIRO]}</span><span class="inv">${itens}</span><span>${kda.join(' / ')}</span></div></div>`;
  }
  const escrito = {};
  const por = (id, html) => { if (escrito[id] !== html) { escrito[id] = html; e[id].innerHTML = html; } };
  function laterais(i) {
    for (const [id, lado, titulo] of [['tr', 2, 'Terroristas'], ['ct', 3, 'Contraterroristas']]) {
      por(id, `<div style="--lado:var(--${id})"><div class="time" style="color:var(--lado)"><span>${titulo}</span><span>${quadros[i].filter(j => j[LADO] === lado).length}</span></div>${
        Object.values(primeiro).filter(j => j[LADO] === lado).map(j => cartao(porSid[i].get(j[SID]) || j, porSid[i].has(j[SID]))).join('')}</div>`);
    }
    por('kills', `<b>Kills</b>${mortes.filter(m => m.seg <= T).map(m => `<div class="kill">${m.seg.toFixed(0)}s · <b>${esc(m.de ? nome(m.de) : 'Mundo')}</b> ${
      imagem(interno(m.arma), m.arma)} ${m.hs ? imagem('headshot', 'headshot') : ''}${esc(nome(m.em))}</div>`).join('')}`);
    por('util', `<b>Utilitárias usadas</b>${dados.efeitos.filter(x => x[1] <= T).sort((a, b) => a[1] - b[1]).map(x =>
      `<div>${x[1].toFixed(0)}s · ${NOMES[x[0]]} · ${esc(x[5])}</div>`).join('')}`);
  }

  function desenhar() {
    const [i, f] = momento(), E = e.nomes.value / Math.sqrt(zoom);
    if (seguindo) acompanhar(i, f);
    enquadrar();
    const baixo = embaixo(i);
    c.drawImage(baixo ? mapaBaixo : mapa, 0, 0, TAMANHO, TAMANHO);
    const R = Math.max(E, .7);
    desenharMortos(R, baixo);
    desenharEfeitos(E);
    if (e.trajetos.checked) desenharVoos(E);
    desenharBomba(E);
    desenharJogadores(i, f, E, R, baixo);
    laterais(i); placa(baixo);
    e.seguindo.hidden = !seguindo;
    if (seguindo) por('seguindo', `👁 Seguindo ${esc(nome(seguindo))} ✕`);
    e.tempo.value = T;
    e.tocar.hidden = tocando || T > 0;
  }
  // só redesenha quando algo muda: parado, o replay não gasta processador
  function agendar() { pedido ||= requestAnimationFrame(quadro); }
  function quadro(ms) {
    pedido = 0;
    if (!vivo) return;
    if (tocando) {
      T = Math.min(T + (ms - (ultimo || ms)) / 1000 * e.vel.value, duracao);
      ultimo = ms;
      if (T < duracao) agendar();
      else { tocar(false); if (proximo) espera = setTimeout(proximo, ESPERA); }
    }
    desenhar();
  }
  function tocar(sim) {
    clearTimeout(espera);
    if (sim && T >= duracao) T = 0;
    tocando = sim; ultimo = 0; e.play.textContent = sim ? '⏸' : '▶';
    if (sim) agendar();
  }

  e.play.onclick = e.tocar.onclick = () => tocar(!tocando);
  e.tempo.oninput = () => { clearTimeout(espera); T = +e.tempo.value; agendar(); };
  e.vel.onchange = () => { preferencias.velocidade = e.vel.value; };
  e.trajetos.onchange = () => { preferencias.trajetos = e.trajetos.checked; agendar(); };
  if (mapaBaixo) e.andar.onchange = () => { preferencias.andar = e.andar.value; agendar(); };
  e.nomes.oninput = () => { preferencias.nomes = +e.nomes.value; agendar(); };
  tela.onwheel = ev => {
    ev.preventDefault();
    zoom = Math.max(1, Math.min(6, zoom * (ev.deltaY < 0 ? 1.2 : 1 / 1.2)));
    if (zoom === 1) { centralizar(); seguir(null); }
    agendar();
  };
  tela.onpointerdown = ev => { arrasto = [ev.clientX, ev.clientY]; arrastou = false; tela.setPointerCapture(ev.pointerId); };
  tela.onpointercancel = () => { arrasto = null; };
  tela.onpointerup = ev => {
    const clicou = arrasto && !arrastou;
    arrasto = null;
    const sid = clicou && jogadorEm(ev);
    if (sid) seguir(sid === seguindo ? null : sid);
  };
  tela.onpointermove = ev => {
    if (!arrasto) { tela.style.cursor = jogadorEm(ev) ? 'pointer' : ''; return; }
    // até 5 px ainda é clique, não arrasto
    if (!arrastou && Math.hypot(ev.clientX - arrasto[0], ev.clientY - arrasto[1]) < 5) return;
    if (!arrastou && seguindo) seguir(null);
    arrastou = true;
    const dpr = devicePixelRatio || 1;
    cx -= (ev.clientX - arrasto[0]) * dpr / K; cy -= (ev.clientY - arrasto[1]) * dpr / K;
    arrasto = [ev.clientX, ev.clientY]; agendar();
  };
  tela.ondblclick = () => { centralizar(); seguir(null); };
  e.seguindo.onclick = () => seguir(null);
  // pointerdown: tocando, o cartão é refeito a todo instante e o clique poderia se perder
  e.tr.onpointerdown = e.ct.onpointerdown = ev => {
    const sid = ev.target.closest('[data-sid]')?.dataset.sid;
    if (sid) seguir(sid === seguindo ? null : sid);
  };

  // encolhe as colunas quando os 10 jogadores não cabem na altura
  const ajustar = () => {
    for (const col of raiz.querySelectorAll('.col')) {
      col.style.zoom = 1;
      if (col.scrollHeight > col.clientHeight && col.clientHeight) col.style.zoom = Math.max(.55, col.clientHeight / col.scrollHeight);
    }
    agendar();
  };
  const tamanho = new ResizeObserver(ajustar);
  desenhar();
  tamanho.observe(raiz.querySelector('.meio'));  // a raiz é display: contents e não tem tamanho
  for (const j of Object.values(primeiro)) for (const n of inventarios[j[INV]]) fx.silhueta(doInventario(n));
  for (const chave of ['c4', ...Object.values(fx.ICONE)]) fx.silhueta(chave);
  const refazer = setTimeout(agendar, 300);  // silhuetas que chegaram depois do primeiro desenho
  return () => { vivo = false; tocando = false; cancelAnimationFrame(pedido); clearTimeout(refazer); clearTimeout(espera); tamanho.disconnect(); };
}
