// Tela inicial: o que corrigir agora, a meta do Premier e a foto da Steam com os números do jogador em volta.
import { dataHora, esc, fundoDoMapa, media, n } from './util.js';
import { faixa } from './blocos.js';
import { botaoDaSugestao, semSugestao, SETA } from './telas.js';
import { imagem, interno } from './armas.js';

export { n };
export const tempo = min => min < 60 ? `${Math.round(min)} min` : `${Math.floor(min / 60)}h${String(Math.floor(min % 60)).padStart(2, '0')}`;

// `itens`: [valor, rótulo, explicação ao passar o mouse]
function caixa(titulo, valor, classe, rotulo, itens) {
  return `<div class="stat"><span class="rot">${titulo}</span><div class="grande"><b class="${classe}">${valor}</b><span>${rotulo}</span></div>
    <div class="miudos">${itens.map(([v, r, ajuda]) => `<span${ajuda ? ` title="${ajuda}"` : ''}><b>${v}</b> ${r}</span>`).join('')}</div></div>`;
}
const vazia = (titulo, texto) => `<div class="stat"><span class="rot">${titulo}</span><p>${texto}</p></div>`;

// mostra o que houver de melhor: a última gravação, senão a última sessão, senão os totais
function caixaDeTreino(t) {
  const g = t?.gravacoes.at(-1), s = t?.sessoes.at(-1), dia = x => dataHora(x).slice(0, 5);
  if (g) return caixa(`Treino gravado · ${dia(g.quando)}`, n(g.acerto, 0, '%'), '', 'de acerto',
    [[n(g.hs, 0, '%'), 'headshot'], [n(g.por_kill, 1), 'tiros por kill'], [n(g.parado, 0, '%'), 'atira parado']]);
  if (s) {
    const antes = media(t.sessoes.slice(0, -1).filter(x => s.modo && x.modo === s.modo).map(x => x.acerto)) ?? null, d = antes === null ? 0 : Math.round(s.acerto - antes);
    return caixa(`${esc(s.modo || 'Último treino')} · ${dia(s.quando)}`, n(s.acerto, 0, '%'), d > 0 ? 'bom' : d < 0 ? 'ruim' : '', `de acerto${d ? ` (${d > 0 ? '+' : ''}${d} sobre a média)` : ''}`,
      [[n(s.por_kill, 1), 'tiros por kill'], [n(s.ritmo, 1), 'kills/min'], [tempo(s.minutos), '']]);
  }
  return t?.total ? caixa('Treino · 5e_aimhub', n(t.total.acerto, 0, '%'), '', 'de acerto no total',
    [[n(t.total.por_kill, 1), 'tiros por kill'], [tempo(t.total.minutos), 'de treino'], [dia(t.total.ultima), 'último']])
    : vazia('Treino · 5e_aimhub', 'Nenhum treino salvo neste mapa.');
}

const FAIXA = 5000;  // as faixas do Premier vão de 5.000 em 5.000 (motor/raiox.py)
function meta({ pontos, mudou }) {
  const base = (Math.floor(pontos / FAIXA) + 1) * FAIXA;
  return `<aside class="meta"><span class="rot">Pontuação Premier</span><strong>${n(pontos)}</strong>
    ${mudou === null ? '' : `<p><b class="${mudou >= 0 ? 'bom' : 'ruim'}">${mudou >= 0 ? '+' : ''}${n(mudou)}</b> na última partida</p>`}
    <div class="trilho"><i style="width:${100 * (pontos - base + FAIXA) / FAIXA}%"></i></div><p>Faltam <b>${n(base - pontos)}</b> para os ${n(base)}</p></aside>`;
}

const ANDAMENTO = { espera: ['', 'aparece na próxima partida'], cedo: ['', 'ainda é cedo para dizer'], cumprida: ['bom', '✓ alvo atingido'], melhor: ['bom', '▲ melhorando'],
  igual: ['', '= sem mudança'], pior: ['ruim', '▼ piorando'] };
const FINAL = { cumprida: 'alvo atingido', melhor: 'melhorou', igual: 'não mudou', pior: 'piorou' };
/** Uma linha: o que está sendo acompanhado e se mudou nas partidas novas (motor/meta.py). */
function daSemana({ atual: a, anterior: b }) {
  if (!a) return '';
  const [classe, texto] = ANDAMENTO[a.estado];
  return `<div class="cx semana"><span><span class="rot">Meta da semana</span> <b>${esc(a.nome)}</b></span><span>antes <b>${a.antes}</b></span>
    <span>agora <b class="${classe}">${a.agora ?? '–'}</b>${a.partidas ? ` em ${a.partidas === 1 ? '1 partida' : `${a.partidas} partidas`}` : ''}</span><span>alvo <b>${a.alvo}</b></span><span class="${classe}">${texto}</span>
    ${b ? `<small>Meta anterior: ${esc(b.nome)}, de ${b.antes} para ${b.agora ?? '–'}${FINAL[b.estado] ? ` (${FINAL[b.estado]})` : ''}</small>` : ''}</div>`;
}

