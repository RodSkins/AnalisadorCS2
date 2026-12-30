// Tela Mapas: o usuário diz o mapa e com quem vai jogar; as dicas vêm do histórico de cada um.
import { esc, fundoDoMapa, nomeMapa } from './util.js';
import { n } from './util.js';
import { cabecalho, capa, numeros } from './blocos.js';
import { comTermos, medida } from './termos.js';

const falas = lista => lista.map(([tipo, texto]) => `<div class="fala ${tipo}">${comTermos(texto)}</div>`).join('');
const plural = (q, palavra) => `${q} ${palavra}${q === 1 ? '' : 's'}`;
const NA_FRENTE = 6;  // colegas mostrados como botão; o resto fica na lista

function lado(nome, classe, d) {
  return `<div class="lado-jogador" style="--lado:var(--${classe})"><h3>${nome}</h3>${d.rounds
    ? `${medida('rating', d.rating, 'deste lado, neste mapa')}<div class="nums">${numeros([['Rounds vencidos', n(100 * d.vencidos / d.rounds, 0, '%')], ['Kills', d.kills], ['Mortes', d.mortes]])}</div>
      <div class="trilho" title="${d.vencidos} de ${d.rounds} rounds vencidos"><i style="width:${100 * d.vencidos / d.rounds}%"></i></div>${falas(d.dicas) || '<p class="nota">Nada se repete o bastante para virar dica.</p>'}`
    : '<p class="nota">Sem rounds deste lado.</p>'}</div>`;
}

const MOSTRADOS = 5;  // lugares ruins à vista
function lugares(j, mapa) {
  const contas = ([k, m]) => `${plural(k, 'kill')} e ${plural(m, 'morte')}`;
  const linha = x => `<details class="lugar-mapa"><summary><span>${esc(x.nome)}</span><span class="divisao" aria-hidden="true"><i style="width:${100 * x.kills / (x.kills + x.mortes)}%"></i></span><b>${contas([x.kills, x.mortes])}</b></summary><div class="dentro">
      ${x.fazer ? `<p><b>Como jogar ali:</b> ${comTermos(x.fazer)}</p>` : ''}<ul>${x.lados.map((l, i) => l[0] + l[1] ? `<li>De ${i ? 'CT' : 'TR'}: ${contas(l)}</li>` : '').join('')}${
    x.tiro ? `<li>Em ${x.tiro[1]} das ${x.mortes} mortes, o tiro veio ${x.tiro[2] ? 'desse mesmo lugar' : `deste ponto: ${esc(x.tiro[0])}`}</li>` : ''}${
    x.primeiras ? `<li>Você foi a primeira morte do round ali ${x.primeiras === 1 ? '1 vez' : `${x.primeiras} vezes`}</li>` : ''}</ul>${
    x.kills + x.mortes < 10 ? '<p class="nota">Poucos duelos nesse lugar: tome como indício.</p>' : ''}</div></details>`;
  const ruins = j.lugares.filter(x => x.ruim), vistos = ruins.slice(0, MOSTRADOS), bons = j.lugares.filter(x => x.bom).slice(0, 3), resto = j.lugares.filter(x => !vistos.includes(x) && !bons.includes(x));
  return `<section class="cx" id="lugares-do-mapa"><h2 style="margin:0">Seus duelos em ${esc(nomeMapa(mapa))}</h2><p class="nota">Conta pelo lugar onde você estava. Verde são suas kills e vermelho, suas mortes. Clique num lugar para ver como jogar nele.</p>
    <h3>Onde você perde</h3>${vistos.map(linha).join('') || '<p class="nota">Nenhum lugar em que você morra bem mais do que mata.</p>'}
    ${bons.length ? `<h3>Onde você ganha</h3>${bons.map(linha).join('')}` : ''}${resto.length ? `<details class="mais"><summary>Outros lugares (${resto.length})</summary>${resto.map(linha).join('')}</details>` : ''}</section>`;
}

function jogador(j, mapa) {
  const origem = j.partidas ? `${plural(j.partidas, 'partida')} em ${esc(nomeMapa(mapa))}, ${plural(j.vitorias, 'vitória')}${j.partidas < 3 ? ' · poucas partidas: tome como indício' : ''}`
    : `Sem partidas em ${esc(nomeMapa(mapa))} neste computador: números de ${plural(j.total, 'partida')} em outros mapas`;
  return `<div class="cx"><div class="entre"><h2 style="margin:0">${esc(j.nome)}</h2><span class="nota" style="margin:0">${origem}</span></div>
    ${falas(j.dicas)}<div class="colunas">${lado('De TR', 'tr', j.lados[0])}${lado('De CT', 'ct', j.lados[1])}</div></div>`;
}

