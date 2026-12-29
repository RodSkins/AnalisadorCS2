// Tela Treino: evolução no 5e_aimhub por modo treinado e, quando houver, pelas gravações, que medem HS e movimento.
import { dataHora, esc, media, qtd } from './util.js';
import { cabecalho, cartoes, explica, linhaDoTempo, medidor, tabela } from './blocos.js';
import { n, tempo } from './perfil.js';
import { nomeArma } from './armas.js';
import { rotulo } from './termos.js';

// um gráfico por medida, pulando os treinos em que ela não pôde ser calculada
const graficos = (lista, medidas) => `<div class="colunas">${medidas.map(([k, titulo]) => {
  const com = lista.filter(x => x[k] !== null && x[k] !== undefined);
  return com.length < 2 ? '' : linhaDoTempo(titulo, com.map(x => dataHora(x.quando).slice(0, 5)), com.map(x => +x[k].toFixed(1)));
}).join('')}</div>`;

// só se compara treino do mesmo modo: acerto parado e em spray não são a mesma medida
function porModo(sessoes, modos) {
  const grupos = [...modos, ''].map(m => [m || 'Sem modo marcado', sessoes.filter(s => s.modo === m)]).filter(([, l]) => l.length);
  const resumo = grupos.map(([nome, lista]) => {
    const u = lista.at(-1), antes = lista.slice(0, -1), d = antes.length && u.modo ? Math.round(u.acerto - media(antes.map(s => s.acerto))) : null;
    return [nome, lista.length, tempo(lista.reduce((t, s) => t + s.minutos, 0)), n(u.acerto, 0, '%'), d === null ? '–' : `${d > 0 ? '+' : ''}${d} pontos`, n(u.por_kill, 1), n(u.ritmo, 1)];
  });
  return `${tabela(['Modo', 'Treinos', 'Tempo', 'Último acerto', 'Contra a média anterior', 'Tiros/kill', 'Kills/min'], resumo)}${grupos.map(([nome, lista]) =>
    lista.length < 2 || !lista[0].modo ? '' : `<h3>${esc(nome)}</h3>${graficos(lista, [['acerto', 'Acerto %'], ['por_kill', 'Tiros por kill (menor é melhor)'], ['ritmo', 'Kills por minuto']])}`).join('')}`;
}

const escolha = (s, modos) => `<select data-modo-de="${s.sessao}" aria-label="Modo do treino de ${esc(dataHora(s.quando))}">${
  ['', ...modos].map(m => `<option value="${esc(m)}"${m === s.modo ? ' selected' : ''}>${esc(m || 'marcar modo')}</option>`).join('')}</select>`;

const COMO = `<details class="mais"><summary>Como separar seus treinos por modo</summary><div class="dica">
  1. Treine um modo por vez no 5e_aimhub e feche o mapa entre um e outro: cada vez que o mapa abre conta como um treino.<br>
  2. Deixe o Analisador aberto. Treinos feitos com ele fechado são somados numa linha só.<br>
  3. Depois, marque o modo de cada treino na tabela "Todos os treinos". A evolução passa a ser mostrada por modo.</div></details>
  <details class="mais"><summary>Como gravar um treino, para medir headshot, mira e movimento</summary><div class="dica no-jogo">
  O mapa não salva esses dados. Grave o treino pelo console do CS2:<br><br>
  1. No menu, antes de abrir o mapa:<code>tv_enable 0; tv_enable_dynamic 1</code>
  2. Abra o 5e_aimhub, escolha o modo e espere 1 minuto. Depois cole:<code>tv_delay 0; tv_enable 1</code>
  3. Espere 10 segundos e comece a gravar. Use um nome novo a cada treino, sempre com "treino":<code>tv_record treino_01</code>
  4. Precisa aparecer "Recording SourceTV replay". Se não aparecer, a gravação não começou.<br>
  5. Ao terminar, ainda no mapa:<code>tv_stoprecord</code>
  Durante a gravação, não recarregue o mapa nem troque de lado: isso reinicia o round e a gravação para. A leitura começa sozinha depois que você fecha o CS2.</div></details>`;

const pc = v => n(v, 0, '%');
const semDem = nome => esc(nome.replace(/\.dem$/i, ''));
const MEDIDAS_MINIMAS = 10;  // com menos headshots medidos, passou ou faltou é acaso