/** O alto da tela: a sugestão mais urgente e a meta. `s` (rota sugestoes) é null enquanto é calculado; `erro` diz por que não veio. */
export function agora({ jogador, partidas, premier, pausa }, s, erro = '') {
  if (!jogador || !partidas) return '';
  const aviso = pausa ? `<div class="fala ruim"><b>Hora de pausar.</b> ${esc(pausa.motivo)}${pausa.quedas.length ? `, com ${esc(pausa.quedas.join('; '))}` : ''}. Descanse antes da próxima.</div>` : '';
  const [x, ...resto] = s?.lista ?? [], [tela, mapa] = x?.ir.split(':') ?? [];
  const passo = x ? `<h2>${esc(x.titulo)}</h2><p>${esc(x.porque)}</p><p>${esc(x.fazer[0])}</p>${botaoDaSugestao(x, 'principal')}`
    : `<p>${erro ? `Não consegui montar as sugestões: ${esc(erro)}` : s ? semSugestao(s) : 'Juntando suas partidas para sugerir o que treinar...'}</p>`;
  const outras = resto.length ? `<details class="mais"><summary>${resto.length === 1 ? 'Ver a outra sugestão' : `Ver as outras ${resto.length} sugestões`}</summary><div class="sugestoes">${resto.map(o =>
    `<article class="cx sugestao"><h3>${esc(o.titulo)}</h3><p>${esc(o.porque)}</p><ul>${o.fazer.map(t => `<li>${esc(t)}</li>`).join('')}</ul>${botaoDaSugestao(o)}</article>`).join('')}</div></details>` : '';
  return `${aviso}<div class="agora${premier ? '' : ' so'}"><article class="passo" style="${tela === 'mapas' && mapa ? fundoDoMapa(mapa) : ''}"><span class="rot">O que mais vale corrigir agora</span>${passo}</article>${premier ? meta(premier) : ''}</div>${s?.meta ? daSemana(s.meta) : ''}${outras}`;
}

/** Tendência do rating, para a caixa de desempenho. */
export function tendencia(s) {
  const t = s.tendencia.find(x => x.nome === 'Rating');
  return t ? `Últimas 5: <b class="${SETA[t.rumo][1]}">${SETA[t.rumo][0]} ${t.agora}</b>, antes ${t.antes}` : '';
}

export function perfil({ jogador, foto, partidas: p, carreira: c, treino: t }) {
  if (!jogador) return '<div class="dica">Para ver suas estatísticas aqui, abra uma partida, escolha seu nome na barra lateral e clique em "Definir como padrão".</div>';
  const semPartidas = 'Aparece quando suas partidas forem lidas.', semSteam = 'A Steam deste computador não tem os totais desta conta.';
  const ultimas = p && (p.total === 1 ? 'última partida' : `últimas ${p.total} partidas`);
  const esquerda = [
    p ? caixa(`Rating · ${ultimas}`, n(p.rating, 2), faixa(p.rating, [1.1, .9]), '', [['', '<span data-tendencia></span>']]) : vazia('Rating', semPartidas),
    p ? caixa('Headshot', n(p.hs, 0, '%'), '', 'das kills', [[n(p.adr), 'ADR', 'Dano médio por round'], [n(p.kast, 0, '%'), 'KAST', 'Rounds em que matou, assistiu, sobreviveu ou foi trocado']]) : vazia('Headshot', semPartidas),
  ];
  const direita = [
    p ? caixa('Vitórias', `${p.vitorias} de ${p.total}`, '', '', [[`${p.clutches_ganhos} de ${p.clutches}`, 'clutches vencidos']]) : vazia('Vitórias', semPartidas),
    caixaDeTreino(t),
  ];
  const outros = [
    c ? caixa('Carreira no CS', n(c.kills), '', 'kills', [[n(c.kd, 2), 'K/D'], [n(c.hs, 0, '%'), 'headshot'], [n(c.mvps), 'MVPs']]) : vazia('Carreira no CS', semSteam),
    c ? caixa('Armas na carreira', n(c.arma_kills), '', `kills de ${imagem(interno(c.arma || ''), c.arma || '–', 'icone')}`,
      [[n(c.precisao, 0, '%'), 'de precisão', 'Tiros que acertaram, somando todas as armas'], [n(c.horas, 0, 'h'), 'em partida']]) : vazia('Armas na carreira', semSteam),
    p ? caixa(`Outros números · ${ultimas}`, n(p.kd, 2), '', 'K/D',
      [[n(p.aberturas, 0, '%'), 'aberturas', 'Duelos que abriram o round e você venceu'],
        [n(p.angulo, 1, '°'), 'ajuste de mira', 'Distância da mira até o inimigo 0,5 s antes do primeiro dano; quanto menor, melhor o posicionamento'],
        [n(p.parado, 0, '%'), 'rifle parado', 'Rajadas de rifle começadas sem estar se movendo. O Raio-X mede outra coisa: o primeiro tiro de cada duelo, com qualquer arma']]) : vazia('Outros números', semPartidas),
  ];
  const nome = p?.nome || '';
  return `<div class="perfil"><div class="lado esq">${esquerda.join('')}</div>
    <figure class="foto">${foto ? `<img src="/foto.png?${esc(jogador)}" alt="Sua foto na Steam">` : `<span aria-hidden="true">${esc([...nome][0] || '?')}</span>`}
      ${nome ? `<figcaption>${esc(nome)}</figcaption>` : ''}</figure>
    <div class="lado dir">${direita.join('')}</div></div>
    <details class="mais"><summary>Carreira e outros números</summary><div class="outros">${outros.join('')}</div></details>`;
}
