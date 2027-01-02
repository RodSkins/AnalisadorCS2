// Tela Treino: o que as gravações e os totais do 5e_aimhub dizem, modo por modo e arma por arma.
import { dataHora, esc, media, n, qtd, svg, tempo } from './util.js';
import { cabecalho, explica, linhaDoTempo, medidor, recolhido, tabela } from './blocos.js';
import { nomeArma, silhueta } from './armas.js';
import { seloDe } from './evolucao.js';
import { rotulo, termo } from './termos.js';
import { GUIA } from './guia_treino.js';

const pc = v => n(v, 0, '%');
const semDem = nome => esc(nome.replace(/\.dem$/i, ''));
const MEDIDAS_MINIMAS = 10;  // com menos headshots medidos, passou ou faltou é acaso
const POUCOS = 5;             // linha com menos tiros que isto não diz nada: "100%" em 1 tiro engana
const segundos = ms => n(ms / 1000, 2, ' s');
const MOVIMENTO = { 'Só soltou a tecla': 'Soltou a tecla, sem frear', 'Teclas opostas juntas': 'Duas teclas opostas juntas', 'Em movimento': 'Ainda em movimento' };
/** "Mais de 30 m" no meio de uma frase. */
const naFaixa = nome => nome.replace(/^Mais de/, 'acima de').replace(/^Até/, 'até').replace(/^(?=\d)/, 'de ');
const LIXO = svg('<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>');

// um gráfico por medida, pulando os treinos em que ela não pôde ser calculada
const graficos = (lista, medidas) => `<div class="colunas">${medidas.map(([k, titulo]) => {
  const com = lista.filter(x => x[k] !== null && x[k] !== undefined);
  return com.length < 2 ? '' : linhaDoTempo(titulo, com.map(x => dataHora(x.quando).slice(0, 5)), com.map(x => +x[k].toFixed(2)));
}).join('')}</div>`;

/** O próximo nome livre: gravar com um nome repetido escreve por cima da gravação que está no disco. */
const proximoNome = nomes => `treino_${String(1 + Math.max(0, ...nomes.map(x => +(x.match(/^treino_(\d{1,4})(\.dem)?$/i)?.[1] ?? 0)))).padStart(2, '0')}`;
const passo = (texto, comando) => `<li><span>${texto}</span><div class="comando"><code>${comando}</code><button data-copiar="${comando}">Copiar</button></div></li>`;
const aMao = nomes => `<p class="nota">Cole cada comando no console do CS2, nesta ordem.</p>
  <ol>${passo('No menu do CS2, antes de abrir o mapa', 'tv_enable 0; tv_enable_dynamic 1')}${passo('No 5e_aimhub, 5 segundos depois de entrar no round', 'tv_delay 0; tv_enable 1')}
  ${passo('Logo depois, para começar a gravar', `tv_record ${proximoNome(nomes)}`)}</ol>
  <p class="nota">Precisa aparecer "Recording SourceTV replay" no console. Para terminar, saia do mapa.</p>`;
const CUIDADO = '<b>Quer mais bots?</b> Mude a quantidade, saia do mapa e abra de novo: ele guarda sua escolha. Se bots entrarem durante a gravação, ela para e o resto do treino se perde. Com o Analisador aberto, um aviso aparece no chat do jogo cerca de 1 minuto depois.';
/** `automatica`: true ou false; null quando o app não sabe onde está o CS2 e só dá para gravar à mão. */
const como = (nomes, aberto, automatica) => `<details class="mais" data-gravar${aberto ? ' open' : ''}><summary>Como gravar um treino${automatica ? ' · gravação automática ligada' : ''}</summary><div class="cx no-jogo gravar">${
  automatica === null ? aMao(nomes) : `<div class="entre"><h3>Gravação automática: ${automatica ? 'ligada' : 'desligada'}</h3><button class="${automatica ? '' : 'principal'}" data-gravar-sozinho="${automatica ? '' : '1'}">${automatica ? 'Desligar' : 'Ligar'}</button></div>
  ${automatica ? `<ol class="passos-gravar"><li>Abra o 5e_aimhub no CS2.</li><li>Espere aparecer no chat "[Analisador] Gravando o treino", uns 7 segundos depois de entrar no round.</li><li>Treine o quanto quiser e saia do mapa.</li></ol>`
    : '<p>Ligue para o CS2 gravar sozinho cada treino no 5e_aimhub, sem digitar nada. O app cria alguns arquivos pequenos na pasta de configurações do jogo; ao desligar, ele os apaga.</p>'}`}
  <p>${CUIDADO}</p><p class="nota">Treinos com menos de 3 minutos não contam, e a gravação automática deles é apagada. A leitura começa sozinha depois que você fecha o CS2.${automatica ? ' Deixe o Analisador aberto, ou abra-o entre um treino e outro: sem isso, o treino seguinte grava por cima do anterior.' : ''}</p>
  ${automatica === false ? recolhido('gravar-a-mao', 'Gravar pelo console', aMao(nomes)) : ''}</div></details>
  <details class="mais"><summary>Como acompanhar treinos sem gravação</summary><div class="dica">
  1. Treine um modo por vez no 5e_aimhub, por 3 minutos ou mais, e feche o mapa entre um e outro: cada vez que o mapa abre conta como um treino.<br>
  2. Deixe o Analisador aberto. Treinos feitos com ele fechado são somados numa linha só.<br>
  3. Depois, marque o modo de cada treino na lista "Seus treinos". Com dois do mesmo modo, a evolução aparece.</div></details>`;

// ---- partes da tela com os números de um modo, de um exercício ou de uma arma

