// Tela Skins: o inventário de CS2, quanto vale na Steam e no Buff e o preço de cada item ao longo do tempo.
import { dataHora, esc, n, qtd } from './util.js';
import { cabecalho, explica, recolhido } from './blocos.js';

const MERCADOS = [['steam', 'Steam'], ['buff', 'Buff']], PERIODOS = [[7, '1 semana'], [30, '1 mês'], [365, '1 ano']];
const POR_VEZ = 60;
const moeda = (codigo, casas) => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: codigo, minimumFractionDigits: casas, maximumFractionDigits: casas });
const REAL = moeda('BRL', 2), DOLAR = moeda('USD', 2);
/** O preço vem em dólar; sem a cotação, fica em dólar mesmo. */
const dinheiro = (v, dolar) => v === null || v === undefined ? '–' : dolar ? REAL.format(v * dolar) : DOLAR.format(v);
const diaMes = d => d.split('-').reverse().join('/');
const nomeDo = m => MERCADOS.find(x => x[0] === m)[1];
const botoes = (campo, opcoes, atual, rotulo) => `<div class="escolha menor" role="group" aria-label="${rotulo}">${opcoes.map(([v, t]) =>
  `<button data-skin-campo="${campo}" data-skin-valor="${v}" aria-pressed="${String(v) === String(atual)}">${t}</button>`).join('')}</div>`;

/** O preço no período. `pontos`: [[dia, dólares]], ou null enquanto não chegam. */
function grafico(pontos, { mercado, periodo }, dolar) {
  if (!pontos) return '<div class="espera">Buscando o histórico...</div>';
  const desde = new Date(Date.now() - periodo * 864e5).toISOString().slice(0, 10), p = pontos.filter(x => x[0] >= desde);
  if (p.length < 2) return `<p class="dica">O ${nomeDo(mercado)} não tem vendas suficientes deste item nesse período. Escolha um período maior.</p>`;
  const v = p.map(x => x[1]), t = p.map(x => Date.parse(x[0])), menor = Math.min(...v), maior = Math.max(...v);
  const folga = (maior - menor) * .1 || maior * .05, baixo = Math.max(0, menor - folga), alto = maior + folga;
  const x = i => 100 * (t[i] - t[0]) / (t.at(-1) - t[0]), y = i => 100 * (alto - v[i]) / (alto - baixo);
  const mudou = 100 * (v.at(-1) / v[0] - 1), quanto = Math.abs(mudou) < 1 ? 'Ficou estável' : `${mudou > 0 ? '▲ Subiu' : '▼ Caiu'} ${n(Math.abs(mudou))}%`;
  const fala = `${quanto} desde ${diaMes(p[0][0])}: de ${dinheiro(v[0], dolar)} para ${dinheiro(v.at(-1), dolar)}.`;
  // o app só precisa do ponto mais perto do mouse: tudo vai junto, sem consultar de novo
  const dados = p.map((d, i) => [+x(i).toFixed(2), +y(i).toFixed(2), `${diaMes(d[0])}: ${dinheiro(d[1], dolar)}`]);
  return `<p class="skin-fala"><b>${fala}</b> <span>Menor ${dinheiro(menor, dolar)} · maior ${dinheiro(maior, dolar)}</span></p>
    <div class="preco" tabindex="0" role="img" aria-label="${esc(fala)} Use as setas para ver cada dia." data-pontos="${esc(JSON.stringify(dados))}">
      ${[alto, (alto + baixo) / 2, baixo].map((l, i) => `<div class="grade-y" style="top:${i * 50}%"><span>${dinheiro(l, dolar)}</span></div>`).join('')}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline points="${dados.map(d => `${d[0]},${d[1]}`).join(' ')}"/></svg>
      <i hidden></i><output hidden></output><span class="de">${diaMes(p[0][0])}</span><span class="ate">${diaMes(p.at(-1)[0])}</span></div>
    ${Date.parse(p[0][0]) - Date.parse(desde) > 20 * 864e5 ? `<p class="nota">O histórico do ${nomeDo(mercado)} para este item começa em ${diaMes(p[0][0])}.</p>` : ''}`;
}

