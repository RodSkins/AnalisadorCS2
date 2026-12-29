// Tela inicial: o que corrigir agora, a meta do Premier e a foto da Steam com os números do jogador em volta.
import { dataHora, esc, fundoDoMapa, media, n } from './util.js';
import { botaoDaSugestao, semSugestao, SETA } from './telas.js';
import { silhueta } from './armas.js';
import { variacao } from './blocos.js';
import { comTermos, medida, rotulo, termo } from './termos.js';

export { n };
export const tempo = min => min < 60 ? `${Math.round(min)} min` : `${Math.floor(min / 60)}h${String(Math.floor(min % 60)).padStart(2, '0')}`;

// `itens`: [valor, rótulo]
function caixa(titulo, valor, classe, resto, itens) {
  return `<div class="cx med"><div class="nome">${titulo}</div><div class="val"><b class="${classe}">${valor}</b> <small>${resto}</small></div>
    <div class="miudos">${itens.map(([v, r]) => `<span><b>${v}</b> ${r}</span>`).join('')}</div></div>`;
}
const vazia = (titulo, texto) => `<div class="cx med"><div class="nome">${titulo}</div><p>${texto}</p></div>`;

// mostra o que houver de melhor: a última gravação, senão a última sessão, senão os totais
function caixaDeTreino(t) {
  const g = t?.gravacoes.at(-1), s = t?.sessoes.at(-1), dia = x => dataHora(x).slice(0, 5);
  if (g) return caixa(`Treino gravado · ${dia(g.quando)}`, n(g.acerto, 0, '%'), '', 'de acerto',
    [[n(g.hs, 0, '%'), termo('hs', 'na cabeça')], [n(g.por_kill, 1), termo('porkill', 'tiros por kill')], [n(g.parado, 0, '%'), termo('parado_rifle', 'atira parado')]]);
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
  return `<aside class="meta"><span class="nome">${termo('premier')}</span><strong>${n(pontos)}</strong>
    ${mudou === null ? '' : `<p>${variacao(mudou)} na última partida</p>`}
    <div class="trilho"><i style="width:${100 * (pontos - base + FAIXA) / FAIXA}%"></i></div><p>${base - pontos === 1 ? 'Falta' : 'Faltam'} <b>${n(base - pontos)}</b> ${base - pontos === 1 ? 'ponto' : 'pontos'} para os ${n(base)}</p></aside>`;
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

/** O alto da tela: a sugestão mais urgente e a meta. `s` (rota sugestoes) é null enquanto é calculado; `erro` diz por que não veio.
    `recente`: mapa da última partida, para o fundo quando a sugestão não é de um mapa. */
export function agora({ jogador, partidas, premier, pausa }, s, recente, erro = '') {
  if (!jogador || !partidas) return '';
  const aviso = pausa ? `<div class="fala ruim"><b>Hora de pausar.</b> ${esc(pausa.motivo)}${pausa.quedas.length ? `, com ${esc(pausa.quedas.join('; '))}` : ''}. Descanse antes da próxima.</div>` : '';
  const [x, ...resto] = s?.lista ?? [], [tela, alvo] = x?.ir.split(':') ?? [], mapa = tela === 'mapas' && alvo || recente;
  const passo = x ? `<h2>${esc(x.titulo)}</h2><p>${comTermos(x.porque)}</p><p><b>Faça assim:</b> ${comTermos(x.fazer[0])}</p>${botaoDaSugestao(x, 'principal')}`
    : `<p>${erro ? `Não consegui montar as sugestões: ${esc(erro)}` : s ? semSugestao(s) : 'Juntando suas partidas para sugerir o que treinar...'}</p>`;
  const outras = resto.length ? `<details class="mais"><summary>${resto.length === 1 ? 'Ver a outra sugestão' : `Ver as outras ${resto.length} sugestões`}</summary><div class="sugestoes">${resto.map(o =>
    `<article class="cx sugestao"><h3>${esc(o.titulo)}</h3><p>${comTermos(o.porque)}</p><ul>${o.fazer.map(t => `<li>${comTermos(t)}</li>`).join('')}</ul>${botaoDaSugestao(o)}</article>`).join('')}</div></details>` : '';
  return `${aviso}<div class="agora${premier ? '' : ' so'}"><article class="passo" style="${mapa ? fundoDoMapa(mapa) : ''}"><span class="rot">O que mais vale corrigir agora</span>${passo}</article>${premier ? meta(premier) : ''}</div>${s?.meta ? daSemana(s.meta) : ''}${outras}`;
}

/** Tendência do rating, para a caixa de desempenho. */
export function tendencia(s) {
  const t = s.tendencia.find(x => x.nome === 'Rating');
  return t ? `Últimas 5: <b class="${SETA[t.rumo][1]}">${SETA[t.rumo][0]} ${t.agora}</b>, antes ${t.antes}` : '';
}

// duas colunas: nome e valor
const ficha = (titulo, linhas) => `<div class="cx"><h3>${titulo}</h3><dl class="ficha">${linhas.map(([nome, v]) => `<div><dt>${nome}</dt><dd>${v}</dd></div>`).join('')}</dl></div>`;

export function perfil({ jogador, foto, partidas: p, carreira: c, treino: t }) {
  if (!jogador) return '<div class="dica">Para ver suas estatísticas aqui, abra uma partida, escolha seu nome na barra lateral e clique em "Definir como padrão".</div>';
  const semPartidas = 'Aparece quando suas partidas forem lidas.', semSteam = 'A Steam deste computador não tem os totais desta conta.';
  const ultimas = p && (p.total === 1 ? 'última partida' : `últimas ${p.total} partidas`);
  const esquerda = p ? medida('rating', p.rating, '<span data-tendencia>nota geral da sua atuação</span>') + medida('adr', p.adr, 'de vida tirada dos adversários por round')
    : vazia(termo('rating'), semPartidas) + vazia(termo('adr'), semPartidas);
  const direita = p ? medida('kast', p.kast, 'dos rounds em que você matou, deu assistência, sobreviveu ou foi vingado') + medida('kd', p.kd, 'kills para cada morte')
    : vazia(termo('kast'), semPartidas) + vazia(termo('kd'), semPartidas);
  const nome = p?.nome || '';
  const outros = [
    c ? ficha('Carreira no CS', [[termo('kill', 'Kills'), n(c.kills)], [rotulo('K/D'), n(c.kd, 2)], [rotulo('Headshot'), n(c.hs, 0, '%')], ['Vezes em que foi o melhor do round (MVP)', n(c.mvps)], ['Tiros que acertaram', n(c.precisao, 0, '%')],
      [c.arma ? `Kills de ${silhueta(c.arma, 'icone')}` : 'Kills da arma preferida', n(c.arma_kills)], ['Tempo em partida', n(c.horas, 0, 'h')]]) : vazia('Carreira no CS', semSteam),
    p ? ficha(ultimas[0].toUpperCase() + ultimas.slice(1), [[rotulo('Headshot'), n(p.hs, 0, '%')], [termo('abertura', 'Primeiros duelos vencidos'), n(p.aberturas, 0, '%')], [termo('clutch', 'Clutches vencidos'), `${p.clutches_ganhos} de ${p.clutches}`],
      [termo('ajuste'), n(p.angulo, 1, '°')], [termo('parado_rifle', 'Rajadas de rifle com você parado'), n(p.parado, 0, '%')]]) : vazia('Suas partidas', semPartidas),
    caixaDeTreino(t),
  ];
  return `<h2>Como você está jogando</h2>${p ? `<p class="nota">Média ${p.total === 1 ? 'da' : 'das'} ${ultimas}. Nas réguas, quanto mais à direita, melhor. Clique num nome sublinhado para ver o que significa.</p>` : ''}
    <div class="cx perfil"><div class="lado">${esquerda}</div>
    <figure class="foto">${foto ? `<img src="/foto.png?${esc(jogador)}" alt="Sua foto na Steam">` : `<span aria-hidden="true">${esc([...nome][0] || '?')}</span>`}
      ${nome ? `<figcaption><b>${esc(nome)}</b>${p ? `<span>${p.vitorias} ${p.vitorias === 1 ? 'vitória' : 'vitórias'} em ${p.total === 1 ? '1 partida' : `${p.total} partidas`}</span>` : ''}</figcaption>` : ''}</figure>
    <div class="lado">${direita}</div></div>
    <details class="mais"><summary>Carreira e outros números</summary><div class="outros">${outros.join('')}</div></details>`;
}