/** Onde o primeiro movimento do mouse parou: antes da cabeça, nela ou depois. */
function chegada(g) {
  const c = g.chegada;
  if (!c || c.q < MEDIDAS_MINIMAS) return '';
  const barra = (nome, q, passou, faltou, erro) => {
    const partes = [['falta', 'parou antes', faltou], ['certo', 'chegou', q - passou - faltou], ['passa', 'passou', passou]];
    return `<div class="chegada"><div class="entre"><span>${nome}</span><small>${qtd(q, 'giro')} · parou a ${n(erro, 1, '°')} da cabeça</small></div>
      <div class="partes" role="img" aria-label="${partes.map(([, r, v]) => `${r} ${v}`).join(', ')}">${partes.map(([classe, r, v]) =>
      v ? `<i class="${classe}" style="flex:${v}" title="${r}: ${v} de ${q}">${100 * v / q >= 12 ? pc(100 * v / q) : ''}</i>` : '').join('')}</div></div>`;
  };
  const f = c.faltou / c.q, p = c.passou / c.q;
  const fala = f + p <= .4 ? 'Na maioria das vezes seu primeiro movimento já para na cabeça.'
    : f >= .5 && f >= 2 * p ? 'Seu primeiro movimento costuma parar antes da cabeça. Se isso se repetir em outros treinos, vale testar uma sensibilidade um pouco maior.'
      : p >= .5 && p >= 2 * f ? 'Seu primeiro movimento costuma passar da cabeça. Se isso se repetir em outros treinos, vale testar uma sensibilidade um pouco menor.'
        : 'Às vezes a mira para antes da cabeça, às vezes passa. O que falta é constância, não outra sensibilidade.';
  return `<div class="cx"><h3>A mira para antes da cabeça ou passa dela?</h3><p class="nota">${fala}</p>
    ${barra('<b>Todos os giros</b>', c.q, c.passou, c.faltou, c.erro)}${c.giros.length > 1 ? c.giros.map(x => barra(...x)).join('') : ''}
    <div class="chaves"><span style="--c:var(--adversario)">Parou antes</span><span style="--c:var(--bom)">Chegou (até 0,5°)</span><span style="--c:var(--destaque)">Passou</span></div>
    <p class="nota">Do fim do primeiro movimento até o tiro certo, você leva ${segundos(c.correcao_ms)} para corrigir a mira.</p>
    ${explica('A gravação não traz a posição do bot, então o ponto do headshot vale como a cabeça, e o app vê onde seu primeiro movimento parou em relação a esse ponto. Só entram headshots em que você estava parado ou devagar, com giro de 3° ou mais. No Peek e na Cravada o bot anda, então eles ficam de fora. Tiros errados ficam de fora: neles não dá para saber onde estava a cabeça.')}</div>`;
}

const caixa = (titulo, nota, corpo, extra = '') => corpo && `<div class="cx"><h3>${titulo}</h3><p class="nota">${nota}</p>${corpo}${extra}</div>`;
/** Barras de uma medida em que menos é melhor; a maior ocupa a largura toda. */
const barras = (itens, casas, fim) => { const maior = Math.max(...itens.map(i => i[1])) || 1; return itens.map(([nome, v, miudo]) =>
  `<div class="medidor"><span>${nome}</span><div class="trilho"><i style="width:${Math.round(100 * v / maior)}%"></i></div><b>${n(v, casas, fim)}</b><small>${miudo}</small></div>`).join(''); };

const ladoDe = v => v > 0 ? 'esquerda' : 'direita';
/** A rajada típica sobre um adversário a 10 m, com a primeira bala no peito. As medidas do boneco são as de `no_corpo` (motor/treino.py). */
function desenhoDaRajada(r) {
  const m = v => Math.tan(v * Math.PI / 180) * 10, pontos = [[0, 0], ...r.caminho.map(([lado, sobe]) => [-m(lado), -m(sobe)])];
  const dentro = ([x, y]) => Math.hypot(x, y + .34) <= .12 || Math.abs(x) <= .2 && y >= -.24 && y <= .4 || Math.abs(x) <= .17 && y > .4 && y <= 1.1;
  const largo = Math.max(.6, ...pontos.map(p => Math.abs(p[0]) + .12)), alto = Math.max(.6, ...pontos.map(p => .12 - p[1])), baixo = Math.max(1.15, ...pontos.map(p => p[1] + .12));
  const e = Math.min(150 / largo, 380 / (alto + baixo)), px = ([x, y]) => [Math.round(150 + x * e), Math.round((y + alto) * e)], ret = (x, y, w, h) => { const [a, b] = px([x, y]); return `x="${a}" y="${b}" width="${w * e}" height="${h * e}"`; };
  const [cx, cy] = px([0, -.34]);
  return `<svg class="rajada" width="300" height="${Math.round((alto + baixo) * e)}" role="img" aria-label="Desenho da sua rajada: ${pontos.filter(dentro).length} de ${pontos.length} balas ficam no corpo">
    <g class="boneco"><circle cx="${cx}" cy="${cy}" r="${.12 * e}"/><rect ${ret(-.2, -.24, .4, .64)} rx="8"/><rect ${ret(-.17, .4, .34, .7)} rx="6"/></g>
    <polyline points="${pontos.map(p => px(p).join(',')).join(' ')}"/>${pontos.map((p, i) => { const [x, y] = px(p); return `<circle class="${dentro(p) ? 'pega' : 'escapa'}" cx="${x}" cy="${y}" r="5"><title>${i + 1}ª bala</title></circle>${
      i === 0 || (i + 1) % 5 === 0 ? `<text x="${x + (p[0] < 0 ? -9 : 9)}" y="${y + 5}" text-anchor="${p[0] < 0 ? 'end' : 'start'}">${i + 1}</text>` : ''}`; }).join('')}</svg>`;
}
/** O que corrigir no recuo: a bala que mais foge para o lado e a que mais sobe ou desce. */
function correcoesDoRecuo(r) {
  if (!r?.caminho) return [];
  const pior = k => r.caminho.reduce((a, b, i) => Math.abs(b[k]) > Math.abs(a[0]) ? [b[k], i + 2] : a, [0, 0]), [lado, i] = pior(0), [sobe, j] = pior(1), l = [];
  if (Math.abs(lado) >= 1) l.push(`Perto da ${i}ª bala, a rajada costuma ir ${n(Math.abs(lado), 1, '°')} para a ${ladoDe(lado)}. Nesse ponto, leve o mouse mais para a ${ladoDe(-lado)}.`);
  if (Math.abs(sobe) >= 1) l.push(`Perto da ${j}ª bala, a rajada costuma ficar ${n(Math.abs(sobe), 1, '°')} ${sobe > 0 ? 'acima' : 'abaixo'} da primeira. Puxe ${sobe > 0 ? 'mais' : 'menos'} o mouse para baixo até ali.`);
  if (r.seguidas < r.balas / 2) l.push(`Na rajada típica, ${r.seguidas === 1 ? 'só a primeira bala fica' : `as ${r.seguidas} primeiras balas ficam`} no corpo a 10 m antes de uma escapar. Tente aumentar esse número antes de treinar a rajada inteira.`);
  return l;
}

