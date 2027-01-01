// Radar: aba Mapa (duelos agrupados por lugar) e os recortes usados nos cartões de lances.
import { cor, dataHora, esc, ler, lugar, media, metros, relogio, qtd } from './util.js';
import { imagem, interno } from './armas.js';
import { recolhido } from './blocos.js';

export const TAMANHO = 1024;  // lado da imagem do radar
const imagens = {};
export function imagemDoMapa(nome) {
  return imagens[nome] ??= new Promise((ok, falhou) => {
    const img = new Image();
    img.onload = () => ok(img);
    img.onerror = () => { delete imagens[nome]; falhou(new Error('Não consegui baixar a imagem do mapa.')); };
    img.src = `/mapas/${nome}.png`;
  });
}
export const projetar = ({ x, y, escala }) => [px => (px - x) / escala, py => (y - py) / escala];

// de onde o jogador estava até o adversário: verde se matou, vermelho se morreu
function duelo(c, d, X, Y, k, forca = 1) {
  if (d.pos[0] === null || d.pos_rival[0] === null) return;
  const [x, y, a, b] = [X(d.pos[0]), Y(d.pos[1]), X(d.pos_rival[0]), Y(d.pos_rival[1])], tinta = cor(d.matou ? 'bom' : 'ruim');
  c.globalAlpha = forca; c.lineCap = 'round';
  for (const [t, l] of [['#000', 5 * k], [tinta, 2.5 * k]]) { c.strokeStyle = t; c.lineWidth = l; c.beginPath(); c.moveTo(x, y); c.lineTo(a, b); c.stroke(); }
  c.fillStyle = '#0b0a0e'; c.beginPath(); c.arc(a, b, 6 * k, 0, 7); c.fill();
  c.strokeStyle = tinta; c.lineWidth = 2 * k; c.stroke();
  c.fillStyle = tinta; c.strokeStyle = '#fff'; c.beginPath(); c.arc(x, y, 7 * k, 0, 7); c.fill(); c.stroke();
  c.globalAlpha = 1;
}

/** Recorte do radar em volta dos duelos, para os cartões. */
export async function recorte(tela, p, duelos) {
  const pts = duelos.flatMap(d => [d.pos, d.pos_rival]).filter(q => q && q[0] !== null);
  if (!pts.length) return;
  const { corte } = p.radar, [X, Y] = projetar(p.radar), baixo = corte !== null && media(pts.map(q => q[2])) < corte;
  const img = await imagemDoMapa(baixo ? `${p.mapa}_lower` : p.mapa), c = tela.getContext('2d');
  const xs = pts.map(q => X(q[0])), ys = pts.map(q => Y(q[1])), prop = tela.width / tela.height;
  const w = Math.max(200, Math.max(...xs) - Math.min(...xs) + 80, (Math.max(...ys) - Math.min(...ys) + 80) * prop), k = tela.width / w;
  c.setTransform(k, 0, 0, k, tela.width / 2 - k * (Math.max(...xs) + Math.min(...xs)) / 2, tela.height / 2 - k * (Math.max(...ys) + Math.min(...ys)) / 2);
  c.drawImage(img, 0, 0, TAMANHO, TAMANHO);
  for (const d of duelos) duelo(c, d, X, Y, Math.min(1.1, 1.3 / k));
}

// ---- aba Mapa

const FAIXAS = [['De perto', 0, 10], ['A média distância', 10, 20], ['De longe', 20, Infinity]];
const filtros = { escopo: 'mapa', lado: 0, ver: 'tudo', bomba: 'tudo', compra: '' };  // valem enquanto o app está aberto
const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
const conta = lista => { const k = lista.filter(d => d.matou).length; return [k, lista.length - k]; };

function porLugar(duelos) {
  const zonas = Object.entries(Object.groupBy(duelos.filter(d => d.lugar && d.pos[0] !== null), d => d.lugar)).map(([nome, lista]) => {
    const [k, m] = conta(lista), mortes = lista.filter(d => !d.matou);
    return { nome, lista, k, m, saldo: k - m, pos: [0, 1, 2].map(i => media(lista.map(d => d.pos[i]))),
      primeiras: mortes.filter(d => d.abertura).length, trocadas: mortes.filter(d => d.troca).length };
  });
  return zonas.sort((a, b) => b.lista.length - a.lista.length || a.nome.localeCompare(b.nome));
}