/** Onde o primeiro movimento do mouse parou: antes da cabeça, nela ou depois. */
function chegada(g) {
  const c = g.chegada;
  if (!c || c.q < MEDIDAS_MINIMAS) return '';
  const barra = (nome, q, passou, faltou, erro) => {
    const partes = [['falta', 'parou antes', faltou], ['certo', 'chegou', q - passou - faltou], ['passa', 'passou', passou]];
    return `<div class="chegada"><div class="entre"><span>${nome}</span><small>${qtd(q, 'giro')} · erro de ${n(erro, 1, '°')}</small></div>
      <div class="partes" role="img" aria-label="${partes.map(([, r, v]) => `${r} ${v}`).join(', ')}">${partes.map(([classe, r, v]) =>
      v ? `<i class="${classe}" style="flex:${v}" title="${r}: ${v} de ${q}">${100 * v / q >= 12 ? pc(100 * v / q) : ''}</i>` : '').join('')}</div></div>`;
  };
  const f = c.faltou / c.q, p = c.passou / c.q;
  const [tipo, fala] = f + p <= .4 ? ['bom', 'Na maioria das vezes seu primeiro movimento já para na cabeça.']
    : f >= .5 && f >= 2 * p ? ['', 'Seu primeiro movimento costuma parar antes da cabeça. Se isso se repetir em outros treinos, vale testar uma sensibilidade um pouco maior.']
      : p >= .5 && p >= 2 * f ? ['', 'Seu primeiro movimento costuma passar da cabeça. Se isso se repetir em outros treinos, vale testar uma sensibilidade um pouco menor.']
        : ['', 'Às vezes a mira para antes da cabeça, às vezes passa. O que falta é constância, não outra sensibilidade: repita o mesmo giro mais devagar antes de pensar em mudar.'];
  return `<h2>A mira para antes da cabeça ou passa dela?</h2><div class="fala ${tipo}">${fala}</div><div class="cx">
    ${barra('<b>Todos os giros</b>', c.q, c.passou, c.faltou, c.erro)}${c.giros.length > 1 ? c.giros.map(x => barra(...x)).join('') : ''}
    <div class="chaves"><span style="--c:var(--adversario)">Parou antes</span><span style="--c:var(--bom)">Chegou (até 0,5°)</span><span style="--c:var(--destaque)">Passou</span></div>
    <p class="nota">Do fim do primeiro movimento até o tiro certo, você leva ${n(c.correcao_ms)} ms para corrigir a mira.</p>
    ${explica('A gravação não traz a posição do bot, então o ponto do headshot vale como a cabeça, e o app vê onde seu primeiro movimento parou em relação a esse ponto. Só entram headshots em que você estava parado ou devagar, com giro de 3° ou mais. Tiros errados ficam de fora: neles não dá para saber onde estava a cabeça.')}</div>`;
}

/** Uma barra de acerto para cada jeito de se mover na hora do tiro. */
const porMovimento = g => g.movimentos.length ? `<h2>Acerto conforme o movimento</h2><div class="cx">${g.movimentos.map(([nome, q, , acerto]) =>
  medidor(rotulo(nome), acerto, qtd(q, 'tiro'))).join('')}
  <p class="nota">Acerto do primeiro tiro de cada rajada, conforme você se movia na hora.</p></div>` : '';

function detalhes(g) {
  const bloco = (titulo, cabecalho, linhas, nota = '') => linhas.length > 1 ? `<div class="cx"><h3>${titulo}</h3>${tabela(cabecalho, linhas)}${nota && explica(nota)}</div>` : '';
  const correndo = g.movimentos.reduce((s, [nome, q]) => s + (nome === 'Parado' ? 0 : q), 0);
  const mira = chegada(g), movimento = porMovimento(g);
  return `${mira && movimento ? `<div class="colunas"><div>${mira}</div><div>${movimento}</div></div>` : mira + movimento}${g.juntas >= 5 && g.juntas >= correndo * .25 ? `<div class="fala ruim">Em ${g.juntas} dos ${correndo} tiros dados depois de correr, as duas teclas opostas estavam apertadas (A e D, por exemplo). Uma anula a outra e você só desliza. Solte a primeira antes de apertar a oposta.</div>` : ''}
    <details class="mais"><summary>Ver as tabelas: movimento, distância, arma, parte do corpo e bala</summary><div class="colunas">
    ${bloco('Como você se movia ao atirar', ['Movimento', 'Tiros', 'Do total', 'Acerto', 'Na cabeça'], g.movimentos.map(([m, q, p, a, h]) => [{ html: rotulo(m) }, q, pc(p), pc(a), pc(h)]),
    `Só a primeira bala de cada rajada. Calculado pelas suas teclas, com erro possível em cerca de 1 a cada 7 tiros.${g.strafe_ms === null || (g.movimentos.find(m => m[0] === 'Counter-strafe')?.[1] ?? 0) < 5 ? '' : ` No counter-strafe, você atira ${g.strafe_ms} ms depois de ficar preciso.`}`)}
    ${bloco('Por distância', ['Distância', 'Kills', 'Headshot', 'Tiros/kill'], g.distancias.map(([d, k, h, c]) => [d, k, pc(h), n(c, 1)]), 'Distância do bot em cada kill. Tiros errados não têm distância; eles contam na kill seguinte.')}
    ${bloco('Por arma', ['Arma', 'Tiros', 'Acerto', 'Kills', 'Headshot', 'Tiros/kill'], g.armas.map(([a, t, ac, k, h, c]) => [nomeArma(a), t, pc(ac), k, pc(h), n(c, 1)]))}
    ${bloco('Onde você acertou', ['Parte', 'Tiros', 'Dos acertos'], g.partes.map(([p, q, x]) => [p, q, pc(x)]))}
    ${bloco('Por bala da rajada', ['Bala', 'Tiros', 'Acerto'], g.balas.map(([b, t, a]) => [b, t, pc(a)]))}</div></details>`;
}