/** Só no Recoil: quantas balas acertariam um adversário e quanto elas se afastam da primeira. */
function controleDoRecuo(g) {
  const r = g.recuo;
  if (!r) return '<div class="dica">Para medir o recuo, o app precisa de rajadas de 5 balas ou mais.</div>';
  const altura = v => Math.abs(v) < .3 ? 'na mesma altura' : `${n(Math.abs(v), 1, '°')} ${v > 0 ? 'acima' : 'abaixo'}`;
  const corpo = r.corpo ? `<div class="cx"><h3>Sua rajada num adversário a 10 m</h3><div class="rajada-e-nota">${desenhoDaRajada(r)}<div><p class="nota">O caminho das suas balas na rajada típica, com a primeira no peito. Os números mostram a ordem delas.</p>
      <div class="chaves"><span style="--c:var(--bom)">Acertaria</span><span class="vazada" style="--c:var(--ruim)">Passaria fora</span></div></div></div></div>
    <div class="cx"><h3>Balas que acertariam o corpo</h3><p class="nota">Da 2ª bala em diante, conforme a distância do adversário.</p>${r.corpo.map(([m, v]) => medidor(`A ${m} m`, v, '')).join('')}
      <h3>Em cada trecho da rajada, a 10 m</h3>${r.faixas.map(([nome, q, , , v]) => medidor(nome, v, qtd(q, 'bala'))).join('')}
      ${explica('O app supõe um adversário em pé, de frente e parado, com a sua primeira bala no peito, e vê onde as outras cairiam pelo ângulo da arma. O tamanho do corpo é aproximado: 40 cm de largura no tronco. A dispersão, que o jogo sorteia em cada tiro, não entra, então na partida o resultado é um pouco pior, ainda mais de longe.')}</div>` : '';
  return `<div class="colunas soltas">${corpo}<div class="cx"><h3>Quanto a rajada se espalha</h3><p class="nota">Distância de cada bala até a primeira da rajada. Barra menor é melhor.</p>
    ${barras(r.faixas.map(([nome, , desvio, sobe]) => [nome, desvio, altura(sobe)]), 1, '°')}
    ${explica('A gravação traz para onde a arma apontava em cada bala, já com o recuo. O app mede o ângulo entre cada bala e a primeira da rajada. Vale para alvo parado: se você mudou de alvo no meio da rajada, o número sobe. A dispersão, que é sorteada pelo jogo, não entra.')}</div></div>`;
}

/** Do bot aparecer até a kill, em três marcas. */
function tempoDeResposta(g) {
  const r = g.resposta;
  if (!r) return '';
  const marcas = [['Mouse começa a andar', r.mouse], ['Primeiro tiro', r.tiro], ['Kill', r.kill]].filter(x => x[1]).map(([nome, ms]) => [nome, ms / 1000, '']);
  const giros = r.giros.filter(x => x[1] >= POUCOS);
  return `<div class="cx"><h3>Seu tempo de resposta</h3><p class="nota">Contado do instante em que o bot aparece. Barra menor é melhor.</p>${barras(marcas, 2, ' s')}
    ${r.mouse ? `<p class="nota">Você reage em ${segundos(r.mouse)} e leva mais ${segundos(r.tiro - r.mouse)} para mirar e atirar.</p>` : ''}
    <p class="nota">Em 1 de cada 4 kills, você leva ${segundos(r.lento)} ou mais.</p>
    ${giros.length > 1 ? `<h3>Tempo até a kill, pelo tamanho do giro</h3>${barras(giros.map(([nome, q, ms]) => [nome, ms / 1000, qtd(q, 'kill')]), 2, ' s')}` : ''}
    ${explica(`São os valores do meio: metade das vezes você foi mais rápido, metade mais lento. ${g.modo === 'Flick' ? 'No Flick, o bot aparece quando o mapa toca o sino.' : 'No Aquecimento, o bot pode aparecer nas suas costas, e o tempo para encontrá-lo também entra.'} A reação do mouse só é medida quando ele estava parado na hora em que o bot apareceu. A gravação marca o tempo de 0,016 em 0,016 s.`)}</div>`;
}

/** Quem dá dois tiros ou mais: o segundo ajudou ou o bot já estava morto? */
function segundoTiro(g) {
  const [q, vivo, pegou, sobrou] = g.toques ?? [];
  if (!(q >= MEDIDAS_MINIMAS)) return '';
  const linha = (nome, v, cor) => `<span style="--c:var(${cor})">${nome}: <b>${v}</b></span>`;
  const partes = [['certo', pegou], ['falta', vivo - pegou], ['sobrou', sobrou]];
  return `<div class="cx"><h3>O segundo tiro ajudou?</h3><p class="nota">Nas ${q} vezes em que você deu dois tiros ou mais seguidos.</p>
    <div class="chegada"><div class="partes" role="img" aria-label="Acertou ${pegou}, errou ${vivo - pegou}, bot já morto ${sobrou}">${partes.map(([classe, v]) => v ? `<i class="${classe}" style="flex:${v}">${100 * v / q >= 12 ? pc(100 * v / q) : ''}</i>` : '').join('')}</div></div>
    <div class="chaves">${linha('Acertou', pegou, '--bom')}${linha('Errou', vivo - pegou, '--adversario')}${linha('O bot já estava morto', sobrou, '--texto-2')}</div>
    ${vivo >= MEDIDAS_MINIMAS ? `<p class="nota">Com o bot ainda vivo, o segundo tiro pegou em ${pegou} de ${vivo} vezes (${pc(100 * pegou / vivo)}).</p>` : ''}
    ${explica('Tiros dados depois que o bot morreu, antes de o próximo aparecer, não contam no acerto nem nos tiros por kill: não havia em quem acertar.')}</div>`;
}

function detalhes(g) {
  if (g.acerto === null) return g.recuo || g.modo === 'Recoil' ? controleDoRecuo(g) : '';
  const varios = (lista, f) => { const l = lista.filter(x => x[1] >= POUCOS); return l.length > 1 ? l.map(f).join('') : ''; }, longes = g.distancias.filter(d => d[1] >= POUCOS);
  const strafe = g.strafe_ms !== null && (g.movimentos.find(m => m[0] === 'Counter-strafe')?.[1] ?? 0) >= 5;
  const movimento = caixa('Acerto conforme o movimento', 'Primeiro tiro de cada rajada, conforme você se movia na hora.', varios(g.movimentos, ([nome, q, , acerto]) => medidor(MOVIMENTO[nome] ?? rotulo(nome), acerto, qtd(q, 'tiro'))),
    `${strafe ? `<p class="nota">No counter-strafe, você atira ${segundos(g.strafe_ms)} depois de ficar preciso.</p>` : ''}${explica('Calculado pelas suas teclas, com erro possível em cerca de 1 a cada 7 tiros.')}`);
  const resto = `${segundoTiro(g)}${chegada(g)}${caixa('Onde você acertou', 'De todos os tiros que pegaram no bot.', varios(g.partes, ([p, q, x]) => medidor(p, x, qtd(q, 'tiro'))))}
    ${caixa('Acerto em cada bala da rajada', 'Só tiros com o bot vivo. Mostra se vale continuar atirando ou soltar o botão.', varios(g.balas, ([b, t, a]) => medidor(b, a, qtd(t, 'tiro'))))}
    ${caixa('Tiros por kill em cada distância', 'Barra menor é melhor.', longes.length > 1 ? barras(longes.map(([d, k, , c]) => [d, c, qtd(k, 'kill')]), 1, '') : '',
    explica('Distância do bot em cada kill. Tiros errados não têm distância; eles contam na kill seguinte.'))}
    ${g.armas.length > 1 ? `<div class="cx"><h3>Cada arma que você usou</h3>${tabela(['Arma', 'Tiros', 'Acerto', 'Kills', 'Headshot', 'Tiros/kill'], g.armas.map(([a, t, ac, k, h, c]) => [nomeArma(a), t, pc(ac), k, pc(h), n(c, 1)]))}</div>` : ''}`;
  const vista = tempoDeResposta(g) + movimento;
  return `${vista && `<div class="colunas soltas">${vista}</div>`}${recolhido('mais-numeros', 'Ver mais números: onde você acertou, rajada, distância e armas', resto.trim() && `<div class="colunas soltas">${resto}</div>`)}`;
}

