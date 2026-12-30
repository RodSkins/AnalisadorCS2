// O chão de cada mapa em quadradinhos, com os pisos que ficam um em cima do outro e o lugar de cada um.
const CHAVE = (cx, cy, i) => `${cx},${cy},${i}`;
const DEGRAU = 45, PASSO_EM_PE = 24;  // diferença de altura entre quadradinhos ligados; folga do pé do jogador
const PULO = 72;

/** `d`: a resposta da rota `chao`. `corte`: altura que separa os andares nos mapas com duas imagens, ou null. */
export function montarChao(d, corte) {
  const { passo } = d, colunas = new Map(), pisos = new Map(), meu = new Map(), sinal = new Map();
  for (const [cx, cy, z, l] of d.celulas) {
    const c = `${cx},${cy}`, coluna = colunas.get(c) || colunas.set(c, []).get(c);
    const piso = { chave: CHAVE(cx, cy, coluna.length), cx, cy, i: coluna.length, z, padrao: d.lugares[l], nivel: corte !== null && z < corte ? 1 : 0 };
    coluna.push(piso); pisos.set(piso.chave, piso);
  }
  for (const [id, lista] of Object.entries(d.minhas)) for (const [cx, cy, i] of lista) meu.set(CHAVE(cx, cy, i), id);
  // coberto: há outro piso por cima na mesma imagem do mapa
  for (const coluna of colunas.values()) for (const q of coluna) q.coberto = coluna.some(o => o.i > q.i && o.nivel === q.nivel);

  // o chão que saiu de um lugar mudado ou apagado é do vizinho mais perto (a mesma conta de `_vizinho`, em motor/lugares.py)
  const herdado = new Map(), direto = q => meu.get(q.chave) || (d.minhas[q.padrao] ? null : q.padrao);
  const comDono = [], semDono = [];
  for (const q of pisos.values()) { const id = direto(q); if (id) comDono.push([q, id]); else semDono.push(q); }
  for (const q of semDono) {
    let menor = Infinity;
    for (const [o, id] of comDono) {
      const longe = (o.cx - q.cx) ** 2 + (o.cy - q.cy) ** 2 + ((o.z - q.z) / passo) ** 2;
      if (longe < menor && id !== q.padrao) { menor = longe; herdado.set(q.chave, id); }
    }
  }
  const dono = q => direto(q) || herdado.get(q.chave) || null;
  const doLugar = id => [...pisos.values()].filter(q => dono(q) === id);
  const passaPorBaixo = l => l.filter(q => q.coberto).length >= l.length * .15;
  /** O lugar passa por baixo de outro? Vale para ele todo, para a marca não piscar no meio do caminho. */
  function lugarDeBaixo(id) {
    if (!id) return false;
    if (!sinal.has(id)) { sinal.set(id, passaPorBaixo(doLugar(id))); }
    return sinal.get(id);
  }
  function piso(x, y, z) {
    const cx = Math.floor(x / passo), cy = Math.floor(y / passo);
    let perto = null, menor = Infinity, beirada = null, menorBeirada = Infinity;
    for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) {
      const coluna = colunas.get(`${cx + a},${cy + b}`), longe = a * a + b * b;
      if (!coluna) continue;
      if (longe < menor) { menor = longe; perto = coluna; }
      const junto = longe < menorBeirada && coluna.find(q => Math.abs(q.z - z) <= PASSO_EM_PE);
      if (junto) { menorBeirada = longe; beirada = junto; }
    }
    const achado = perto && (perto.findLast(q => q.z <= z + PASSO_EM_PE) || perto[0]);
    // mais alto que um pulo: está na beirada de um piso vizinho, e não no chão lá de baixo
    return achado && z - achado.z > PULO && beirada || achado;
  }

  /** Ajusta um contorno feito à mão ao chão do mapa: fica só o piso pedido, ligado, sem o que sobrou do outro lado das paredes. */
  function encaixar(contorno, { nivel, embaixo }) {
    const dentro = (x, y) => {
      let sim = false;
      for (let i = 0, j = contorno.length - 1; i < contorno.length; j = i++) {
        const [xi, yi] = contorno[i], [xj, yj] = contorno[j];
        if (yi > y !== yj > y && x < (xj - xi) * (y - yi) / (yj - yi) + xi) sim = !sim;
      }
      return sim;
    };
    const cabe = new Map();
    for (const coluna of colunas.values()) {
      const { cx, cy } = coluna[0];
      if (!dentro((cx + .5) * passo, (cy + .5) * passo)) continue;
      const daqui = coluna.filter(q => q.nivel === nivel);
      if (daqui.length) for (const q of embaixo && daqui.length > 1 ? daqui.slice(0, -1) : daqui.slice(-1)) cabe.set(q.chave, q);
    }
    const partes = [], vistos = new Set();
    for (const inicio of cabe.values()) {
      if (vistos.has(inicio.chave)) continue;
      const parte = [inicio]; vistos.add(inicio.chave);
      for (const q of parte) for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (const v of colunas.get(`${q.cx + a},${q.cy + b}`) || []) {
        if (cabe.has(v.chave) && !vistos.has(v.chave) && Math.abs(v.z - q.z) <= DEGRAU) { vistos.add(v.chave); parte.push(v); }
      }
      partes.push(parte);
    }
    const servem = embaixo ? partes.filter(passaPorBaixo) : partes, maior = Math.max(0, ...servem.map(l => l.length));
    const fica = servem.filter(l => l.length >= maior * .35).flat(), alto = new Map(fica.map(q => [`${q.cx},${q.cy}`, q.z]));
    // o topo de uma caixa não se liga ao chão, mas é da região que está em volta dele
    const caixa = parte => {
      const dela = new Set(parte.map(q => `${q.cx},${q.cy}`));
      let volta = 0, minha = 0;
      for (const q of parte) for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
        const c = `${q.cx + a},${q.cy + b}`;
        if (dela.has(c) || !colunas.has(c)) continue;
        volta++; if (alto.has(c) && alto.get(c) < q.z) minha++;
      }
      return minha > volta / 2;
    };
    return embaixo ? fica : [...fica, ...partes.filter(l => !alto.has(`${l[0].cx},${l[0].cy}`) && caixa(l)).flat()];
  }

  return { passo, pisos, doLugar, lugarDeBaixo, encaixar,
    temBaixo: nivel => [...pisos.values()].some(q => q.nivel === nivel && q.coberto),
    embaixo(x, y, z) { const q = piso(x, y, z); return Boolean(q) && (q.coberto || lugarDeBaixo(dono(q))); } };
}