export function treino({ total, sessoes = [], gravacoes = [], modos = [], csgo = '' }, { lendo, erros }) {
  if (!csgo) return '<div class="dica">Primeiro defina seu jogador padrão: abra uma partida, escolha seu nome na barra lateral e clique em "Definir como padrão".</div>';
  const g = gravacoes.at(-1), recentes = lista => lista.toReversed();
  const avisos = (lendo ? '<div class="dica">Lendo uma gravação de treino...</div>' : '')
    + erros.map(([arq, erro]) => `<p class="nota erro">Não consegui ler ${esc(arq)}: ${esc(erro)}</p>`).join('');
  const medidas = gravacoes.map(x => ({ ...x, erro: x.chegada?.q >= MEDIDAS_MINIMAS ? x.chegada.erro : null }));
  const comGravacao = g ? `<p class="nota">${semDem(g.arquivo)} · ${dataHora(g.quando)} · ${nomeArma(g.arma)} · ${tempo(g.minutos)}${g.sens ? ` · sensibilidade ${n(g.sens, 2)}` : ''}</p>
    ${cartoes([['Acerto', pc(g.acerto)], ['Headshot', pc(g.hs)], ['Tiros por kill', n(g.por_kill, 1)], ['1º tiro de rifle parado', pc(g.parado)]])}${detalhes(g)}
    ${gravacoes.length > 1 ? `<h2>De um treino gravado para o outro</h2>${graficos(medidas, [['acerto', 'Acerto %'], ['erro', 'Erro da mira em graus (menor é melhor)'], ['hs', 'Headshot %'], ['parado', '1º tiro parado %']])}
    ${tabela(['Data', 'Gravação', 'Arma', 'Sensibilidade', 'Tempo', 'Kills', 'Headshot', 'Parado', 'Acerto', 'Erro da mira'], recentes(medidas).map(x =>
    [dataHora(x.quando), x.arquivo.replace(/\.dem$/i, ''), nomeArma(x.arma), x.sens ? n(x.sens, 2) : '–', tempo(x.minutos), x.kills, pc(x.hs), pc(x.parado), pc(x.acerto), n(x.erro, 1, '°')]))}
    <p class="nota">Compare treinos com a mesma arma. A sensibilidade é a que estava no CS2 quando a gravação foi lida.</p>
    ${recentes(gravacoes.slice(0, -1)).map(x => `<details class="mais"><summary>Detalhes de ${semDem(x.arquivo)} · ${dataHora(x.quando)}</summary>${detalhes(x)}</details>`).join('')}` : ''}`
    : '';
  const porSessao = sessoes.length ? `${porModo(sessoes, modos)}<h3>Todos os treinos</h3>
    ${tabela(['Data', 'Modo', 'Tempo', 'Tiros', 'Kills', 'Acerto', 'Tiros/kill', 'Kills/min', 'Arma', 'Dispersão'], recentes(sessoes).map(x =>
    [dataHora(x.quando) + (x.juntas > 1 ? ` (${x.juntas} treinos)` : ''), { html: escolha(x, modos) }, tempo(x.minutos), x.tiros, x.kills, n(x.acerto, 0, '%'), n(x.por_kill, 1), n(x.ritmo, 1), x.arma ? nomeArma(x.arma) : '–', x.sem_dispersao ? 'desligada' : 'normal']))}
    <p class="nota">Compare apenas sessões com a mesma arma e a mesma dispersão.</p>`
    : `<div class="dica">${total ? `Até agora: ${n(total.tiros)} tiros, ${n(total.kills)} kills e ${n(total.acerto, 0, '%')} de acerto em ${total.sessoes} sessões. O mapa só guarda essa soma, então a evolução começa no seu próximo treino.`
      : 'Nenhum treino salvo no 5e_aimhub com esta conta.'}</div>`;
  return `${cabecalho('Treino', 'Sua evolução no mapa de treino 5e_aimhub: acerto, headshot e movimento.')}${comGravacao || avisos ? `<h2>Último treino gravado</h2>${avisos}${comGravacao}` : ''}<h2>Treinos no 5e_aimhub</h2>${porSessao}${COMO}`;
}