/** `opcoes`: { mapas, colegas }; `escolhidos`: Set com os colegas marcados. */
export function mapas(opcoes, dados, escolhidos) {
  const botoes = opcoes.mapas.map(x => `<button data-mapa="${esc(x.mapa)}" class="com-mapa" style="${fundoDoMapa(x.mapa)}" aria-pressed="${x.mapa === dados.mapa}"><b>${
    esc(nomeMapa(x.mapa))}</b><small>${x.partidas ? plural(x.partidas, 'partida') : 'sem partidas'}</small></button>`).join('');
  const visiveis = opcoes.colegas.filter((c, i) => i < NA_FRENTE || escolhidos.has(c.sid)), resto = opcoes.colegas.filter(c => !visiveis.includes(c));
  const cheio = escolhidos.size >= 4;
  const semColegas = opcoes.so_amigos ? '<h2>Com quem você vai jogar?</h2><p class="nota">Nenhum amigo da sua lista da Steam tem partidas neste aplicativo. Peça a um amigo as demos das partidas dele e coloque os arquivos na pasta das demos.</p>' : '';
  const colegas = opcoes.colegas.length ? `<h2>Com quem você vai jogar?</h2><div class="colegas">${visiveis.map(c =>
    `<button data-colega="${c.sid}" aria-pressed="${escolhidos.has(c.sid)}"${cheio && !escolhidos.has(c.sid) ? ' disabled' : ''}>${escolhidos.has(c.sid) ? '✓ ' : ''}${esc(c.nome)}<small>${
      c.juntos ? `${c.juntos}x com você` : plural(c.partidas, 'partida')}</small></button>`).join('')}${resto.length && !cheio
    ? `<select data-outro-colega aria-label="Outro jogador"><option value="">Outro jogador...</option>${resto.map(c => `<option value="${c.sid}">${esc(c.nome)}</option>`).join('')}</select>` : ''}</div>
    <p class="nota">${opcoes.so_amigos ? 'Aparecem os amigos da sua lista da Steam que têm partidas neste aplicativo.' : 'Não achei sua lista de amigos da Steam neste computador, então aparecem todos os que jogaram com você.'} Para incluir outro jogador, ou mais partidas de quem já aparece, peça as demos a essa pessoa e coloque os arquivos na pasta das demos.</p>` : semColegas;
  const [tr, ct] = dados.gerais;
  const plano = dados.jogadores.length > 1 ? `<h2>Plano para este jogo</h2>${falas(dados.plano) || '<p class="nota">Ainda não há partidas suficientes para comparar vocês.</p>'}` : '';
  const semNada = !dados.jogadores.length ? '<div class="dica">Abra uma partida e defina seu jogador padrão para ver as dicas do seu histórico.</div>' : '';
  const eu = dados.jogadores[0], parte = d => n(d.rounds ? 100 * d.vencidos / d.rounds : null, 0, '%');
  const imagem = capa(dados.mapa, { nivel: 2, alto: `<span class="nomes">${dados.jogadores.map(j => `<span>${esc(j.nome)}</span>`).join('')}</span>`,
    titulo: eu && !eu.partidas ? '<p>Você ainda não tem partidas deste mapa neste computador.</p>' : '',
    itens: eu?.partidas ? [['Partidas', eu.partidas], ['Vitórias', n(100 * eu.vitorias / eu.partidas, 0, '%')], ['Rounds de TR', parte(eu.lados[0])], ['Rounds de CT', parte(eu.lados[1])]] : [] });
  return `${cabecalho('Mapas', 'Escolha o mapa e quem vai jogar com você. As dicas saem do histórico de cada jogador.')}<div class="escolha-mapa" role="group" aria-label="Mapa">${botoes}</div>${imagem}${eu?.lugares?.length ? lugares(eu, dados.mapa) : ''}${colegas}
    ${plano}${semNada}${dados.jogadores.length ? `<h2>${dados.jogadores.length > 1 ? 'Cada jogador' : 'Seu histórico'}</h2>${dados.jogadores.map(j => jogador(j, dados.mapa)).join('')}` : ''}
    ${tr.length ? `<h2>O básico do mapa</h2><div class="colunas"><div><h3 style="color:var(--tr)">De TR</h3>${falas(tr.map(x => ['', x]))}</div><div><h3 style="color:var(--ct)">De CT</h3>${falas(ct.map(x => ['', x]))}</div></div>` : ''}`;
}