/** O que os números deste treino pedem para corrigir primeiro: no máximo três, como [assunto, frase]. */
function correcoes(g) {
  if (g.acerto === null) return correcoesDoRecuo(g.recuo).map(x => ['recuo', x]);
  const linha = (lista, nome) => lista.find(x => x[0] === nome), l = [];
  const correndo = g.movimentos.reduce((s, [nome, q]) => s + (nome === 'Parado' ? 0 : q), 0);
  if (g.juntas >= 5 && g.juntas >= correndo * .25) l.push(['teclas', `Em ${g.juntas} dos ${correndo} tiros dados depois de correr, as duas teclas opostas estavam apertadas (A e D, por exemplo). Uma anula a outra e você só desliza. Solte a primeira antes de apertar a oposta.`]);
  const andando = linha(g.movimentos, 'Em movimento'), parado = linha(g.movimentos, 'Counter-strafe') ?? linha(g.movimentos, 'Parado');
  if (andando?.[1] >= 10 && andando[2] >= 10 && parado?.[1] >= 10 && andando[3] < parado[3]) l.push(['andando', `Você deu ${andando[1]} tiros ainda em movimento e acertou ${pc(andando[3])}. Já parado, acertou ${pc(parado[3])}. Espere parar antes de atirar.`]);
  const [b1, b2] = g.balas;
  if (b1 && b2?.[1] >= 20 && b2[2] < b1[2] * .7) l.push(['rajada', `A primeira bala acerta ${pc(b1[2])}, e a 2ª e a 3ª, só ${pc(b2[2])}. Se errou a primeira, solte o botão, corrija a mira e atire de novo.`]);
  const cabeca = linha(g.partes, 'Cabeça'), peito = linha(g.partes, 'Peito');
  if (cabeca && peito && peito[2] >= 15) l.push(['altura', `${pc(peito[2])} dos seus acertos pegam no peito. ${g.modo === 'Flick' ? 'Leve a mira até a cabeça antes de atirar, sem parar no corpo.' : 'Deixe a mira mais alta, na altura da cabeça, antes de o bot aparecer.'}`]);
  const longe = g.distancias.filter(d => d[1] >= 10);
  if (longe.length > 1) {
    const pior = longe.reduce((a, b) => b[3] > a[3] ? b : a), melhor = longe.reduce((a, b) => b[3] < a[3] ? b : a);
    if (pior[3] >= melhor[3] * 1.3) l.push(['distancia', `Com o bot ${naFaixa(pior[0])}, você gasta ${n(pior[3], 1)} tiros por kill. Com ele ${naFaixa(melhor[0])}, gasta ${n(melhor[3], 1)}. Treine mais a primeira distância.`]);
  }
  if (g.strafe_ms > 150 && (linha(g.movimentos, 'Counter-strafe')?.[1] ?? 0) >= 10) l.push(['espera', `No counter-strafe, você já está preciso ${segundos(g.strafe_ms)} antes de atirar. Dá para atirar mais cedo.`]);
  return l.slice(0, 3);
}

/** O que o modo treina, como melhorar nele e o que os números do jogador pedem. */
function guia(nome, g) {
  const x = GUIA[nome], meus = correcoes(g).map(c => c[1]);
  const lista = itens => `<ul>${itens.map(i => `<li>${i}</li>`).join('')}</ul>`;
  if (!x) return '';
  return `<section class="cx guia-treino"><p class="frase">${x.frase}</p><div class="colunas"><div><h3>O que você treina aqui</h3>${lista(x.treina)}</div><div><h3>Como melhorar</h3>${lista(x.melhora)}</div></div>
    ${meus.length ? `<div class="meus"><h3>O que corrigir primeiro, pelos seus números</h3>${lista(meus)}</div>` : ''}</section>`;
}

/** Os números principais, com a diferença para o treino anterior do mesmo tipo. */
function principais(g, antes) {
  const cartao = (nome, v, casas, fim, explicacao, k, menor, ler = x => x[k]) => {
    const velho = antes && ler(antes), d = v === null || velho === null || velho === undefined ? null : +(v - velho).toFixed(casas);
    const mudou = d === null ? '' : d === 0 ? '<small>igual ao treino anterior</small>' : `<small class="${(d > 0) !== !!menor ? 'bom' : 'ruim'}">${d > 0 ? '▲ +' : '▼ '}${n(d, casas)} contra o anterior</small>`;
    return `<div class="cx med"><div class="nome">${nome}</div><div class="val">${n(v, casas, fim)}${mudou}</div>${fim === '%' ? `<div class="trilho"><i style="width:${v ?? 0}%"></i></div>` : ''}<p>${explicacao}</p></div>`;
  };
  const r = g.recuo;
  if (g.acerto === null) return `<div class="fila">${r?.corpo ? cartao('Balas no corpo a 10 m', r.corpo[0][1], 0, '%', 'Quantas acertariam um adversário em pé, da 2ª em diante.', '', false, x => x.recuo?.corpo?.[0][1])
    + cartao('Balas seguidas no corpo', r.seguidas, 0, '', `Na rajada típica, antes de uma escapar. Na sua melhor rajada, ${r.melhor[0]} de ${r.melhor[1]} acertariam.`, '', false, x => x.recuo?.seguidas) : ''}${g.recuo ? cartao('Distância do 1º tiro', g.recuo.desvio, 1, '°', 'Quanto as balas se afastam da primeira. Menor é melhor.', '', true, x => x.recuo?.desvio) : ''}
    ${g.recuo ? cartao('Rajadas', g.recuo.rajadas, 0, '', `De 5 balas ou mais, com ${n(g.recuo.balas)} em média.`, '', false, () => null) : ''}${cartao('Tiros', g.tiros, 0, '', `Em ${tempo(g.minutos)}.`, '', false, () => null)}</div>`;
  return `<div class="fila">${cartao('Acerto', g.acerto, 0, '%', 'De cada 100 tiros, quantos pegaram no bot.', 'acerto')}
    ${cartao(termo('hs', 'Kills na cabeça'), g.hs, 0, '%', 'Das suas kills, quantas foram headshot.', 'hs')}
    ${cartao(termo('porkill', 'Tiros por kill'), g.por_kill, 1, '', 'Quantas balas cada kill custou. Menor é melhor.', 'por_kill', true)}
    ${cartao(termo('ritmo', 'Kills por minuto'), g.ritmo, 0, '', `${qtd(g.kills, 'kill')} em ${tempo(g.minutos)}.`, 'ritmo')}
    ${g.resposta ? cartao('Tempo até a kill', g.resposta.kill / 1000, 2, ' s', 'Do bot aparecer até ele morrer. Menor é melhor.', '', true, x => x.resposta && x.resposta.kill / 1000) : ''}</div>`;
}

