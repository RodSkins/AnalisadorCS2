// As granadas do jogador: o bloco "Suas granadas" da tela Mapas e as de uma partida, na aba Utilitárias.
import { recolhido, tabela } from './blocos.js';
import { dataHora, esc, nomeMapa, qtd, relogio } from './util.js';

const LADOS = { 2: ['TR', 'tr'], 3: ['CT', 'ct'] };
const vezes = q => q === 1 ? '1 vez' : `${q} vezes`;
const fora = (link, texto) => `<a href="${esc(link)}" target="_blank" rel="noopener">${texto}</a>`;
const MOSTRADAS = 5;  // smokes à vista; o resto fica recolhido
const conta = s => `${s.certas} de ${s.certas + s.fugiram}`;

/** A linha inteira abre a smoke no CS2Util. */
const linha = (s, valor, cor = '') => `<li>${fora(s.link, `<i style="color:var(--${LADOS[s.lado][1]})">${LADOS[s.lado][0]}</i><span>${esc(s.nome)}${s.de ? ` <small>de ${esc(s.de)}</small>` : ''}</span><b class="${cor}">${valor}</b>`)}</li>`;
const minha = s => linha(s, `${conta(s)}${s.fugiram ? ` <small>erra por ${s.longe} m</small>` : ''}`, s.fugiram ? s.certas / (s.certas + s.fugiram) < .7 ? 'medio' : '' : 'bom');

function flashes(f) {
  if (!f) return '';
  return `<h3>Flashes</h3><p>${f.adversario} de ${f.total} ${f.adversario === 1 ? 'cegou' : 'cegaram'} adversário, ${f.companheiro} só companheiro e ${f.ninguem} ninguém.${
    f.onde.length ? ` Falham mais ${f.onde.map(([l, q, t]) => `de ${esc(l)} (${q} de ${t})`).join(', ')}.` : ''}</p>`;
}

/** O que fica à vista com o bloco fechado: o placar e a smoke que mais vale treinar. */
export const resumoGranadas = (titulo, frase = '', placar = '') => `<summary><b>${titulo}</b><span role="status">${frase}</span>${placar}</summary>`;

/** Bloco recolhido da tela Mapas. `d`: resposta de /api/granadas. */
export function minhasGranadas(d) {
  const certas = d.smokes.reduce((s, x) => s + x.certas, 0), jogou = d.smokes.reduce((s, x) => s + x.certas + x.fugiram, d.fora);
  const resto = d.smokes.slice(MOSTRADAS), mapa = esc(nomeMapa(d.mapa)), f = d.flashes;
  const pior = d.treinar;
  const frase = d.buscando ? 'Conferindo no CS2Util...' : pior ? `Treine a smoke ${esc(pior.nome)}${pior.de ? `, de ${esc(pior.de)}` : ''}: ${conta(pior)} no ponto`
    : d.aprender.length ? `Vale aprender: ${esc(d.aprender[0].nome)}${d.aprender[0].de ? `, de ${esc(d.aprender[0].de)}` : ''}` : jogou || f ? '' : 'Nenhuma nas partidas analisadas deste mapa';
  const fonte = `${d.quando ? `Conferidas com o CS2Util em ${dataHora(d.quando)}` : 'Conferidas só com o guia do app'}.${d.falhou ? ' O site não respondeu agora; o app tenta de novo mais tarde.' : ''}`;
  const colunas = [d.smokes.length ? `<h3>Suas smokes <small>quantas caem no ponto</small></h3><ul class="minhas-smokes">${d.smokes.slice(0, MOSTRADAS).map(minha).join('')}</ul>${
    resto.length ? `<details><summary>Mais ${resto.length}</summary><ul class="minhas-smokes">${resto.map(minha).join('')}</ul></details>` : ''}` : '',
  (d.aprender.length ? `<h3>Vale aprender <small>outros acertaram nas suas partidas</small></h3><ul class="minhas-smokes">${d.aprender.map(x => linha(x, vezes(x.vezes))).join('')}</ul>` : '') + flashes(f)].filter(Boolean);
  return `${resumoGranadas('Suas granadas', frase, `${jogou ? `<em>Smokes <b>${certas}/${jogou}</b></em>` : ''}${f ? `<em>Flashes <b>${f.adversario}/${f.total}</b></em>` : ''}`)}
    <div class="dentro">${colunas.length ? `<div class="colunas">${colunas.map(c => `<div>${c}</div>`).join('')}</div>` : ''}
    <p class="nota">${d.fora ? `${d.fora === 1 ? '1 smoke caiu' : `${d.fora} smokes caíram`} fora dos pontos conhecidos, o que não quer dizer erro. ` : ''}${fonte} ${fora(d.pagina, `Ver todas de ${mapa}`)}</p></div>`;
}