// o que dá para concluir dos duelos filtrados: [tipo, texto]
function leitura(duelos, zonas, mapa) {
  const saida = [], mortes = duelos.filter(d => !d.matou), [K, M] = conta(duelos);
  const pior = zonas.filter(z => z.m >= 3 && z.saldo < 0).sort((a, b) => a.saldo - b.saldo)[0], melhor = zonas.filter(z => z.k >= 3 && z.saldo > 0).sort((a, b) => b.saldo - a.saldo)[0];
  if (pior) {
    const de = Object.entries(Object.groupBy(pior.lista.filter(d => !d.matou && d.lugar_rival), d => d.lugar_rival)).sort((a, b) => b[1].length - a[1].length)[0];
    saida.push(['ruim', `Pior lugar: ${lugar(pior.nome, mapa)}, ${qtd(pior.k, 'kill')} e ${qtd(pior.m, 'morte')}.${de && de[1].length > 1 ? ` Em ${de[1].length} dessas mortes, o tiro veio ${de[0] === pior.nome ? 'desse mesmo lugar' : `deste ponto: ${lugar(de[0], mapa)}`}.` : ''}`]);
  }
  if (melhor) saida.push(['bom', `Melhor lugar: ${lugar(melhor.nome, mapa)}, ${qtd(melhor.k, 'kill')} e ${qtd(melhor.m, 'morte')}.`]);
  const porFaixa = FAIXAS.map(([nome, de, ate]) => [nome, ...conta(duelos.filter(d => { const m = metros(d.pos, d.pos_rival); return m !== null && m >= de && m < ate; }))]).filter(f => f[1] + f[2] >= 5);
  const fraca = porFaixa.sort((a, b) => a[1] / (a[1] + a[2]) - b[1] / (b[1] + b[2]))[0];
  if (fraca && K + M && fraca[1] / (fraca[1] + fraca[2]) < K / (K + M) - .1) saida.push(['ruim', `${fraca[0]}, você ganha só ${fraca[1]} de ${fraca[1] + fraca[2]} duelos, contra ${pct(K, K + M)}% no total.`]);
  const sozinho = mortes.filter(d => !d.troca).length;
  if (M >= 5) saida.push([sozinho / M > .8 ? 'ruim' : '', `${sozinho} de ${M} mortes não foram vingadas: ninguém matou o assassino em até 5 s.`]);
  const arma = Object.entries(Object.groupBy(mortes, d => d.arma)).sort((a, b) => b[1].length - a[1].length)[0];
  if (arma && arma[1].length >= 4 && interno(arma[0]) === 'awp') saida.push(['ruim', `A AWP foi a arma que mais matou você: ${arma[1].length} de ${M}. Não repita o mesmo ângulo contra ela.`]);
  return saida;
}