// ---- escolha do que ver

const botoes = (campo, itens, atual, nome, classe = '') => `<div class="escolha ${classe}" role="group" aria-label="${nome}">${itens.map(([v, texto]) =>
  `<button data-treino-campo="${campo}" data-treino-valor="${esc(v)}" aria-pressed="${v === atual}">${texto}</button>`).join('')}</div>`;

/** A parte do treino que combina com a escolha, ou null se ela não existe nele. */
function recorte(g, { modo, exercicio, arma }) {
  let x = modo ? g.modos?.find(m => m.modo === modo) : g;
  if (x && exercicio) x = x.exercicios?.find(e => e.modo === exercicio);
  if (x && arma && !(x.armas.length === 1 && x.arma === arma)) x = x.por_arma?.find(a => a.arma === arma);
  return x ? { ...x, quando: g.quando, arquivo: g.arquivo, sens: g.sens, erro: x.chegada?.q >= MEDIDAS_MINIMAS ? x.chegada.erro : null, desvio: x.recuo?.desvio, corpo: x.recuo?.corpo?.[0][1], ate_kill: x.resposta && x.resposta.kill / 1000, reacao: x.resposta?.mouse ? x.resposta.mouse / 1000 : null } : null;
}

/** Uma correção de cada modo, começando pelo mais treinado e sem repetir o assunto enquanto der. */
function prioridades(g) {
  const vistos = new Set();
  return (g.modos ?? []).toSorted((a, b) => b.minutos - a.minutos).flatMap(m => {
    const l = correcoes(m), c = l.find(x => !vistos.has(x[0])) ?? l[0];
    if (!c) return [];
    vistos.add(c[0]);
    return [{ modo: m.modo, texto: c[1] }];
  }).slice(0, 3);
}
const proximoTreino = g => {
  const l = prioridades(g);
  return l.length ? `<section class="cx guia-treino"><h2>O que corrigir no próximo treino</h2><ul class="com-botao">${l.map(({ modo, texto }) =>
    `<li><span><b>${esc(modo)}.</b> ${texto}</span><button data-treino-campo="modo" data-treino-valor="${esc(modo)}">Ver ${esc(modo)}</button></li>`).join('')}</ul></section>` : '';
};

const SEMANA = 7 * 24 * 3600;
// medida das partidas (motor/raiox.py) -> [modo do 5e_aimhub que a corrige, exercício, como fazer]
const TREINO_DE = {
  parado: ['Aquecimento', 'Counter-strafe', 'Corra para um lado, toque na tecla oposta e só atire depois de parar.'],
  inicio: ['Aquecimento', 'Parado', 'Dê um tiro por vez, na cabeça. Se errar, corrija a mira antes de atirar de novo.'],
  hs: ['Aquecimento', '', 'Mire só na cabeça, mesmo que demore mais para matar.'],
  recuo: ['Recoil', '', 'Repita as 10 primeiras balas da rajada até elas ficarem juntas.'],
  mira: ['Peek', '', 'Antes de sair da cobertura, leve a mira para onde a cabeça vai aparecer.'],
  reacao: ['Flick', '', 'Quando o bot surgir, leve a mira até ele num movimento só e dê um tiro.'],
};
const botaoTreino = (texto, qual, classe = '') => `<button class="${classe}" data-ver="treino" data-qual="${esc(qual)}">${texto}</button>`;

/** O que as partidas pedem para treinar. `s`: rota sugestoes, ou null enquanto é calculada. */
export function oQueTreinar(s, t, erro = '') {
  const cx = corpo => `<div class="cx o-que-treinar"><h3>O que treinar, pelo conjunto dos seus jogos</h3>${corpo}</div>`;
  if (!s) return cx(`<p>${erro ? `Não consegui montar a sugestão: ${esc(erro)}` : 'Juntando suas partidas...'}</p>`);
  if (s.partidas < 3) return cx('<p>Aparece depois de 3 partidas analisadas. Até lá, comece pelo Aquecimento.</p>');
  if (!s.treinar.length) return cx('<p>Nenhuma medida de mira tem ficado para trás com regularidade nos seus jogos. Mantenha o ritmo com o Aquecimento e varie os modos.</p>');
  const recentes = (t?.gravacoes ?? []).filter(g => g.quando > Date.now() / 1000 - SEMANA);
  return cx(`<ul>${s.treinar.map(x => {
    const [modo, exercicio, como] = TREINO_DE[x.chave], nome = exercicio === 'Counter-strafe' ? exercicio : modo;
    const partes = recentes.map(g => g.modos?.find(m => m.modo === modo)).map(m => exercicio ? m?.exercicios?.find(e => e.modo === exercicio) : m).filter(Boolean), feito = partes.reduce((q, m) => q + m.minutos, 0);
    const gravou = t?.gravacoes.at(-1)?.modos?.some(m => m.modo === modo);
    return `<li><div><b>${esc(x.titulo)}</b> ${seloDe(x.confianca)}<p>${esc(x.nome)}: você tem <b>${x.eu}</b>; ${esc(x.quem)} têm <b>${x.deles}</b>. Você ficou atrás em ${x.vezes[0]} das ${x.vezes[2] ? 'últimas ' : ''}${x.vezes[1]} partidas em que deu para medir.</p></div>
      <div><b>Treine: ${nome}</b><p>${como} ${feito ? `Nos últimos 7 dias, você gravou ${feito < 1 ? 'menos de 1 min' : tempo(feito)} disso.` : 'Você não gravou esse treino nos últimos 7 dias.'}</p></div>
      ${gravou ? botaoTreino('Ver como treinar', exercicio ? `${modo}/${exercicio}` : modo, 'principal') : botaoTreino('Como gravar', 'como', 'principal')}</li>`;
  }).join('')}</ul>`);
}

/** O bloco "Seu treino" do Início. O primeiro quadro (oQueTreinar) entra em [data-treinar] quando as sugestões chegam.
    `parado`: % das rajadas de rifle paradas nas partidas. */