const SITUACAO = { certa: ['bom', 'em um ponto conhecido'], perto: ['medio', 'fugiu do ponto'], fora: ['', 'não está nos guias'],
  adversario: ['bom', 'cegou adversário'], companheiro: ['medio', 'cegou só companheiro'], ninguem: ['ruim', 'não cegou ninguém'], sem: ['', 'sem dado de quem ficou cego'] };

const ESTADOS = { bom: ['bom', '▲ melhor'], igual: ['', '= igual'], ruim: ['ruim', '▼ pior'] };
/** As granadas em três linhas (motor/balanco.py): o que está bom, o que melhorar e o que treinar. A comparação inteira fica recolhida. */
export function balancoDeGranadas(b, onde) {
  if (!b) return '';
  const linha = (classe, titulo, frase, miudo) => `<div class="linha-balanco ${classe}"><b>${titulo}</b><p><strong>${frase}</strong>${miudo ? `<small>${miudo}</small>` : ''}</p></div>`;
  const contra = x => `${x.nome}: você, <b>${x.eu}</b>; os outros, <b>${x.outros}</b>.`;
  if (!b.todas.length) return `<section class="cx balanco"><h2>Suas granadas ${onde}</h2><p class="nota">Você jogou poucas granadas para comparar com os outros.</p>${linha('treino', 'Treine', esc(b.treino))}</section>`;
  return `<section class="cx balanco"><h2>Suas granadas ${onde}</h2><p class="nota">Você comparado com os outros jogadores das mesmas partidas.</p>
    ${b.bom ? linha('bom', 'Está bom', b.bom.frase, contra(b.bom)) : linha('', 'Está bom', 'Nada se destaca ainda', 'Você está parecido com os outros.')}
    ${b.ruim ? linha('ruim', 'Melhore', b.ruim.frase, `${contra(b.ruim)} ${b.fazer}`) : linha('bom', 'Melhore', 'Nenhuma medida ficou atrás dos outros', '')}
    ${linha('treino', 'Treine', esc(b.treino))}
    ${recolhido('comparacao', 'Ver a comparação completa', tabela(['Medida', 'Você', 'Os outros', 'Situação'], b.todas.map(x =>
    [{ html: `${x.nome}<small>${x.menor ? 'menos' : 'mais'} é melhor</small>` }, x.eu, x.outros, { classe: ESTADOS[x.estado][0], html: ESTADOS[x.estado][1] }])))}</section>`;
}

/** As smokes e flashes do jogador na partida, uma por botão, que abre o replay na hora do lançamento. */
export function granadasDaPartida(p, lista) {
  if (!lista?.length) return '';
  const linha = (tipo, titulo, situacoes) => {
    const dele = lista.filter(g => g.tipo === tipo), usadas = situacoes.filter(s => dele.some(g => g.situacao === s));
    return dele.length ? `<h3>${titulo(dele)}</h3><div class="uma-a-uma">${dele.map(g => { const [cor, texto] = SITUACAO[g.situacao];
      return `<button class="${cor}" data-replay="${g.round}" data-seg="${g.seg}"${p.radar ? '' : ' disabled'} title="Round ${g.round + 1}, ${relogio(g.seg)}: ${texto}. Ver no replay 2D"><small>R${g.round + 1}</small>${g.situacao === 'fora' || tipo === 'flash' ? 'de ' : ''}${esc(g.nome)}</button>`; }).join('')}</div>
      <p class="legenda">${usadas.map(s => `<span><i class="${SITUACAO[s][0]}"></i>${SITUACAO[s][1]}</span>`).join('')}</p>` : '';
  };
  const quantas = (l, s) => l.filter(g => g.situacao === s).length;
  return `<section class="cx granadas-partida"><div class="entre"><h2>Suas smokes e flashes</h2><button data-ver="granadas" data-qual="${esc(p.mapa)}">Suas granadas neste mapa</button></div>
    ${linha('smoke', l => `${qtd(l.length, 'smoke')}: ${quantas(l, 'certa')} em um ponto conhecido`, ['certa', 'perto', 'fora'])}
    ${linha('flash', l => { const com = l.filter(g => g.situacao !== 'sem'), boas = quantas(com, 'adversario'); return com.length ? `Flashes: ${boas} de ${com.length} ${boas === 1 ? 'cegou' : 'cegaram'} adversário` : 'Flashes'; }, ['adversario', 'companheiro', 'ninguem', 'sem'])}
    <p class="nota">Clique em uma para ver no replay. As smokes são conferidas com o CS2Util e com o guia do app; não estar nos guias não quer dizer errada. Com “de” na frente, o nome é de onde você jogou.</p></section>`;
}