export async function montarMapa(raiz, { p, eu, id }) {
  const { corte } = p.radar, [X, Y] = projetar(p.radar);
  const niveis = corte === null ? [[p.mapa, '', () => true]]
    : [[p.mapa, 'Andar de cima', z => z >= corte], [`${p.mapa}_lower`, 'Andar de baixo', z => z < corte]];
  raiz.innerHTML = '<div class="espera">Juntando seus duelos neste mapa...</div>';
  const espera = raiz.firstChild, todos = await ler('duelos', { mapa: p.mapa, jogador: eu.sid });
  if (espera.parentNode !== raiz) return;  // o usuário já foi para outra tela
  const partidas = new Set(todos.map(d => d.demo)).size, opcao = (grupo, valor, texto) => `<label><input type="radio" name="${grupo}" value="${valor}"${String(filtros[grupo]) === String(valor) ? ' checked' : ''}> ${texto}</label>`;
  raiz.innerHTML = `<div class="filtros"><div class="modos" role="group" aria-label="Partidas">${opcao('escopo', 'partida', 'Esta partida')}${opcao('escopo', 'mapa', `Todas neste mapa (${partidas})`)}</div>
      <div class="modos" role="group" aria-label="Lado">${opcao('lado', 0, 'TR e CT')}${opcao('lado', 2, 'TR')}${opcao('lado', 3, 'CT')}</div>
      <div class="modos" role="group" aria-label="Mostrar">${opcao('ver', 'tudo', 'Tudo')}${opcao('ver', 'kills', 'Suas kills')}${opcao('ver', 'mortes', 'Suas mortes')}</div>
      <div class="modos" role="group" aria-label="Bomba">${opcao('bomba', 'tudo', 'Round todo')}${opcao('bomba', 'antes', 'Antes da C4')}${opcao('bomba', 'depois', 'C4 plantada')}</div>
      <label class="campo">Compra do round<select name="compra">${[['', 'Todas'], ['Pistol', 'Pistola'], ['Eco', 'Eco'], ['Forçado', 'Forçada'], ['Completa', 'Completa']].map(([k, nome]) =>
    `<option value="${k}"${k === filtros.compra ? ' selected' : ''}>${nome}</option>`).join('')}</select></label></div>
    <div data-e="leitura"></div><div class="mapa-duelos"><div class="mapas">${niveis.map(n =>
    `<figure>${n[1] && `<figcaption class="rot">${n[1]}</figcaption>`}<canvas width="${TAMANHO}" height="${TAMANHO}"></canvas></figure>`).join('')}</div><div data-e="lista"></div></div>`;
  const e = Object.fromEntries([...raiz.querySelectorAll('[data-e]')].map(x => [x.dataset.e, x])), telas = [...raiz.querySelectorAll('canvas')];
  let zonas = [], escolhida = null;

  function desenhar() {
    niveis.forEach(async ([nome, , pertence], i) => {
      try {
        const img = await imagemDoMapa(nome), c = telas[i].getContext('2d');
        c.clearRect(0, 0, TAMANHO, TAMANHO);
        c.globalAlpha = .75; c.drawImage(img, 0, 0, TAMANHO, TAMANHO); c.globalAlpha = 1;
        const k = escalaDe(telas[i]);
        const daqui = zonas.filter(z => pertence(z.pos[2])), aberta = daqui.find(z => z.nome === escolhida);
        if (aberta) for (const d of aberta.lista) duelo(c, d, X, Y, 1.2, .9);
        c.textAlign = 'center'; c.textBaseline = 'middle';
        for (const z of daqui) {
          if (aberta && z !== aberta) continue;
          const x = X(z.pos[0]), y = Y(z.pos[1]), r = raio(z) * ampliar(k);
          if (!aberta) {
            c.fillStyle = tinta(z); c.globalAlpha = .55; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
            c.globalAlpha = 1; c.strokeStyle = tinta(z); c.lineWidth = 3; c.stroke();
          }
          const texto = (s, ty, corpo) => { c.font = `800 ${corpo}px "Segoe UI", sans-serif`; c.lineWidth = 5; c.strokeStyle = '#000'; c.lineJoin = 'round'; c.strokeText(s, x, ty); c.fillStyle = '#fff'; c.fillText(s, x, ty); };
          if (!aberta) { texto(`${z.k}–${z.m}`, y, Math.max(22, 14 * k)); if (z.lista.length > 2) texto(lugar(z.nome, p.mapa), y + r + 8 * k, Math.max(17, 13 * k)); }
        }
      } catch (erro) { telas[i].insertAdjacentHTML('beforebegin', `<p class="nota erro">${esc(erro.message)}</p>`); }
    });
  }
  // o desenho tem 1024 pontos de lado e encolhe para caber: as letras crescem na mesma medida, para ninguém ler menos de 13 px
  const escalaDe = tela => TAMANHO / (tela.clientWidth || TAMANHO), ampliar = k => Math.max(1, Math.min(1.6, k / 1.4));
  const raio = z => 18 + 5 * Math.sqrt(z.lista.length), tinta = z => cor(z.saldo > 0 ? 'bom' : z.saldo < 0 ? 'ruim' : 'medio');

  function listar() {
    const z = zonas.find(x => x.nome === escolhida), total = zonas.reduce((s, x) => s + x.lista.length, 0);
    if (!z) {
      const botao = x => `<button class="zona" data-zona="${esc(x.nome)}"><b>${esc(lugar(x.nome, p.mapa))}</b><span><b class="bom">${x.k}</b> – <b class="ruim">${x.m}</b></span>
        <div class="divisao"><i style="width:${pct(x.k, x.lista.length)}%"></i></div><small>${[total > 4 && `${pct(x.lista.length, total)}% dos seus duelos`, x.primeiras && `primeira morte do round: ${x.primeiras}x`, x.m && `mortes vingadas: ${x.trocadas} de ${x.m}`].filter(Boolean).join(' · ')}</small></button>`;
      // um ou dois duelos num lugar não dizem nada: ficam recolhidos
      const principais = zonas.slice(0, 6), resto = zonas.slice(6);
      e.lista.innerHTML = zonas.length ? `<h3>Seus duelos por lugar</h3>${principais.map(botao).join('')}${recolhido('lugares', `Outros lugares (${resto.length})`, resto.map(botao).join(''))}
        <p class="nota">Lugar onde você estava em cada duelo: kills – mortes. Clique para ver um por um.</p>` : '<p class="nota">Nenhum duelo com esses filtros.</p>';
      return;
    }
    e.lista.innerHTML = `<button data-zona="">← Todos os lugares</button><h3 style="margin-top:12px">${esc(lugar(z.nome, p.mapa))} · <span class="bom">${z.k}</span> – <span class="ruim">${z.m}</span></h3>${
      z.lista.toSorted((a, b) => b.data - a.data || a.round - b.round || a.seg - b.seg).map(d => { const m = metros(d.pos, d.pos_rival); return `<div class="duelo-linha ${d.matou ? 'bom' : 'ruim'}">
        <span><b>${d.matou ? 'Matou' : 'Morreu para'} ${esc(d.rival)}</b> ${imagem(interno(d.arma), d.arma)}${d.hs ? imagem('headshot', 'headshot') : ''}<small>${d.demo === id ? '' : `${dataHora(d.data).slice(0, 5)} · `}Round ${d.round + 1}, ${relogio(d.seg)}${
        d.lugar_rival ? ` · adversário em ${esc(lugar(d.lugar_rival, p.mapa))}` : ''}${m === null ? '' : ` · ${Math.round(m)} m`}${d.abertura ? ' · primeiro duelo do round' : ''}${!d.matou && d.troca ? ' · morte vingada' : ''}</small></span>
        ${d.demo === id ? `<button data-replay="${d.round}" data-seg="${d.seg}" title="Ver no replay 2D" aria-label="Ver no replay 2D">▶</button>` : ''}</div>`; }).join('')}`;
  }
  function filtrar() {
    const base = todos.filter(d => (filtros.escopo === 'mapa' || d.demo === id) && (!filtros.lado || d.lado === filtros.lado)
      && (filtros.bomba === 'tudo' || d.plantada === (filtros.bomba === 'depois')) && (!filtros.compra || d.compra === filtros.compra));
    const vistos = base.filter(d => filtros.ver === 'tudo' || d.matou === (filtros.ver === 'kills'));
    zonas = porLugar(vistos);
    if (!zonas.some(z => z.nome === escolhida)) escolhida = null;
    e.leitura.innerHTML = leitura(base, porLugar(base), p.mapa).map(([tipo, texto]) => `<div class="fala ${tipo}">${esc(texto)}</div>`).join('') || '<p class="nota">Poucos duelos para tirar conclusões.</p>';
    listar(); desenhar();
  }
  const escolher = nome => { escolhida = nome || null; listar(); desenhar(); };
  raiz.querySelector('.filtros').onchange = ev => { filtros[ev.target.name] = ev.target.name === 'lado' ? +ev.target.value : ev.target.value; filtrar(); };
  e.lista.onclick = ev => { const b = ev.target.closest('[data-zona]'); if (b) escolher(b.dataset.zona); };
  telas.forEach((tela, i) => { tela.onclick = ev => {
    if (escolhida) { escolher(null); return; }
    const c = tela.getBoundingClientRect(), x = (ev.clientX - c.left) * TAMANHO / c.width, y = (ev.clientY - c.top) * TAMANHO / c.height;
    const perto = zonas.filter(z => niveis[i][2](z.pos[2])).map(z => [Math.hypot(X(z.pos[0]) - x, Y(z.pos[1]) - y) - raio(z) * ampliar(escalaDe(tela)), z.nome]).sort((a, b) => a[0] - b[0])[0];
    if (perto && perto[0] < 0) escolher(perto[1]);
  }; });
  filtrar();
  let largura = telas[0].clientWidth;
  const vigia = new ResizeObserver(() => {
    if (!telas[0].isConnected) { vigia.disconnect(); return; }
    if (telas[0].clientWidth !== largura) { largura = telas[0].clientWidth; desenhar(); }
  });
  vigia.observe(telas[0]);
}