export function treinoNoInicio(t, parado = null) {
  const { gravacoes = [], sessoes = [] } = t ?? {}, g = gravacoes.at(-1);
  // o treino gravado também entra na soma do mapa: conta uma vez só
  const todos = [...sessoes, ...gravacoes.filter(x => !sessoes.some(s => s.gravacoes?.includes(x.arquivo)))], semana = todos.filter(x => x.quando > Date.now() / 1000 - SEMANA);
  const dias = new Set(semana.map(x => dataHora(x.quando).slice(0, 10))).size, ultimo = Math.max(...todos.map(x => x.quando)), soma = k => semana.reduce((q, x) => q + x[k], 0);
  const cartao = (nome, corpo) => `<div class="cx med"><div class="nome">${nome}</div>${corpo}</div>`, dado = (nome, v) => `<div class="entre dado"><span>${nome}</span><b>${v}</b></div>`;
  const rotina = todos.length ? cartao('Últimos 7 dias', semana.length ? `<div class="val">${tempo(soma('minutos'))}</div>${dado('Dias com treino', `${dias} de 7`)}${dado('Tiros', n(soma('tiros')))}${dado(termo('kill', 'Kills'), n(soma('kills')))}`
    : `<div class="val">0 min</div><p>Seu último treino foi em ${dataHora(ultimo).slice(0, 5)}.</p>`) : '';
  const bala = i => { const b = g?.balas?.[i]; return b?.[1] >= 20 ? pc(b[2]) : null; }, recuo = g?.modos?.find(m => m.recuo?.corpo)?.recuo;
  const linhas = g ? [['Acerto da 1ª bala', bala(0)], ['Acerto da 2ª e 3ª', bala(1)], ['Balas seguidas no corpo, a 10 m', recuo && `${recuo.seguidas} de ${n(recuo.balas)}`], [termo('porkill', 'Tiros por kill'), g.por_kill && n(g.por_kill, 1)],
    ['Aqueceu?', g.mudanca && (g.mudanca.aqueceu ? 'parece que sim' : g.mudanca.caiu ? 'não, e caiu depois' : 'não deu para notar')]].filter(x => x[1]) : [];
  const gravado = linhas.length ? cartao(`Último treino gravado, ${dataHora(g.quando).slice(0, 5)}`, linhas.map(x => dado(...x)).join('')) : '';
  // só o counter-strafe se compara com a partida: nos outros exercícios você já começa parado
  const strafe = g?.modos?.find(m => m.modo === 'Aquecimento')?.exercicios?.find(e => e.modo === 'Counter-strafe')?.parado ?? null;
  const falta = strafe - parado, barra = (nome, v) => `<div class="treino-partida"><span>${nome}</span><div class="trilho"><i style="width:${v}%"></i></div><b>${n(v, 0, '%')}</b></div>`;
  const naPartida = strafe === null || parado === null ? '' : cartao('Parar antes de atirar de rifle', `${barra('No treino', strafe)}${barra('Na partida', parado)}<p>${
    falta >= 10 ? 'Você já sabe parar. Falta fazer isso na partida, antes do primeiro tiro.' : falta <= -10 ? 'Na partida você para mais do que no treino. Capriche no counter-strafe.' : 'O que você treina está aparecendo na partida.'}</p>`);
  const gravar = g ? '' : cartao('Veja mais do seu treino', `<p>Grave um treino no mapa 5e_aimhub para o app medir cada modo. Dá para ligar a gravação automática com um clique.</p>${botaoTreino('Como gravar', 'como')}`);
  return `<div class="entre"><h2>Seu treino</h2>${botaoTreino('Abrir Treino', '')}</div><div data-treinar>${oQueTreinar(null, t)}</div><div class="treino-inicio">${rotina}${gravado}${naPartida}${gravar}</div>`;
}

const HABITO = 5;  // treinos medidos: antes disso, um tempo de aquecimento seria palpite
const minutos = m => `${n(m, m % 1 ? 1 : 0)} min`;
/** Quanto o jogador costuma levar para aquecer, quando os últimos treinos concordam. */
function costume(gravacoes) {
  const l = gravacoes.filter(g => g.mudanca).slice(-10).map(g => g.mudanca);
  if (l.length < HABITO) return `<p class="nota">Um treino só não mostra seu costume. Com ${HABITO} treinos medidos, o app diz quanto tempo você costuma levar para aquecer. Por enquanto, ${l.length === 1 ? 'há 1' : `são ${l.length}`}.</p>`;
  // de cada treino, o minuto da medida que demorou mais a melhorar, ou da que caiu primeiro
  const meio = (k, qual) => { const v = l.filter(x => x[k]).map(x => qual(...Object.values(x[k]).map(y => y.minuto))).sort((a, b) => a - b); return v.length >= l.length * .6 ? [v.length, v[Math.floor(v.length / 2)]] : null; };
  const sobe = meio('aqueceu', Math.max), desce = meio('caiu', Math.min);
  return `${sobe ? `<p><b>Seu costume:</b> em ${sobe[0]} dos últimos ${l.length} treinos, você melhorou depois do começo, em geral perto dos ${minutos(sobe[1])}. Vale treinar pelo menos esse tempo antes de jogar.</p>` : ''}${
    desce ? `<p><b>Seu costume:</b> em ${desce[0]} dos últimos ${l.length} treinos, você caiu depois de um tempo, em geral perto dos ${minutos(desce[1])}. Experimente uma pausa antes disso.</p>` : ''}${
    sobe || desce ? '' : `<p class="nota">Nos últimos ${l.length} treinos, não há um padrão claro de aquecimento nem de queda.</p>`}`;
}

/** Se o jogador melhorou depois do começo do treino ou caiu no fim. Gravação lida antes de existir essa medida não tem o campo. */
function seAqueceu(g, gravacoes) {
  const q = g.mudanca;
  if (q === undefined) return '';
  if (!q) return `<h2>Você aqueceu?</h2><div class="dica">Para responder, o app precisa de pelo menos 5 minutos de gravação com tiros do mesmo modo e da mesma arma no começo e depois dele.</div>`;
  const { aqueceu, caiu, trechos: t } = q;
  const quadro = ({ acerto: a, tempo: s }, subiu) => `${a ? `<h3>Acerto: ${subiu ? 'subiu' : 'caiu'} perto dos ${minutos(a.minuto)}</h3>${medidor('Antes', a.antes, '')}${medidor('Depois', a.depois, '')}` : ''}${
    s ? `<h3>Tempo entre as kills: ${subiu ? 'caiu, o que é bom,' : 'aumentou'} perto dos ${minutos(s.minuto)}</h3>${barras([['Antes', s.antes, ''], ['Depois', s.depois, '']], 2, ' s')}` : ''}`;
  const resposta = aqueceu ? '<p><b>Parece que sim:</b> você melhorou depois do começo.</p>'
    : `<p><b>Não deu para notar.</b></p><p>${caiu ? 'O começo não foi pior do que o que veio logo depois.' : 'Seu começo foi parecido com o resto do treino. Uma melhora pequena pode passar despercebida.'}</p>`;
  return `<h2>Você aqueceu?</h2><div class="colunas"><div class="cx">${resposta}${aqueceu ? quadro(aqueceu, true) : ''}
    ${caiu ? `<p><b>Mais tarde, você caiu.</b> Pode ser cansaço, distração ou algo que você mudou no treino.</p>${quadro(caiu, false)}` : ''}${costume(gravacoes)}
    ${explica('O app só compara tiros do mesmo modo e da mesma arma, porque trocar de modo muda o acerto sem ser aquecimento. Pelo mesmo motivo, o gráfico desconta a diferença entre os modos. Recoil e Minigames ficam de fora. Os minutos são aproximados, e uma diferença que pode ser acaso não conta. A gravação mostra que o resultado mudou, não o motivo: mudar a distância ou a quantidade de bots no meio do treino também altera os números.')}</div>
    ${t.length > 2 ? linhaDoTempo('Acerto ao longo do treino (%)', t.map(([m]) => `${m} min`), t.map(x => x[1])) : ''}</div>`;
}

