// Tela Configurações: o minimapa em que o jogador troca o nome dos lugares e desenha as regiões.
import { montarChao } from './chao.js';
import { cor, esc, fundoDoMapa, ler, LUGARES, mandar, nomeMapa } from './util.js';
import { esquecerNumeros } from './termos.js';

const MAXIMO = 24;  // letras no nome de um lugar (o mesmo de motor/lugares.py)

export async function carregarNomes() {
  const novos = await ler('lugares');
  for (const k of Object.keys(LUGARES)) delete LUGARES[k];
  Object.assign(LUGARES, novos);
}

/** Afasta as etiquetas que se cobrem. Caixa: { x, y } do centro, { w, h } e { px, py } do lugar. Muda x e y. */
export function afastar(caixas, largura, altura) {
  for (let volta = 0; volta < 300; volta++) {
    let mexeu = false;
    for (let i = 0; i < caixas.length; i++) for (let j = i + 1; j < caixas.length; j++) {
      const a = caixas[i], b = caixas[j], fx = (a.w + b.w) / 2 + 3 - Math.abs(a.x - b.x), fy = (a.h + b.h) / 2 + 3 - Math.abs(a.y - b.y);
      if (fx <= 0 || fy <= 0) continue;
      mexeu = true;
      // pelo lado mais curto; na vertical quase sempre, porque a etiqueta é larga e baixa
      if (fy <= fx) { const s = (a.y - b.y || i - j) > 0 ? 1 : -1; a.y += s * fy / 2; b.y -= s * fy / 2; }
      else { const s = (a.x - b.x || i - j) > 0 ? 1 : -1; a.x += s * fx / 2; b.x -= s * fx / 2; }
    }
    for (const c of caixas) {
      c.x = Math.min(largura - c.w / 2, Math.max(c.w / 2, c.x));
      c.y = Math.min(altura - c.h / 2, Math.max(c.h / 2, c.y));
    }
    if (!mexeu) return;
  }
}