/** Mostra o dia mais perto de `onde` (0 a 100) ou anda `passo` dias com o teclado. */
export function apontar(caixa, onde, passo = 0) {
  const pontos = JSON.parse(caixa.dataset.pontos), marca = caixa.querySelector('i'), texto = caixa.querySelector('output');
  const i = passo ? Math.min(pontos.length - 1, Math.max(0, +(caixa.dataset.i ?? pontos.length) + passo))
    : pontos.reduce((m, p, k) => Math.abs(p[0] - onde) < Math.abs(pontos[m][0] - onde) ? k : m, 0);
  caixa.dataset.i = i;
  marca.hidden = texto.hidden = false;
  marca.style.left = texto.style.left = `${pontos[i][0]}%`;
  marca.style.top = `${pontos[i][1]}%`;
  texto.className = pontos[i][0] > 50 ? 'fim' : '';
  texto.textContent = pontos[i][2];
}

function aberta(item, historicos, visto, dolar) {
  const pontos = historicos[`${visto.mercado}|${item.id}`];
  return `<section class="cx skin-aberta" aria-label="Preço de ${esc(item.nome)}"><div class="entre"><h3>${esc(item.nome)}</h3><button data-skin="">Fechar</button></div>
    <div class="skin-escolhas">${botoes('mercado', MERCADOS, visto.mercado, 'Onde')}${botoes('periodo', PERIODOS, visto.periodo, 'Período')}</div>
    ${typeof pontos === 'string' ? `<p class="nota erro" role="alert">${esc(pontos)}</p>` : grafico(pontos, visto, dolar)}</section>`;
}

/** `historicos`: { 'mercado|item': pontos ou texto do erro }. `visto`: { item, mercado, periodo, tipo, quantas }. */
/** O caminho para quando a Steam recusa o app: no navegador o jogador está com a conta aberta, e ela costuma aceitar. */
const colar = (link, aberto, { texto = '', ruim = false } = {}) => `<details class="mais"${aberto ? ' open' : ''} data-guarda="skins-colar"><summary>Trazer o inventário pelo navegador</summary><div class="cx">
  <ol class="passos-gravar"><li>No seu navegador, entre na sua conta da Steam.</li><li><a href="${esc(link)}" target="_blank" rel="noopener">Abra esta página do seu inventário</a>. Ela é só texto, é assim mesmo.</li>
  <li>Nela, use Ctrl+A para selecionar tudo e Ctrl+C para copiar.</li><li>Cole aqui embaixo com Ctrl+V.</li></ol>
  <label class="campo">Texto do inventário <textarea data-skins-colar rows="3" spellcheck="false" autocomplete="off"></textarea></label>
  <p class="nota${ruim ? ' erro' : ''}" role="status">${esc(texto)}</p><p class="nota">O texto tem só a lista de itens, sem senha nem dados de acesso. Faça de novo quando ganhar ou vender algo; os preços se atualizam sozinhos.</p></div></details>`;