const TONS = { Aquecimento: '--destaque', Recoil: '--medio', Peek: '--adversario', Cravada: '--bom', Flick: '--ruim' };
/** Treino inteiro: como o tempo foi dividido e um cartão por modo. */
function modosDoTreino(g) {
  if (!g.modos?.length) return '';
  const total = g.modos.reduce((s, m) => s + m.minutos, 0) || 1, cor = m => `var(${TONS[m] ?? '--texto-2'})`, semBots = g.modos.filter(m => m.acerto === null).map(m => m.modo);
  return `<h2>O que você treinou</h2><div class="tempo-treino" aria-hidden="true">${g.modos.map(m => `<i style="flex:${m.minutos / total};background:${cor(m.modo)}" title="${esc(m.modo)}: ${tempo(m.minutos)}"></i>`).join('')}</div>
    <div class="resumo modos-treino">${g.modos.map(m => `<button data-treino-campo="modo" data-treino-valor="${esc(m.modo)}" style="--c:${cor(m.modo)}"><span class="nome">${esc(m.modo)}</span>
      <span class="val">${m.acerto === null ? m.recuo?.corpo ? pc(m.recuo.corpo[0][1]) : m.recuo ? n(m.recuo.desvio, 1, '°') : qtd(m.tiros, 'tiro') : pc(m.acerto)}</span><small>${m.acerto === null ? m.recuo?.corpo ? 'das balas no corpo a 10 m' : m.recuo ? 'de distância do 1º tiro' : 'sem acerto medido' : `de acerto · ${n(m.por_kill, 1)} tiros por kill`}</small>
      <small>${tempo(m.minutos)} · ${qtd(m.tiros, 'tiro')}</small></button>`).join('')}</div>
    <p class="nota">Clique num modo para ver os números dele e como melhorar.${semBots.length ? ` ${semBots.join(' e ')} não ${semBots.length > 1 ? 'entram' : 'entra'} na soma abaixo, porque lá o alvo não é um bot.` : ''}</p>`;
}

function evolucao(iguais, nome) {
  if (iguais.length < 2) return '';
  return `<h2>Sua evolução: ${nome}</h2>${graficos(iguais, [['corpo', 'Balas no corpo a 10 m (%)'], ['desvio', 'Distância do 1º tiro em graus (menor é melhor)'], ['acerto', 'Acerto %'], ['por_kill', 'Tiros por kill (menor é melhor)'], ['hs', 'Headshot %'], ['ate_kill', 'Tempo até a kill em segundos (menor é melhor)'], ['reacao', 'Reação do mouse em segundos (menor é melhor)'], ['erro', 'Erro da mira em graus (menor é melhor)']])}
    <details class="mais"><summary>Ver em tabela</summary>${tabela(['Data', 'Gravação', 'Arma', 'Sensibilidade', 'Tempo', 'Kills', 'Headshot', 'Parado', 'Acerto', 'Erro da mira', 'Até a kill'], iguais.toReversed().map(x =>
    [dataHora(x.quando), x.arquivo.replace(/\.dem$/i, ''), nomeArma(x.arma), x.sens ? n(x.sens, 2) : '–', tempo(x.minutos), x.kills, pc(x.hs), pc(x.parado), pc(x.acerto), n(x.erro, 1, '°'), n(x.ate_kill, 2, ' s')]))}
    <p class="nota">Compare treinos com a mesma arma. A sensibilidade é a que estava no CS2 quando a gravação foi lida.</p></details>`;
}

function gravado(gravacoes, visto) {
  const g = gravacoes.find(x => x.arquivo === visto.arquivo) ?? gravacoes.at(-1), pe = { modo: visto.modo, exercicio: visto.exercicio, arma: visto.arma };
  if (!g.modos?.some(m => m.modo === pe.modo)) pe.modo = '';
  const doModo = recorte(g, { modo: pe.modo }), exercicios = doModo.exercicios ?? [];
  if (!pe.modo || !exercicios.some(e => e.modo === pe.exercicio)) pe.exercicio = '';
  const doExercicio = recorte(g, { ...pe, arma: '' }), armas = doExercicio.por_arma ?? [];
  if (!armas.some(a => a.arma === pe.arma)) pe.arma = '';
  const x = recorte(g, pe), nome = [pe.modo || 'treino inteiro', pe.exercicio, pe.arma && nomeArma(pe.arma)].filter(Boolean).join(' · ');
  // com uma arma só, a comparação é com a mesma arma nos outros treinos
  const iguais = gravacoes.map(o => recorte(o, pe)).filter(Boolean), antes = iguais.filter(o => o.quando < g.quando && o.arma === x.arma).at(-1);
  return `<div class="cx capa-treino"><div><small>${g === gravacoes.at(-1) ? 'Último treino gravado' : 'Treino gravado'}</small><h2>${dataHora(g.quando)}</h2><p>${semDem(g.arquivo)} · ${tempo(g.minutos)}${g.sens ? ` · ${termo('sens', 'sensibilidade')} ${n(g.sens, 2)}` : ''}</p></div>
      <div class="armas-treino">${g.armas.slice(0, 5).map(([a, t]) => `<span>${silhueta(a, 'icone')}<small>${nomeArma(a)}<br>${qtd(t, 'tiro')}</small></span>`).join('')}</div></div>
    ${g.cortada ? `<div class="dica" role="note"><b>Esta gravação parou antes do fim.</b> Ela tem ${tempo(g.duracao / 60)} de um treino de ${tempo(g.aberta / 60)}; os números são só dessa parte. ${CUIDADO}</div>` : ''}
    ${g.modos?.length ? botoes('modo', [['', 'Treino inteiro'], ...g.modos.map(m => [m.modo, esc(m.modo)])], pe.modo, 'Modo do treino') : ''}
    ${exercicios.length > 1 ? botoes('exercicio', [['', 'Todo o aquecimento'], ...exercicios.map(e => [e.modo, e.modo])], pe.exercicio, 'Exercício do aquecimento', 'menor') : ''}
    ${armas.length ? botoes('arma', [['', 'Todas as armas'], ...armas.map(a => [a.arma, esc(nomeArma(a.arma))])], pe.arma, 'Arma', 'menor') : ''}
    ${pe.modo ? guia(pe.exercicio || pe.modo, x) : pe.arma ? '' : proximoTreino(g) + seAqueceu(g, gravacoes) + modosDoTreino(g)}
    <h2>${pe.modo ? 'Seus números' : 'Somando tudo'}${pe.modo || pe.arma ? `: ${esc(nome)}` : ''}</h2>${principais(x, antes)}${detalhes(x)}${evolucao(iguais, esc(nome))}`;
}