/** `raiz` recebe a escolha do mapa e o minimapa. `inicial`: mapa aberto primeiro; `aoMudar`: depois de cada troca de nome. */
export async function montarNomes(raiz, { inicial, aoMudar }) {
  let dados = null, chao = null, editando = null, certeza = false, vez = 0;
  let desenho = null;  // { lugar, nome, celulas (chaves), embaixo, tirar, antes } enquanto se desenha uma região
  let mapa = inicial;

  const figura = (n, i) => `<figure>${n[1] && `<figcaption class="rot">${n[1]}</figcaption>`}<div class="mapa-nomes" data-nivel="${i}"><img src="/mapas/${n[0]}.png" alt="" draggable="false"><canvas></canvas><svg aria-hidden="true"></svg>${
    dados.lugares.filter(l => n[2](l.pos[2])).map(l => `<button type="button" class="nome-lugar ${l.criado || l.desenhado || l.nome !== l.padrao ? 'trocado' : ''} ${chao.lugarDeBaixo(l.id) ? 'por-baixo' : ''}" data-lugar="${esc(l.id)}" title="Mudar o nome, a área ou apagar">${esc(l.nome)}</button>`).join('')}</div></figure>`;
  const niveis = () => { const { corte } = dados.radar; return corte === null ? [[mapa, '', () => true]]
    : [[mapa, 'Andar de cima', z => z >= corte], [`${mapa}_lower`, 'Andar de baixo', z => z < corte]]; };

  function desenhar() {
    const trocados = dados.lugares.filter(l => !l.criado && l.nome !== l.padrao).length;
    raiz.innerHTML = `${desenho ? '' : `<div class="escolha-mapa" role="group" aria-label="Mapa">${dados.mapas.map(m =>
      `<button type="button" data-de-mapa="${esc(m)}" class="com-mapa" style="${fundoDoMapa(m)}" aria-pressed="${m === mapa}"><b>${esc(nomeMapa(m))}</b></button>`).join('')}</div>`}
      ${desenho ? '<div class="painel-desenho" data-e="desenho"></div>' : `<div class="entre"><p class="nota" style="margin:0">Clique num nome para mudar o nome, mudar a área ou apagar o lugar. Borda colorida: você mudou. Borda tracejada: fica embaixo de outro lugar.</p><button type="button" class="principal" data-nova>Desenhar uma região nova</button></div>
      <div class="entre">${trocados
      ? certeza ? `<span class="botoes"><button type="button" class="principal" data-restaurar="sim">${trocados === 1 ? 'Voltar 1 nome ao padrão' : `Voltar ${trocados} nomes ao padrão`}</button><button type="button" data-restaurar="nao">Cancelar</button></span>`
        : '<button type="button" data-restaurar="">Usar os nomes padrão neste mapa</button>' : ''}</div>
      ${dados.apagados.length ? `<div class="botoes apagados"><span class="nota">Apagados (clique para trazer de volta):</span>${dados.apagados.map(l => `<button type="button" data-trazer="${esc(l.id)}">${esc(l.nome)}</button>`).join('')}</div>` : ''}`}
      <p class="nota erro" data-e="aviso" role="status"></p><div class="mapas-nomes ${desenho ? 'desenhando' : ''}">${niveis().map(figura).join('')}</div>`;
    for (const img of raiz.querySelectorAll('.mapa-nomes img')) img.onerror = () => { img.hidden = true; avisar('Não consegui baixar a imagem deste mapa. Você ainda pode mudar os nomes.'); };
    if (desenho) { painelDoDesenho(); raiz.querySelectorAll('.mapa-nomes').forEach(ligarDesenho); }
    arrumar();
    pintar();
  }
  const avisar = texto => { const a = raiz.querySelector('[data-e="aviso"]'); if (a) a.textContent = texto; };

  /** Põe cada nome no seu lugar e liga por uma linha os que precisaram se afastar. */
  function arrumar() {
    for (const area of raiz.querySelectorAll('.mapa-nomes')) {
      const L = area.clientWidth;
      if (!L) continue;
      const { x, y, escala } = dados.radar, k = L / 1024, botoes = [...area.querySelectorAll('.nome-lugar')];
      const caixas = botoes.map(b => {
        const { pos } = dados.lugares.find(l => l.id === b.dataset.lugar), px = (pos[0] - x) / escala * k, py = (y - pos[1]) / escala * k;
        return { b, px, py, x: px, y: py, w: b.offsetWidth, h: b.offsetHeight };
      });
      afastar(caixas, L, L);
      for (const c of caixas) { c.b.style.left = `${c.x}px`; c.b.style.top = `${c.y}px`; }
      const s = area.querySelector('svg');
      s.setAttribute('viewBox', `0 0 ${L} ${L}`);
      s.innerHTML = caixas.filter(c => Math.abs(c.x - c.px) > c.w / 2 || Math.abs(c.y - c.py) > c.h / 2).map(c =>
        `<line x1="${c.px}" y1="${c.py}" x2="${c.x}" y2="${c.y}"/><circle cx="${c.px}" cy="${c.py}" r="3"/>`).join('');
    }
  }

  // ---- a área dos lugares

  /** Pinta a região que está sendo desenhada ou, fora do desenho, a do lugar `id`. */
  function pintar(id = null, traco = null) {
    const chaves = desenho ? desenho.celulas : new Set(id ? chao.doLugar(id).map(q => q.chave) : []);
    for (const area of raiz.querySelectorAll('.mapa-nomes')) {
      const tela = area.querySelector('canvas'), L = area.clientWidth, d = window.devicePixelRatio || 1, nivel = +area.dataset.nivel;
      if (!L) continue;
      tela.width = tela.height = Math.round(L * d);
      const c = tela.getContext('2d'), { x, y, escala } = dados.radar, k = L * d / 1024 / escala, lado = chao.passo * k;
      const quadro = q => [(q.cx * chao.passo - x) * k, (y - (q.cy + 1) * chao.passo) * k];
      const daqui = [...chao.pisos.values()].filter(q => q.nivel === nivel);
      if (desenho?.embaixo) {  // onde há algo embaixo
        c.fillStyle = '#ffffff3d';
        for (const q of daqui) if (q.coberto) c.fillRect(...quadro(q), lado + .5, lado + .5);
      }
      const minhas = daqui.filter(q => chaves.has(q.chave)), tem = new Set(minhas.map(q => `${q.cx},${q.cy}`));
      c.fillStyle = c.strokeStyle = cor('destaque'); c.lineWidth = 2 * d; c.globalAlpha = .4;
      for (const q of minhas) c.fillRect(...quadro(q), lado + .5, lado + .5);
      c.globalAlpha = 1; c.beginPath();
      for (const q of minhas) {  // só as beiradas
        const [a, b] = quadro(q), f = a + lado, g = b + lado;
        if (!tem.has(`${q.cx - 1},${q.cy}`)) { c.moveTo(a, b); c.lineTo(a, g); }
        if (!tem.has(`${q.cx + 1},${q.cy}`)) { c.moveTo(f, b); c.lineTo(f, g); }
        if (!tem.has(`${q.cx},${q.cy + 1}`)) { c.moveTo(a, b); c.lineTo(f, b); }
        if (!tem.has(`${q.cx},${q.cy - 1}`)) { c.moveTo(a, g); c.lineTo(f, g); }
      }
      c.stroke();
      if (traco?.nivel === nivel) {
        c.strokeStyle = '#fff'; c.setLineDash([6 * d, 4 * d]); c.beginPath();
        traco.pontos.forEach(([a, b], i) => c[i ? 'lineTo' : 'moveTo']((a - x) * k, (y - b) * k));
        c.stroke();
      }
    }
  }

  function comecarDesenho(lugar) {
    const l = lugar && dados.lugares.find(q => q.id === lugar);
    fechar(false);
    desenho = { lugar, nome: l?.nome || '', celulas: new Set(l ? chao.doLugar(lugar).map(q => q.chave) : []), embaixo: Boolean(l) && chao.lugarDeBaixo(lugar), tirar: false, antes: [] };
    desenhar();
  }
  const pararDesenho = () => { desenho = null; desenhar(); };
  function painelDoDesenho() {
    const p = raiz.querySelector('[data-e="desenho"]'), botao = (campo, valor, texto) => `<button type="button" data-${campo}="${valor}" aria-pressed="${desenho[campo] === Boolean(valor)}">${texto}</button>`;
    const temBaixo = niveis().some((_, i) => chao.temBaixo(i));
    p.innerHTML = `<h4>${desenho.lugar ? `Mudar a área: ${esc(desenho.nome)}` : 'Região nova'}</h4>
      <p class="nota">Segure o botão do mouse e contorne a região. Não precisa caprichar: ao soltar, o aplicativo ajusta o desenho ao chão do mapa. Dá para somar vários contornos.</p>
      <div class="opcoes-desenho"><label class="campo">Nome da região <input type="text" data-e="nome" maxlength="${MAXIMO}" value="${esc(desenho.nome)}" autocomplete="off" spellcheck="false"></label>
      <div class="escolha" role="group" aria-label="O que o contorno faz">${botao('tirar', 0, 'Somar')}${botao('tirar', 1, 'Tirar')}</div>
      ${temBaixo ? `<div class="escolha" role="group" aria-label="Piso">${botao('embaixo', 0, 'Piso de cima')}${botao('embaixo', 1, 'Piso de baixo')}</div>` : ''}
      <button type="button" data-desfazer ${desenho.antes.length ? '' : 'disabled'}>Desfazer</button><button type="button" data-limpar ${desenho.celulas.size ? '' : 'disabled'}>Limpar tudo</button></div>
      ${desenho.embaixo ? '<p class="nota">Em claro está onde há um lugar embaixo de outro.</p>' : ''}
      <div class="botoes"><button type="button" class="principal" data-guardar ${desenho.celulas.size ? '' : 'disabled'}>Salvar região</button><button type="button" data-parar>Cancelar</button></div>`;
    const campo = p.querySelector('[data-e="nome"]');
    campo.oninput = () => { desenho.nome = campo.value; };
  }

  function ligarDesenho(area) {
    const nivel = +area.dataset.nivel, tela = area.querySelector('canvas');
    let pontos = null;
    const ponto = ev => { const r = area.getBoundingClientRect(), { x, y, escala } = dados.radar, k = 1024 / r.width * escala; return [x + (ev.clientX - r.left) * k, y - (ev.clientY - r.top) * k]; };
    tela.onpointerdown = ev => { if (ev.button) return; ev.preventDefault(); tela.setPointerCapture?.(ev.pointerId); avisar(''); pontos = [ponto(ev)]; };
    tela.onpointermove = ev => { if (pontos) { pontos.push(ponto(ev)); pintar(null, { nivel, pontos }); } };
    tela.onpointercancel = () => { pontos = null; pintar(); };
    tela.onpointerup = () => {
      if (!pontos) return;
      const { embaixo, tirar, celulas } = desenho, achadas = chao.encaixar(pontos, { nivel, embaixo });
      pontos = null;
      if (!achadas.length) avisar(embaixo ? 'Aí não há um piso embaixo de outro. Contorne uma das partes claras ou escolha "Piso de cima".' : 'Contorne uma parte do chão do mapa.');
      else {
        desenho.antes.push(celulas);
        desenho.celulas = new Set(celulas);
        for (const q of achadas) desenho.celulas[tirar ? 'delete' : 'add'](q.chave);
        painelDoDesenho();
      }
      pintar();
    };
  }
  async function guardarDesenho() {
    if (!desenho.nome.trim()) { avisar('Dê um nome para a região.'); raiz.querySelector('[data-e="nome"]').focus(); return; }
    const { lugar, nome } = desenho;
    await mandar('regiao', { mapa, lugar, nome, celulas: [...desenho.celulas].map(k => k.split(',').map(Number)) });
    desenho = null;
    await mudou();
  }

  function fechar(focar = true) {
    raiz.querySelector('.editor-lugar')?.remove();
    if (focar && editando) raiz.querySelector(`[data-lugar="${CSS.escape(editando)}"]`)?.focus();
    editando = null;
    if (!desenho) pintar();
  }
  function editar(b) {
    fechar(false);
    editando = b.dataset.lugar;
    const l = dados.lugares.find(x => x.id === editando), area = b.closest('.mapa-nomes'), largura = Math.min(270, area.clientWidth);
    const f = document.createElement('form');
    f.className = 'editor-lugar';
    f.innerHTML = `<label class="campo">Como você chama este lugar? <input type="text" maxlength="${MAXIMO}" value="${esc(l.nome)}" autocomplete="off" spellcheck="false"></label>
      <p class="nota erro" role="alert"></p><div class="botoes"><button class="principal">Salvar</button><button type="button" data-area>Mudar a área</button>${l.criado || l.nome === l.padrao ? '' : `<button type="button" data-padrao>Voltar para "${esc(l.padrao)}"</button>`}${l.desenhado && !l.criado ? '<button type="button" data-voltar data-certeza="Voltar mesmo">Voltar à área padrão</button>' : ''}<button type="button" data-apagar data-certeza="Apagar mesmo">Apagar este lugar</button><button type="button" data-cancelar>Cancelar</button></div>`;
    f.style.width = `${largura}px`;
    f.style.left = `${Math.max(0, Math.min(area.clientWidth - largura, b.offsetLeft - largura / 2))}px`;
    // na metade de baixo do mapa, abre para cima
    if (b.offsetTop > area.clientHeight / 2) f.style.bottom = `${area.clientHeight - b.offsetTop + 18}px`; else f.style.top = `${b.offsetTop + 18}px`;
    area.append(f);
    const campo = f.querySelector('input');
    f.onsubmit = ev => { ev.preventDefault(); trocar(l.id, campo.value); };
    campo.focus(); campo.select?.();
    pintar(l.id);
  }
  async function trocar(lugar, nome) {
    const f = raiz.querySelector('.editor-lugar'), botoes = [...f.querySelectorAll('button')];
    botoes.forEach(b => { b.disabled = true; });
    try {
      await mandar('nome_lugar', { mapa, lugar, nome });
      await mudou();
      raiz.querySelector(`[data-lugar="${CSS.escape(lugar)}"]`)?.focus();
    } catch (erro) { f.querySelector('.erro').textContent = erro.message; botoes.forEach(b => { b.disabled = false; }); }
  }
  async function mudou() {
    await carregarNomes();
    esquecerNumeros();
    aoMudar();
    await abrir(mapa);
  }
  async function abrir(novo) {
    const minha = ++vez, [chegou, chaoNovo] = await Promise.all([ler('posicoes', { mapa: novo }), ler('chao', { mapa: novo })]);
    if (minha !== vez) return;
    mapa = novo; dados = chegou; chao = montarChao(chaoNovo, chegou.radar.corte); desenho = null; editando = null; certeza = false;
    desenhar();
  }

  raiz.onclick = async ev => {
    const b = ev.target.closest('button'), d = b?.dataset;
    if (!b) return;
    try {
      if (d.deMapa) await abrir(d.deMapa);
      else if (d.lugar) { if (!desenho) editar(b); }
      else if ('nova' in d) comecarDesenho(null);
      else if ('area' in d) comecarDesenho(editando);
      else if ('parar' in d) pararDesenho();
      else if ('desfazer' in d) { desenho.celulas = desenho.antes.pop(); painelDoDesenho(); pintar(); }
      else if (d.tirar || d.embaixo) { const campo = d.tirar ? 'tirar' : 'embaixo'; desenho[campo] = d[campo] === '1'; painelDoDesenho(); pintar(); }
      else if ('guardar' in d) { b.disabled = true; try { await guardarDesenho(); } finally { b.disabled = false; } }
      else if ('limpar' in d) { desenho.antes.push(desenho.celulas); desenho.celulas = new Set(); painelDoDesenho(); pintar(); }
      else if (d.certeza) {  // o primeiro clique só pergunta
        const apagar = 'apagar' in d;
        if (b.textContent !== d.certeza) {
          b.textContent = d.certeza;
          if (apagar) b.closest('form').querySelector('.erro').textContent = `O chão dele passa para o lugar mais perto. ${dados.lugares.find(l => l.id === editando).criado ? 'Como foi você que criou, não dá para trazer de volta.' : 'Dá para trazer de volta depois.'}`;
        } else { await mandar(apagar ? 'regiao_apagar' : 'regiao_voltar', { mapa, lugar: editando }); await mudou(); }
      }
      else if (d.trazer) { await mandar('regiao_voltar', { mapa, lugar: d.trazer }); await mudou(); }
      else if ('cancelar' in d) fechar();
      else if ('padrao' in d) await trocar(editando, '');
      else if (d.restaurar === 'sim') { await mandar('nomes_padrao', { mapa }); await mudou(); }
      else if ('restaurar' in d) { certeza = d.restaurar === ''; desenhar(); }
    } catch (erro) { avisar(erro.message); }
  };
  raiz.onkeydown = ev => { if (ev.key === 'Escape' && editando) fechar(); };
  // passar por cima de um nome mostra a área dele
  raiz.onpointerover = ev => { if (!desenho && !editando) pintar(ev.target.closest('.nome-lugar')?.dataset.lugar); };
  await abrir(mapa);
  let largura = raiz.clientWidth;
  new ResizeObserver(() => { if (raiz.clientWidth && raiz.clientWidth !== largura) { largura = raiz.clientWidth; fechar(false); arrumar(); pintar(); } }).observe(raiz);
}