/** `recado`: resposta à última colagem, { texto, ruim }. */
export function skins({ quando, dolar, itens, erro, recusou, link, inventario }, historicos, visto, buscando, recado) {
  const topo = cabecalho('Skins', quando ? `Seu inventário de CS2 de ${dataHora(inventario)}. Preços de ${dataHora(quando)}.` : 'Seu inventário de CS2 e quanto ele vale.',
    `<button class="principal" data-skins-atualizar${buscando ? ' disabled' : ''}>${buscando ? 'Buscando...' : 'Atualizar preços'}</button>`);
  const aviso = erro ? `<p class="dica" role="alert">${esc(erro)}${quando ? ' Abaixo está o que já estava guardado.' : ''}${recusou ? ' Isso costuma durar algumas horas. Enquanto isso, traga o inventário pelo navegador, logo abaixo.' : ''}</p>` : '';
  const trazer = link ? colar(link, recusou && !inventario || !!recado?.ruim, recado) : '';
  if (!quando) return topo + (buscando ? '<div class="espera">Buscando seu inventário e os preços...</div>' : aviso + trazer);
  if (!itens.length) return `${topo}${aviso}<p class="dica">A Steam não mostrou nenhum item de CS2 nesta conta.</p>${trazer}`;
  const soma = (lista, m) => lista.reduce((s, x) => s + (x[m] ?? 0) * x.quantos, 0);
  const comPreco = itens.filter(x => x.steam || x.buff).sort((a, b) => Math.max(b.steam ?? 0, b.buff ?? 0) - Math.max(a.steam ?? 0, a.buff ?? 0));
  const grupos = [['skins', 'Skins', comPreco.filter(x => x.skin)], ['outros', 'Caixas, adesivos e outros', comPreco.filter(x => !x.skin)]];
  const [, , lista] = grupos.find(g => g[0] === visto.tipo), semPreco = itens.filter(x => !x.steam && !x.buff);
  const falta = m => { const q = comPreco.filter(x => !x[m]).length; return q ? ` · ${qtd(q, 'item')} sem preço`.replace('items', 'itens') : ''; };
  const totais = MERCADOS.map(([m, nome]) => `<div class="cx total-skins"><span>Total ${m === 'steam' ? 'na' : 'no'} ${nome}</span><b>${dinheiro(soma(comPreco, m), dolar)}</b>
    <small>Skins ${dinheiro(soma(grupos[0][2], m), dolar)} · outros ${dinheiro(soma(grupos[1][2], m), dolar)}${falta(m)}</small></div>`).join('');
  const cartao = x => `<button class="skin" data-skin="${esc(x.id)}" aria-expanded="${x.id === visto.item}" style="--raridade:${/^[0-9a-f]{6}$/i.test(x.cor) ? `#${x.cor}` : 'var(--borda)'}">
    ${/^[\w-]+$/.test(x.imagem) ? `<img src="https://community.fastly.steamstatic.com/economy/image/${x.imagem}/256fx192f" alt="" loading="lazy">` : ''}
    <span class="skin-nome">${esc(x.nome)}${x.quantos > 1 ? ` <em>× ${x.quantos}</em>` : ''}</span>
    ${MERCADOS.map(([m, nome]) => `<span class="entre"><small>${nome}</small><b>${dinheiro(x[m], dolar)}</b></span>`).join('')}</button>${x.id === visto.item ? aberta(x, historicos, visto, dolar) : ''}`;
  return `${topo}${aviso}<div class="fila">${totais}</div>
    ${botoes('tipo', grupos.map(([v, t, l]) => [v, `${t} (${l.length})`]), visto.tipo, 'O que mostrar')}
    ${lista.length ? `<p class="nota">Clique em um item para ver como o preço mudou.${lista.some(x => x.quantos > 1) ? ' O preço é de uma unidade.' : ''}</p><div class="skins">${lista.slice(0, visto.quantas).map(cartao).join('')}</div>` : '<p class="dica">Nenhum item com preço aqui.</p>'}
    ${lista.length > visto.quantas ? `<button data-skin-campo="quantas" data-skin-valor="${visto.quantas + POR_VEZ}">Mostrar mais ${Math.min(POR_VEZ, lista.length - visto.quantas)}</button>` : ''}
    ${recolhido('skins-sem-preco', `Itens sem preço (${semPreco.length})`, semPreco.length ? `<p class="nota">Medalhas, itens de fábrica e outros que não são vendidos: ${semPreco.map(x => esc(x.nome)).join(', ')}.</p>` : '')}
    ${trazer}
    ${explica(`Steam e Buff: o anúncio mais barato de cada item. Ao vender, a Steam desconta 15% e o valor fica na carteira dela. Não entram no preço o desgaste exato, os adesivos colados nem a fase das facas Doppler, que podem mudar bastante o valor.
      Itens em caixas de armazenamento ou em proteção de troca podem não aparecer. ${dolar ? `Os preços vêm em dólar e são convertidos pela cotação do Banco Central (${REAL.format(dolar)}), inclusive os antigos; por isso podem diferir um pouco dos mostrados nos sites.` : 'Sem a cotação do dólar agora, os preços aparecem em dólar.'}
      Fontes: <a href="https://openskin.dev" target="_blank" rel="noopener">OpenSkin</a> (preços) e Steam (inventário). O OpenSkin recebe só os nomes dos itens, nunca a sua conta.`, 'De onde vêm os preços')}`;
}
export const SKINS_INICIO = { item: '', mercado: 'steam', periodo: 30, tipo: 'skins', quantas: POR_VEZ };
