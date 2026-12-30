// Desenho das coisas que se mexem no replay: smoke, fogo, explosões, granadas em voo, C4 e jogadores.
// Tudo depende só do tempo do round (t), então pausar congela a cena e voltar no tempo repete o mesmo desenho.
import { urlIcone } from './armas.js';

// raios em unidades do jogo (o mesmo sistema de medidas do mapa); mude aqui para ajustar os tamanhos
export const RAIO = { smoke: 144, fogo: 120, flash: 90, he: 130, c4: 500 };
export const COR_VOO = { smoke: '#e5e7eb', flash: '#fff27a', he: '#ff5c5c', fogo: '#ff8a1f', decoy: '#4ade80' };
export const ICONE = { smoke: 'smoke', flash: 'flash', he: 'he', fogo: 'molotov', decoy: 'decoy' };
const VOLTA = 2 * Math.PI;
const entre = (v, a, b) => Math.max(a, Math.min(b, v));
const suave = f => 1 - (1 - entre(f, 0, 1)) ** 3;

// silhuetas em branco, prontas para o canvas
const brancas = {};
export function silhueta(chave) {
  if (!chave || chave in brancas) return brancas[chave];
  brancas[chave] = null;
  const im = new Image();
  im.onload = () => {
    if (!im.width) return;
    const o = document.createElement('canvas'), g = o.getContext('2d');
    o.height = 40; o.width = Math.round(40 * im.width / im.height);
    g.drawImage(im, 0, 0, o.width, o.height);
    g.globalCompositeOperation = 'source-in'; g.fillStyle = '#fff'; g.fillRect(0, 0, o.width, o.height);
    brancas[chave] = o;
  };
  im.src = urlIcone(chave);
  return null;
}