// ---- lista de treinos: o gravado e o total que o mapa salvou nele viram uma linha só

const escolhaDeModo = (s, modos) => `<select data-modo-de="${s.sessao}" aria-label="Modo do treino de ${esc(dataHora(s.quando))}">${
  ['', ...modos].map(m => `<option value="${esc(m)}"${m === s.modo ? ' selected' : ''}>${esc(m || 'marcar modo')}</option>`).join('')}</select>`;

function lista(sessoes, gravacoes, modos, apagando, aberto) {
  const itens = [...gravacoes.map(g => {
    // o total do mapa só vai junto se for todo deste treino
    const s = sessoes.find(x => x.gravacoes?.length === 1 && x.gravacoes[0] === g.arquivo);
    return { id: `g${g.arquivo}`, quando: g.quando, g, dados: { arquivo: g.arquivo, ...(s && { sessao: s.sessao }) } };
  }), ...sessoes.filter(s => !s.gravacoes?.length).map(s => ({ id: `s${s.sessao}`, quando: s.quando, s, dados: { sessao: s.sessao } }))].sort((a, b) => b.quando - a.quando);
  if (!itens.length) return '';
  const linha = ({ id, quando, g, s, dados }) => {
    const x = g ?? s, fazer = `data-apagar-treino="${esc(id)}"`;
    const acao = apagando === id ? `<div class="confirma" role="group" aria-label="Confirmar"><p>${g ? 'Apagar a gravação e todos os números deste treino?' : 'Apagar os números deste treino?'} Não dá para desfazer.</p>
        <button class="perigo" ${fazer} data-dados="${esc(JSON.stringify(dados))}">Apagar treino</button><button data-apagar-treino="">Cancelar</button></div>`
      : `<div class="fazer">${g ? `<button data-treino-campo="arquivo" data-treino-valor="${esc(g.arquivo)}" aria-pressed="${g.arquivo === aberto}">${g.arquivo === aberto ? 'Aberto acima' : 'Ver'}</button>` : escolhaDeModo(s, modos)}
        <button class="so-ic" ${fazer} title="Apagar treino" aria-label="Apagar o treino de ${esc(dataHora(quando))}">${LIXO}</button></div>`;
    return `<li><div><b>${dataHora(quando)}</b><small>${g ? `${semDem(g.arquivo)} · gravado${g.cortada ? ' só em parte' : ''}` : `sem gravação${s.juntas > 1 ? ` · ${s.juntas} treinos somados` : ''}${s.sem_dispersao ? ` · ${termo('dispersao', 'dispersão')} desligada` : ''}`}</small></div>
      <div><b>${tempo(x.minutos)}</b><small>${qtd(x.tiros, 'tiro')}</small></div><div><b>${pc(x.acerto)}</b><small>de acerto</small></div><div><b>${n(x.por_kill, 1)}</b><small>tiros por kill</small></div>
      <div class="o-que">${g ? esc(g.modos?.map(m => m.modo).join(', ') || '') : ''}<small>${g ? g.armas.slice(0, 3).map(a => nomeArma(a[0])).join(', ') : x.arma ? nomeArma(x.arma) : ''}</small></div>${acao}</li>`;
  };
  return `<h2>Seus treinos</h2><ul class="lista-treinos">${itens.slice(0, 5).map(linha).join('')}</ul>${
    recolhido('treinos', `Treinos mais antigos (${itens.length - 5})`, itens.length > 5 && `<ul class="lista-treinos">${itens.slice(5).map(linha).join('')}</ul>`, itens.slice(5).some(i => i.id === apagando))}`;
}

/** Evolução dos treinos sem gravação, que dependem do modo marcado: acerto parado e em rajada não são a mesma medida. */
function porModo(sessoes, modos) {
  return modos.map(m => [m, sessoes.filter(s => s.modo === m)]).filter(([, l]) => l.length > 1).map(([nome, l]) => {
    const d = Math.round(l.at(-1).acerto - media(l.slice(0, -1).map(s => s.acerto)));
    return `<h2>Sem gravação: ${esc(nome)}</h2><p class="nota">No último, seu acerto ficou ${d === 0 ? 'igual à' : `${qtd(Math.abs(d), 'ponto')} ${d > 0 ? 'acima da' : 'abaixo da'}`} média dos anteriores.</p>${
      graficos(l, [['acerto', 'Acerto %'], ['por_kill', 'Tiros por kill (menor é melhor)']])}`;
  }).join('');
}

/** `visto`: {arquivo, modo, exercicio, arma} escolhidos nos botões e `gravar`, se as instruções estão abertas; `apagando`: a linha da lista que espera confirmação. */
export function treino({ total, sessoes = [], gravacoes = [], modos = [], csgo = '' }, { lendo, erros, arquivos = [], automatica = null, descartados = [] }, visto = {}, apagando = null, aviso = '') {
  if (!csgo) return '<div class="dica">Primeiro defina seu jogador padrão: abra uma partida, escolha seu nome na barra lateral e clique em "Definir como padrão".</div>';
  const avisos = (lendo ? '<div class="dica">Lendo uma gravação de treino...</div>' : '') + erros.map(([arq, erro]) => `<p class="nota erro">Não consegui ler ${esc(arq)}: ${esc(erro)}</p>`).join('')
    + (descartados.length ? `<div class="dica" role="note"><b>${descartados.length === 1 ? 'Uma gravação curta foi apagada' : `${descartados.length} gravações curtas foram apagadas`}.</b> Menos de 3 minutos não conta como treino: ${descartados.map(d => `${dataHora(d.quando)} (${d.minutos < 1 ? 'menos de 1 min' : tempo(d.minutos)})`).join(', ')}. Se você treinou mais que isso, a gravação parou no meio. ${CUIDADO}</div>` : '');
  const aberto = (gravacoes.find(x => x.arquivo === visto.arquivo) ?? gravacoes.at(-1))?.arquivo;
  const vazio = `<div class="dica">${total ? `Até agora: ${n(total.tiros)} tiros, ${n(total.kills)} kills e ${n(total.acerto, 0, '%')} de acerto em ${total.sessoes} sessões. O mapa só guarda essa soma. Seu próximo treino já aparece separado aqui.`
    : 'Nenhum treino salvo no 5e_aimhub com esta conta.'}</div>`;
  return `${cabecalho('Treino', 'Seus treinos no mapa 5e_aimhub: o que você treinou, como foi e o que melhorar.')}${como([...gravacoes.map(g => g.arquivo), ...arquivos.map(a => a.nome)], visto.gravar, automatica)}${avisos}${gravacoes.length ? gravado(gravacoes, visto) : ''}
    ${lista(sessoes, gravacoes, modos, apagando, aberto) || vazio}<p class="nota erro" role="alert">${esc(aviso)}</p>${porModo(sessoes, modos)}`;
}