// sorteio que dá sempre o mesmo resultado para a mesma semente
function sorteio(semente) {
  let s = semente * 7919 + 17;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

// bolas de luz e fumaça são caras de desenhar: ficam prontas em imagens
const prontas = {};
function imagemPronta(nome, lado, pintar) {
  if (!prontas[nome]) {
    const o = prontas[nome] = document.createElement('canvas');
    o.width = o.height = lado;
    pintar(o.getContext('2d'), lado / 2);
  }
  return prontas[nome];
}
function bola(g, x, y, raio, passos) {
  const d = g.createRadialGradient(x, y, 0, x, y, raio);
  for (const [f, tinta] of passos) d.addColorStop(f, tinta);
  g.fillStyle = d; g.beginPath(); g.arc(x, y, raio, 0, VOLTA); g.fill();
}
const nuvem = tipo => imagemPronta(`nuvem${tipo}`, 256, (g, m) => {
  const r = sorteio(tipo + 3);
  bola(g, m, m, m * .86, [[0, '#c9ced8f0'], [.75, '#b9bfcbe0'], [1, '#b9bfcb00']]);
  for (let k = 0; k < 26; k++) {
    const a = r() * VOLTA, d = Math.sqrt(r()) * m * .66, raio = m * (.2 + r() * .14), claro = r() > .45;
    bola(g, m + Math.cos(a) * d, m + Math.sin(a) * d, raio, [[0, claro ? '#f1f3f77a' : '#8f97a666'], [1, claro ? '#f1f3f700' : '#8f97a600']]);
  }
});
const chama = () => imagemPronta('chama', 64, (g, m) =>
  bola(g, m, m, m, [[0, '#fff3b0'], [.25, '#ffc13ddd'], [.6, '#ff6a0088'], [1, '#d4200000']]));
const clarao = () => imagemPronta('clarao', 128, (g, m) => bola(g, m, m, m, [[0, '#ffffff'], [.35, '#fffbe0cc'], [1, '#fff6c000']]));
const explosao = () => imagemPronta('explosao', 128, (g, m) =>
  bola(g, m, m, m, [[0, '#fff7d6'], [.3, '#ffb347dd'], [.65, '#e2480088'], [1, '#5a1a0000']]));

function carimbo(c, im, x, y, raio, giro = 0) {
  c.save(); c.translate(x, y); c.rotate(giro); c.drawImage(im, -raio, -raio, 2 * raio, 2 * raio); c.restore();
}
function anel(c, x, y, raio, tinta, largura, de = 0, ate = 1) {
  c.strokeStyle = tinta; c.lineWidth = largura;
  c.beginPath(); c.arc(x, y, raio, -Math.PI / 2 + de * VOLTA, -Math.PI / 2 + ate * VOLTA); c.stroke();
}
export function icone(c, chave, x, y, altura) {
  const im = silhueta(chave);
  if (im) { const w = altura * im.width / im.height; c.drawImage(im, x - w / 2, y - altura / 2, w, altura); }
  return !!im;
}
/** Texto com contorno. `y` é a linha de base. */
export function texto(c, s, x, y, tamanho, tinta = '#fff') {
  c.font = `600 ${tamanho}px "Segoe UI", sans-serif`; c.textAlign = 'center'; c.lineJoin = 'round';
  c.lineWidth = tamanho * .24; c.strokeStyle = '#0b0a0ee0'; c.strokeText(s, x, y); c.fillStyle = tinta; c.fillText(s, x, y);
}

/** Uma granada que abriu. `R` é o raio na tela, `t` os segundos desde que abriu, `E` a escala dos textos. */
export function efeito(c, { tipo, x, y, R, t, dura, quem, time, semente, E }) {
  if (tipo === 'smoke') {
    // abre em 1 s e se desfaz nos últimos 3
    const some = entre((dura - t) / 3, 0, 1), raio = R * (.25 + .75 * suave(t)) * (1 + .06 * (1 - some));
    c.globalAlpha = .92 * some;
    carimbo(c, nuvem(semente % 3), x, y, raio * 1.1, semente + t * .05);
    c.globalAlpha = .5 * some;
    carimbo(c, nuvem((semente + 1) % 3), x, y, raio * .98, -semente - t * .08);
    c.globalAlpha = 1;
  } else if (tipo === 'fogo') {
    const r = sorteio(semente + 11), cresce = .35 + .65 * suave(t / 1.5), some = entre((dura - t) / .6, 0, 1);
    c.globalAlpha = .55 * some;
    carimbo(c, explosao(), x, y, R * cresce * 1.1);
    c.globalCompositeOperation = 'lighter';
    for (let k = 0; k < 22; k++) {
      const a = r() * VOLTA, d = Math.sqrt(r()) * R * .82 * cresce, fase = r() * VOLTA, ritmo = 6 + r() * 6;
      const pulso = .5 + .5 * Math.sin(t * ritmo + fase);
      c.globalAlpha = (.35 + .45 * pulso) * some;
      carimbo(c, chama(), x + Math.cos(a) * d, y + Math.sin(a) * d - pulso * R * .06, R * (.2 + .13 * pulso));
    }
    c.globalCompositeOperation = 'source-over';
    c.globalAlpha = 1;
  } else {
    const f = entre(t / DURA_CLARAO, 0, 1), abre = suave(f * 2);
    c.globalAlpha = (1 - f) ** 1.5;
    if (tipo === 'flash') {
      carimbo(c, clarao(), x, y, R * (.5 + .5 * abre));
      c.strokeStyle = '#fffbe0'; c.lineWidth = 2.5; c.beginPath();
      for (let k = 0; k < 8; k++) {
        const a = semente + k * VOLTA / 8, longe = R * (k % 2 ? .8 : 1.15) * abre;
        c.moveTo(x + Math.cos(a) * longe * .35, y + Math.sin(a) * longe * .35); c.lineTo(x + Math.cos(a) * longe, y + Math.sin(a) * longe);
      }
      c.stroke();
    } else {
      carimbo(c, explosao(), x, y, R * (.4 + .6 * abre));
      anel(c, x, y, R * abre, '#ffd9a0', 3);
    }
    c.globalAlpha = 1 - f ** 3;
    texto(c, quem, x, y + 24 * E, 13 * E, time);
    c.globalAlpha = 1;
  }
}
export const DURA_CLARAO = .9;  // flash e HE são instantâneas; ficam na tela o bastante para serem vistas

/** Tempo da smoke e do molotov, todo por fora: um aro em volta, que vai se apagando, e os segundos acima dele.
    Nada é desenhado sobre a animação. */
export function tempo(c, { x, y, R, t, dura, quem, time, E }) {
  const raio = R * 1.15 + 3 * E, resta = dura - t;
  anel(c, x, y, raio, '#0b0a0eb0', 5 * E); anel(c, x, y, raio, `${time}40`, 2.5 * E); anel(c, x, y, raio, time, 2.5 * E, entre(t / dura, 0, 1), 1);
  texto(c, `${Math.max(0, Math.ceil(resta))}s`, x, y - raio - 5 * E, 12 * E);
  texto(c, quem, x, y + raio + 14 * E, 13 * E, time);
}

/** Granada em voo: `pontos` já na tela, do lançamento até onde ela está agora. */
export function voo(c, { tipo, pontos, quem, some, E }) {
  const tinta = COR_VOO[tipo], [x, y] = pontos.at(-1), n = pontos.length - 1;
  c.strokeStyle = tinta; c.lineWidth = 3;
  for (let k = 0; k < n; k++) {  // o rastro fica mais forte perto da granada
    c.globalAlpha = some * (.2 + .7 * (k + 1) / n);
    c.beginPath(); c.moveTo(...pontos[k]); c.lineTo(...pontos[k + 1]); c.stroke();
  }
  c.globalAlpha = some;
  if (some === 1) {
    c.fillStyle = '#141318'; c.beginPath(); c.arc(x, y, 11 * E, 0, VOLTA); c.fill();
    anel(c, x, y, 11 * E, tinta, 2 * E); icone(c, ICONE[tipo], x, y, 13 * E);
    texto(c, quem, x, y - 16 * E, 13 * E);
  }
  c.globalAlpha = 1;
}

/** C4 no chão: caída (laranja) ou plantada (vermelha, piscando cada vez mais rápido). */
export function c4(c, { x, y, E, t = null, tempo = 40, desarme = null, desarmada = false }) {
  const plantada = t !== null, tinta = desarmada ? '#4da3ff' : plantada ? '#ff4d4d' : '#ffb13d', r = 13 * E;
  if (plantada && !desarmada && t < tempo) {
    // integral do ritmo: a frequência sobe de 1 para 5 batidas por segundo
    const batida = (t + 2 * t * t / tempo) % 1;
    c.globalAlpha = 1 - batida; anel(c, x, y, r + 22 * E * batida, tinta, 3 * E); c.globalAlpha = 1;
  }
  c.fillStyle = '#141318e6'; c.beginPath(); c.arc(x, y, r, 0, VOLTA); c.fill();
  anel(c, x, y, r, plantada ? `${tinta}55` : tinta, 3 * E);
  if (plantada) anel(c, x, y, r, tinta, 3 * E, 0, desarmada ? 1 : entre(1 - t / tempo, 0, 1));
  if (desarme !== null) anel(c, x, y, r + 5 * E, '#4da3ff', 4 * E, 0, entre(desarme, 0, 1));
  icone(c, 'c4', x, y, 15 * E);
}
export function explodirC4(c, x, y, R, t) {
  const f = entre(t / 2, 0, 1), abre = suave(f * 1.6);
  c.globalAlpha = (1 - f) * .9; carimbo(c, explosao(), x, y, R * abre);
  anel(c, x, y, R * abre, '#ffd9a0', 5);
  c.globalAlpha = 1;
}

export function morto(c, x, y, tinta, R, forca) {
  const d = 6 * R;
  c.globalAlpha = forca; c.lineCap = 'round';
  for (const [cor, largura] of [['#0b0a0e', 6 * R], [tinta, 3 * R]]) {
    c.strokeStyle = cor; c.lineWidth = largura;
    c.beginPath(); c.moveTo(x - d, y - d); c.lineTo(x + d, y + d); c.moveTo(x + d, y - d); c.lineTo(x - d, y + d); c.stroke();
  }
  c.lineCap = 'butt'; c.globalAlpha = 1;
}

/** Jogador: cone de visão, corpo na cor do time, seta para onde olha e anel de vida. `cego`: quanto falta da flash, de 1 a 0. */
export function jogador(c, { x, y, a, tinta, vida, sou, outroAndar, embaixo, atirando, ferido, comC4, arma, nomeArma, nome, seguido, cego, R, E, L }) {
  const r = 11 * R, dx = Math.cos(a), dy = Math.sin(a);
  if (cego) { c.globalAlpha = .4 + .6 * cego; carimbo(c, clarao(), x, y, 30 * R); c.globalAlpha = 1; }
  c.save(); c.translate(x, y); c.rotate(a);
  const luz = c.createRadialGradient(0, 0, r, 0, 0, 62 * L);
  luz.addColorStop(0, `${tinta}70`); luz.addColorStop(1, `${tinta}00`);
  c.fillStyle = luz; c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, 62 * L, -.5, .5); c.fill();
  if (atirando) {
    const tiro = c.createLinearGradient(r, 0, 130 * L, 0);
    tiro.addColorStop(0, '#fff6b8'); tiro.addColorStop(1, '#fff27a00');
    c.strokeStyle = tiro; c.lineWidth = 3 * R; c.beginPath(); c.moveTo(r, 0); c.lineTo(130 * L, 0); c.stroke();
    c.drawImage(clarao(), r - 2 * R, -11 * R, 22 * R, 22 * R);
  }
  // seta
  c.fillStyle = sou ? '#fff' : tinta; c.strokeStyle = '#0b0a0e'; c.lineWidth = 2 * R; c.lineJoin = 'round';
  c.beginPath(); c.moveTo(r + 9 * R, 0); c.lineTo(r - 1 * R, -7 * R); c.lineTo(r - 1 * R, 7 * R); c.closePath(); c.stroke(); c.fill();
  c.restore();

  c.fillStyle = '#0b0a0e'; c.beginPath(); c.arc(x, y, r + 3 * R, 0, VOLTA); c.fill();
  if (sou) anel(c, x, y, r + 5 * R, '#fff', 2.5 * R);
  if (seguido) anel(c, x, y, r + 10 * R, '#ff7a45', 3 * R);
  if (cego) {  // por fora dos outros aros, para não se confundir com o seu, que também é branco
    const fora = r + (seguido ? 15 : 10.5) * R;
    anel(c, x, y, fora, '#0b0a0e', 6 * R); anel(c, x, y, fora, '#fff', 4 * R, 1 - cego, 1);
  }
  c.fillStyle = tinta; c.beginPath(); c.arc(x, y, r - 1.5 * R, 0, VOLTA); c.fill();
  c.fillStyle = outroAndar ? '#0b0a0eaa' : '#ffffff30';  // quem está em outro andar escurece
  c.beginPath(); c.arc(x - dx * R, y - dy * R - (outroAndar ? 0 : 3 * R), outroAndar ? r - 1.5 * R : r * .5, 0, VOLTA); c.fill();
  anel(c, x, y, r + .75 * R, vida > 50 ? '#4ade80' : vida > 20 ? '#facc15' : '#f87171', 3 * R, 0, vida / 100);
  if (embaixo) {  // selo no canto de cima: não cobre a vida nem o número
    const bx = x - 12 * R, by = y - 12 * R, s = 4 * R;
    c.fillStyle = '#fff'; c.beginPath(); c.arc(bx, by, 7.5 * R, 0, VOLTA); c.fill();
    anel(c, bx, by, 7.5 * R, '#0b0a0e', 1.5 * R);
    c.fillStyle = '#0b0a0e'; c.beginPath(); c.moveTo(bx - s, by - s * .6); c.lineTo(bx + s, by - s * .6); c.lineTo(bx, by + s); c.closePath(); c.fill();
  }
  if (ferido) { c.globalAlpha = .55; c.fillStyle = '#ff2d2d'; c.beginPath(); c.arc(x, y, r + 3 * R, 0, VOLTA); c.fill(); c.globalAlpha = 1; }
  if (comC4) {
    const bx = x + 12 * R, by = y + 12 * R;
    c.fillStyle = '#ffb13d'; c.beginPath(); c.arc(bx, by, 7.5 * R, 0, VOLTA); c.fill();
    anel(c, bx, by, 7.5 * R, '#0b0a0e', 1.5 * R); icone(c, 'c4', bx, by, 10 * R);
  }
  const topo = y - r - 9 * R;
  if (!icone(c, arma, x, topo - 6 * E, 13 * E)) texto(c, nomeArma, x, topo - 2 * E, 11 * E);
  texto(c, nome, x, topo - 16 * E, 15 * E);
}
