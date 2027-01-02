// Liga tudo: barra lateral, escolha da partida e do jogador, abas.
import { dataHora, el, esc, fundoDoMapa, ler, mandar, MODOS, nomeMapa, qtd, tamanho } from './util.js';
import * as telas from './telas.js';
import { dependeDasSugestoes, evolucao } from './evolucao.js';
import { agora, perfil, tendencia } from './perfil.js';
import { clutches, clutchesGerais } from './clutches.js';
import { detalhes } from './detalhes.js';
import { oQueTreinar, treino } from './treino.js';
import { armasDaPartida, arsenal } from './arsenal.js';
import { escolherAba, montarRaiox } from './raiox.js';
import { guardarAberto, recolhido } from './blocos.js';
import { balancoDeGranadas, granadasDaPartida, minhasGranadas, resumoGranadas } from './granadas.js';
import { mapas } from './mapas.js';
import { montarMapa, recorte } from './radar.js';
import { definirVelocidade, montarReplay } from './replay.js';
import { carregarNomes, montarNomes } from './config.js';
import { apontar, skins, SKINS_INICIO } from './skins.js';
import { partidasEDemos } from './partidas.js';
import { esquecerNumeros, guardarMedidas, guardarPerfil, ligarTermos, listaDeTermos } from './termos.js';

const ABAS = [
  ['Sua partida', abaSuaPartida], ['Visão geral', telas.visaoGeral], ['Detalhes', c => abaDetalhes(c)], ['Utilitárias', c => abaUtilitarias(c)],
  ['Duelos', c => abaDuelos(c)], ['Armas', abaArmas], ['Round a round', telas.roundARound], ['Clutches', abaClutches], ['Mapa', abaMapa], ['Replay 2D', abaReplay],
];
const REPLAY = ABAS.findIndex(a => a[1] === abaReplay), ROUNDS = ABAS.findIndex(a => a[1] === telas.roundARound), DUELOS = ABAS.findIndex(a => a[0] === 'Duelos');

let estado = null;      // resposta de /api/estado
let ctx = null;         // partida aberta: { id, arquivo, data, p, eu, historico, rival, round, roundVisto }
let escolhida = null;   // id da partida selecionada, mesmo que ainda esteja sendo lida
let aba = 0;
let tela = 'inicio';    // o que ocupa a tela: ver irTela
let encerrar = null;    // para o replay que está na tela
let vez = 0;            // descarta respostas que chegam depois de o usuário já ter escolhido outra partida ou jogador
let vezTela = 0;        // o mesmo para o que é carregado dentro de uma aba

// ---- lista de partidas (cartões grandes na tela inicial, linhas simples na barra lateral, só com uma partida aberta)

const RESULTADO = { venceu: 'Vitória', perdeu: 'Derrota', empatou: 'Empate' };
function resumo(m) {
  const r = m.resumo, x = { classe: '', titulo: m.nome, placar: '', numeros: '', data: `${dataHora(m.data)}${m.modo ? ` · ${MODOS[m.modo]}` : ''}`, fundo: '',
    extra: { lendo: 'lendo a demo...', fila: estado.esperando_jogo ? 'espera o CS2 fechar' : 'na fila', erro: 'não consegui ler' }[m.situacao] || '' };
  if (!r || r.erro) return x;
  const [time, k, a, d] = r.jogadores[estado.jogador_padrao] || [], pontos = time ? [...r.pontos].reverse() : r.pontos;
  Object.assign(x, { titulo: nomeMapa(r.mapa), placar: pontos.join(':'), fundo: fundoDoMapa(r.mapa) });
  if (time !== undefined) {
    x.classe = pontos[0] > pontos[1] ? 'venceu' : pontos[0] < pontos[1] ? 'perdeu' : 'empatou';
    x.numeros = `${qtd(k, 'kill')} · ${a} assist. · ${qtd(d, 'morte')}`;
    x.extra ||= `${k}/${a}/${d}`;
  }
  return x;
}

const escrito = {};
const escrever = (id, html) => { if (escrito[id] !== html) el(id).innerHTML = escrito[id] = html; };

// números do jogador na tela inicial; refeitos ao voltar para ela e quando uma partida nova fica pronta
let perfilDe = '', vezPerfil = 0;
let sugeridas = { de: '', dados: null };  // evita refazer a conta a cada volta ao início
async function mostrarPerfil() {
  const minha = ++vezPerfil, de = perfilDe;
  let p;
  try { p = await ler('perfil'); } catch (erro) { if (minha === vezPerfil) perfilDe = ''; console.error(erro); return; }
  if (minha !== vezPerfil) return;
  const s = sugeridas.de === de ? sugeridas.dados : null, recente = estado.partidas.find(m => m.resumo?.mapa)?.resumo.mapa;
  guardarPerfil(p.partidas);
  escrever('perfil', perfil(p));
  escrever('agora', agora(p, s, recente));
  if (s || !p.jogador || !p.partidas) { mostrarNoPerfil(s ?? { tendencia: [], treinar: [], partidas: 0 }, p.treino); return; }
  // na primeira vez o cálculo leva alguns segundos: o resto da tela não espera
  try {
    const dados = await ler('sugestoes', { jogador: p.jogador });
    if (minha !== vezPerfil) return;
    sugeridas = { de, dados };
    escrever('agora', agora(p, dados, recente));
    mostrarNoPerfil(dados, p.treino);
  } catch (erro) { if (minha === vezPerfil) { escrever('agora', agora(p, null, recente, erro.message)); mostrarNoPerfil(null, p.treino, erro.message); } }
}
/** O que depende das sugestões, que chegam depois do resto do Início. */
function mostrarNoPerfil(s, t, erro) {
  const nota = el('perfil').querySelector('[data-tendencia]'), treinar = el('perfil').querySelector('[data-treinar]');
  if (nota && s?.tendencia.length) nota.innerHTML = tendencia(s);
  if (treinar) treinar.innerHTML = oQueTreinar(s, t, erro);
}

function lateral() {
  const { steam, partidas } = estado;
  el('buscar').disabled = el('biblioteca-buscar').disabled = steam.ativa;
  el('ao-abrir').checked = estado.buscar_ao_abrir;
  for (const id of ['steam-aviso', 'biblioteca-aviso']) {
    el(id).className = `aviso-steam ${steam.erro ? 'erro' : ''}`;
    el(id).innerHTML = esc(steam.texto) + (steam.progresso === null ? '' :
      ` ${Math.round(100 * steam.progresso)}%<div class="trilho"><i style="width:${100 * steam.progresso}%"></i></div>`);
  }
  mostrarPreferencias();
  porModo();
  if (document.activeElement !== el('pasta')) el('pasta').value = estado.pasta;
  el('pasta-aviso').textContent = estado.pasta_ok ? '' : 'Pasta não encontrada.';
  for (const b of document.querySelectorAll('.lateral [data-ir]')) b.setAttribute('aria-current', b.dataset.ir === tela);
  const novas = partidas.filter(m => m.situacao === 'nova').length;
  for (const id of ['ler-todas', 'biblioteca-ler']) {
    el(id).hidden = !novas;
    el(id).textContent = novas === 1 ? 'Ler a partida restante' : `Ler as ${novas} partidas restantes`;
  }
  const chave = `${estado.jogador_padrao}|${estado.preferencias.modo}|${estado.treino.feitos}|${partidas.filter(m => m.situacao === 'pronta').map(m => m.id).join('|')}`;
  if (tela === 'inicio' && chave !== perfilDe) { perfilDe = chave; mostrarPerfil(); }
  const itens = partidas.map(resumo), vazia = `<p class="nota">${estado.pasta_ok
    ? 'Nenhuma demo nesta pasta. Busque suas partidas na Steam ou escolha outra pasta em Configurações.'
    : 'A pasta das demos não foi encontrada. Escolha outra em Configurações.'}</p>`;
  escrever('partidas', itens.map((x, i) => `<button data-i="${i}" class="${x.classe}" aria-current="${
    partidas[i].id === escolhida}" title="${esc(partidas[i].nome)}"><span class="entre"><b>${esc(x.titulo)}</b><strong>${x.placar}</strong></span><small>${
    x.data}${x.extra && ` · ${x.extra}`}</small></button>`).join('') || vazia);
  // no Início, só as últimas; a lista toda fica em Partidas e demos
  escrever('grade', itens.slice(0, 3).map((x, i) => `<button data-i="${i}" class="${x.classe}" style="${x.fundo}" title="${esc(partidas[i].nome)}">
    <span class="entre"><span class="selo">${RESULTADO[x.classe] || ''}</span><small>${x.data}</small></span>
    <span class="entre"><b>${esc(x.titulo)}</b><strong>${x.placar.replace(':', ' x ')}</strong></span>
    <small>${partidas[i].situacao === 'pronta' && x.numeros || x.extra}</small></button>`).join('') || vazia);
  el('ver-todas').hidden = itens.length <= 3;
  el('ver-todas').textContent = `Ver todas (${itens.length})`;
  const lidas = partidas.filter(m => m.situacao === 'pronta');
  escrever('inicio-resumo', lidas.length ? `${qtd(lidas.length, 'partida')} ${lidas.length === 1 ? 'lida' : 'lidas'}, a mais recente de ${dataHora(Math.max(...lidas.map(m => m.data)))}.` : 'Suas partidas de CS2, lidas e explicadas.');
  mostrarBiblioteca(itens);
  contaEVersao();
  el('escolha-jogador').hidden = !ctx;
  if (ctx) {
    const sou = ctx.eu.sid === estado.jogador_padrao;
    el('padrao').hidden = sou; el('padrao-aviso').hidden = !sou;
    el('padrao-aviso').textContent = 'Este é o seu jogador padrão.';
  }
}

// ---- modo de jogo: uma escolha só, que vale para todas as telas que juntam partidas

const SOMAM = ['inicio', 'raiox', 'evolucao', 'mapas', 'armas'];
function porModo() {
  const lidas = estado.partidas.filter(m => m.situacao === 'pronta'), atual = estado.preferencias.modo, quantas = k => lidas.filter(m => m.modo === k).length, sem = lidas.filter(m => !m.modo).length;
  el('por-modo').hidden = !SOMAM.includes(tela) || !lidas.length;
  const opcoes = [['todas', 'Todas', lidas.length], ...Object.entries(MODOS).map(([k, nome]) => [k, nome, quantas(k)]).filter(([k, , n]) => k !== 'braco' || n || k === atual)];
  escrever('por-modo', `<span>Contar partidas:</span>${opcoes.map(([k, nome, n]) => `<button data-modo="${k}" aria-pressed="${k === atual}"${n || k === atual ? '' : ' disabled title="Nenhuma partida deste modo foi lida ainda"'}>${nome} <b>${n}</b></button>`).join('')}${
    atual !== 'todas' && sem ? `<small>${sem === 1 ? '1 partida antiga não diz' : `${sem} partidas antigas não dizem`} o modo e só ${sem === 1 ? 'entra' : 'entram'} em Todas.</small>` : ''}`);
}
el('por-modo').addEventListener('click', async ev => {
  const modo = ev.target.closest('[data-modo]')?.dataset.modo;
  if (!modo || modo === estado.preferencias.modo) return;
  try {
    await mandar('preferencia', { chave: 'modo', valor: modo });
    sugeridas = { de: '', dados: null }; esquecerNumeros();
    await atualizar();
    if (tela === 'evolucao') mostrarEvolucao();
    el('por-modo').querySelector(`[data-modo="${modo}"]`)?.focus();
  } catch (erro) { console.error(erro); }
});

// ---- conta e atualização

function contaEVersao() {
  const { conta: c, atualizacao: a } = estado;
  el('conta-menu').textContent = c.email || 'Entrar';
  el('conta-menu').parentElement.hidden = !c.configurada;  // sem o Supabase configurado, o botão não levaria a nada
  el('conta-menu').parentElement.title = c.email ? `Conta: ${c.email}` : 'Entrar';
  el('conta-falta').hidden = c.configurada;
  el('conta-entrar').hidden = !c.configurada || !!c.email;
  el('conta-dentro').hidden = !c.email;
  el('conta-quem').textContent = c.email || '';
  el('conta-copia').className = `nota ${c.erro ? 'erro' : ''}`;
  el('conta-copia').textContent = c.texto || (c.quando ? `Tudo salvo na nuvem. Última cópia: ${dataHora(c.quando)}.` : '');
  el('conta-sincronizar').disabled = c.ocupada;
  // sessão que caiu sozinha: o motivo aparece junto do formulário
  if (!c.email && c.erro && !el('conta-aviso').textContent) el('conta-aviso').textContent = c.texto;

  const fazendo = { procurando: 'Procurando...', baixando: 'Baixando a versão nova...', instalando: 'Instalando. O aplicativo vai fechar e abrir de novo.' }[a.situacao];
  el('versao').textContent = `Versão ${a.versao}${a.nova ? ` · há uma mais nova: ${a.nova}` : ''}`;
  el('versao-aviso').className = `aviso-steam ${a.erro ? 'erro' : ''}`;
  el('versao-aviso').innerHTML = esc(fazendo || a.texto) + (a.progresso === null ? '' :
    ` ${Math.round(100 * a.progresso)}%<div class="trilho"><i style="width:${100 * a.progresso}%"></i></div>`);
  el('versao-procurar').disabled = el('versao-atualizar').disabled = el('atualizar').disabled = !!a.situacao;
  el('versao-atualizar').hidden = el('atualizar').hidden = !a.nova;
  el('versao-atualizar').textContent = el('atualizar').lastElementChild.textContent = `Atualizar para ${a.nova}`;
  el('atualizar').title = `Atualizar para ${a.nova}`;
}

// ---- Partidas e demos

let apagando = null;  // id que espera a confirmação
let filtro = 'todas', soMapa = '', soModo = '';
function mostrarBiblioteca(resumos = estado.partidas.map(resumo)) {
  if (tela !== 'biblioteca') return;
  const itens = [...estado.partidas.map((m, i) => ({ ...resumos[i], ...m })),
    ...estado.treino.arquivos.map(m => ({ classe: '', titulo: 'Treino', placar: '', numeros: '', fundo: '', extra: '', situacao: 'pronta', treino: true, ...m }))];
  if (!itens.some(m => m.titulo === soMapa)) soMapa = '';
  const partes = partidasEDemos(itens, { filtro, mapa: soMapa, modo: soModo, apagando, pastaOk: estado.pasta_ok });
  escrever('biblioteca-resumo', partes.resumo);
  escrever('biblioteca-filtros', partes.chips);
  escrever('biblioteca-mapa', partes.mapas);
  el('biblioteca-mapa').value = soMapa;
  escrever('biblioteca-modo', partes.modos);
  el('biblioteca-modo').value = soModo;
  el('biblioteca-mapa').parentElement.hidden = el('biblioteca-modo').parentElement.hidden = filtro === 'treino';
  escrever('biblioteca-lista', partes.lista);
  if (document.activeElement !== el('apagar-dias') && el('apagar-certeza').hidden) el('apagar-dias').value = estado.apagar_dias;
}

function recolher(sim) {
  document.body.classList.toggle('recolhida', sim);
  el('recolher').lastElementChild.textContent = sim ? 'Mostrar menu' : 'Ocultar menu';
  el('recolher').setAttribute('aria-expanded', !sim);
  // só com os ícones, o nome aparece ao passar o mouse
  for (const b of document.querySelectorAll('.menu button')) b.title = sim ? b.textContent : '';
}

/** Muda de tela: 'inicio', 'biblioteca', 'partida', 'evolucao', 'armas', 'treino', 'mapas', 'skins', 'raiox', 'glossario', 'conta' ou 'config'. Quem chama desenha a partida, se for o caso. */
function irTela(nova) {
  tela = document.body.dataset.tela = nova;
  limparTela();
  el('topo').innerHTML = el('abas').innerHTML = el('painel').innerHTML = '';
  el('inicio').hidden = nova !== 'inicio';
  el('biblioteca').hidden = nova !== 'biblioteca';
  el('config').hidden = nova !== 'config';
  el('conta').hidden = nova !== 'conta';
  el('glossario').hidden = nova !== 'glossario';
  el('principal').scrollTop = 0;
  if (nova === 'inicio') perfilDe = '';
  apagando = null;
  lateral();
  if (nova === 'evolucao') mostrarEvolucao();
  if (nova === 'treino') { apagandoTreino = null; mostrarTreino(); }
  if (nova === 'armas') mostrarArmas();
  if (nova === 'skins') mostrarSkins();
  if (nova === 'mapas') mostrarMapas();
  if (nova === 'raiox') mostrarRaiox();
  if (nova === 'glossario') mostrarGlossario();
}

let relogioEstado = 0;
async function atualizar() {
  clearTimeout(relogioEstado);
  try {
    estado = await ler('estado');
    lateral();
    if (tela === 'mapas' && chaveMapas() !== mapasDe) mostrarMapas();
    if (tela === 'armas' && chaveMapas() !== armasDe) mostrarArmas();
    if (tela === 'raiox' && chaveMapas() !== raioxDe) mostrarRaiox();
    if (tela === 'treino' && JSON.stringify(estado.treino) !== treinoDe) mostrarTreino();
    let atual = estado.partidas.find(m => m.id === escolhida);
    if (!atual && escolhida) {  // a demo foi apagada sozinha, e a análise continua com outro endereço
      atual = estado.partidas.find(m => m.id === `guardada/${escolhida.split(/[\\/]/).at(-1)}`);
      if (atual) { escolhida = atual.id; if (ctx) Object.assign(ctx, { id: atual.id, guardada: true }); }
    }
    if (!atual) {
      ctx = null; escolhida = null;
      if (tela === 'partida') irTela('inicio'); else lateral();
    } else if (!ctx && atual.situacao === 'pronta') abrir(escolhida);
    else if (!ctx && atual.situacao === 'erro') esperar(`Não consegui analisar a demo: ${atual.erro}`);
  } catch (erro) { console.error(erro); }
  const ocupado = estado && (estado.steam.ativa || estado.conta.ocupada || estado.atualizacao.situacao || estado.treino.lendo || estado.partidas.some(m => m.situacao === 'lendo' || m.situacao === 'fila'));
  clearTimeout(relogioEstado);
  relogioEstado = setTimeout(atualizar, ocupado ? 800 : 5000);
}

// ---- partida

function limparTela() { vezTela++; encerrar?.(); encerrar = null; el('painel').className = ''; }
function esperar(texto) {
  if (tela !== 'partida') return;
  limparTela();
  el('topo').innerHTML = el('abas').innerHTML = '';
  el('painel').innerHTML = `<div class="espera">${esc(texto)}</div>`;
}

async function abrir(id, { round = 0, comecar = 0 } = {}) {
  const minha = ++vez;
  escolhida = id; ctx = null;
  lateral();
  const m = estado.partidas.find(x => x.id === id);
  if (m.situacao !== 'pronta') esperar('Lendo a demo... Só na primeira vez; depois ela abre na hora.');
  try {
    const p = await ler('partida', { id });
    if (minha !== vez) return;
    if (p.aguarde) { setTimeout(atualizar, 300); return; }
    if (!p.jogadores.length) throw new Error('nenhum jogador encontrado');
    p.jogadores.sort((a, b) => a.nome.localeCompare(b.nome));
    ctx = { id, guardada: m.guardada, modo: m.modo, arquivo: id.split(/[\\/]/).at(-1), data: dataHora(m.data), p, round, comecar, rival: null, historico: [] };
    el('jogador').innerHTML = p.jogadores.map(x => `<option value="${x.sid}">${esc(x.nome)}</option>`).join('');
    const eu = p.jogadores.find(x => x.sid === estado.jogador_padrao) || p.jogadores[0];
    el('jogador').value = eu.sid;
    await escolherJogador(eu.sid);
  } catch (erro) {
    if (minha === vez) esperar(`Não consegui abrir a partida: ${erro.message}`);
  }
}

async function escolherJogador(sid) {
  const minha = ++vez, atual = ctx;
  atual.eu = atual.p.jogadores.find(x => x.sid === sid);
  atual.roundVisto = null;
  const historico = await mandar('historico', { id: atual.id, jogador: sid });
  if (minha !== vez) return;
  atual.historico = historico;
  lateral();
  const { comecar } = atual;
  atual.comecar = 0;
  mostrar(comecar);
}

let treinoDe = '', dadosDoTreino = null, treinoVisto = {}, apagandoTreino = null;
const desenharTreino = (aviso = '') => { el('painel').innerHTML = treino(dadosDoTreino, estado.treino, treinoVisto, apagandoTreino, aviso); };
function escolherNoTreino({ treinoCampo: campo, treinoValor: v }) {
  const daLista = campo === 'arquivo', doCartao = campo === 'modo' && !treinoVisto.modo;
  // trocar de treino mantém o modo; trocar de modo recomeça pelo exercício inteiro
  treinoVisto = { ...treinoVisto, ...(campo === 'modo' ? { exercicio: '', arma: '' } : campo === 'exercicio' ? { arma: '' } : {}), [campo]: v };
  desenharTreino();
  if (daLista || doCartao) el('painel').querySelector('.capa-treino').scrollIntoView();  // as instruções ficam acima
  focar(`.escolha [data-treino-campo="${daLista ? 'modo' : campo}"][aria-pressed=true]`);
}
// a tela é refeita a cada escolha: as instruções continuam como o jogador deixou. O toggle não sobe até o painel, só desce
el('painel').addEventListener('toggle', e => {
  if ('gravar' in e.target.dataset) treinoVisto = { ...treinoVisto, gravar: e.target.open };
  if (e.target.dataset.guarda) guardarAberto(e.target.dataset.guarda, e.target.open);
}, true);
async function copiar(b) {
  let texto = 'Copiado';
  try { await navigator.clipboard.writeText(b.dataset.copiar); } catch {
    getSelection().selectAllChildren(b.previousElementSibling);  // sem permissão, deixa o comando selecionado
    texto = document.execCommand('copy') ? 'Copiado' : 'Use Ctrl+C';
  }
  b.textContent = texto;
  setTimeout(() => { b.textContent = 'Copiar'; }, 2000);
}
async function apagarTreino(b) {
  const { apagarTreino: id, dados } = b.dataset;
  if (!dados) {  // o primeiro clique só pergunta; o vazio desiste
    const antes = apagandoTreino;
    apagandoTreino = id || null;
    desenharTreino();
    return focar(`[data-apagar-treino="${id ? '' : CSS.escape(antes)}"]`);
  }
  b.disabled = true;
  let aviso = '';
  try { await mandar('apagar_treino', JSON.parse(dados)); } catch (erro) { aviso = erro.message; }
  apagandoTreino = null;
  await atualizar();
  await mostrarTreino(aviso);
}
async function gravarSozinho(b) {
  b.disabled = true;
  let aviso = '';
  try { await mandar('gravacao_automatica', { valor: !!b.dataset.gravarSozinho }); } catch (erro) { aviso = erro.message; }
  await atualizar();
  await mostrarTreino();
  if (aviso) alert(aviso);
  focar('[data-gravar-sozinho]');
}
async function mostrarTreino(aviso = '') {
  treinoDe = JSON.stringify(estado.treino);
  let erro;
  try { dadosDoTreino = await ler('treino'); } catch (e) { erro = e; }
  if (tela !== 'treino') return;
  if (erro) el('painel').innerHTML = `<div class="espera">${esc(erro.message)}</div>`;
  else desenharTreino(aviso);
}

el('painel').addEventListener('change', async e => {
  const { modoDe } = e.target.dataset;
  if (!modoDe) return;
  try { await mandar('treino_modo', { sessao: +modoDe, modo: e.target.value }); } catch (erro) { alert(erro.message); }
  mostrarTreino();
});

// dicas do mapa escolhido na tela; sem escolha, o jogado por último
let mapasDe = '', mapaEscolhido = null;
let vezMapas = 0, destino = '';  // quem chega por uma sugestão cai direto no bloco: '#lugares-do-mapa' ou '#suas-granadas'
const comigo = new Set();  // colegas marcados para o próximo jogo
const chaveMapas = () => JSON.stringify([estado.jogador_padrao, estado.preferencias.modo, estado.partidas.filter(m => m.situacao === 'pronta').map(m => m.id)]);
async function mostrarMapas() {
  mapasDe = chaveMapas();
  const minha = vezTela, pedido = ++vezMapas;
  let html;
  try {
    const opcoes = await ler('mapas');
    if (!opcoes.mapas.some(m => m.mapa === mapaEscolhido)) mapaEscolhido = opcoes.mapas[0].mapa;
    for (const sid of comigo) if (!opcoes.colegas.some(c => c.sid === sid)) comigo.delete(sid);
    html = mapas(opcoes, await ler('preparo', { mapa: mapaEscolhido, colegas: [...comigo].join() }), comigo);
  } catch (erro) { mapasDe = ''; html = `<div class="espera">${esc(erro.message)}</div>`; }
  if (minha !== vezTela || pedido !== vezMapas) return;
  const alvo = destino, aberto = el('painel').querySelector('#suas-granadas')?.open; destino = '';
  el('painel').innerHTML = html;
  const bloco = el('painel').querySelector('#suas-granadas');
  if (bloco) bloco.open = !!aberto || alvo === '#suas-granadas';
  if (alvo) el('painel').querySelector(alvo)?.scrollIntoView?.({ block: 'start' });
  mostrarGranadas(mapaEscolhido, () => minha === vezTela && pedido === vezMapas, alvo === '#suas-granadas');
}
/** Preenche "Suas granadas". A consulta ao CS2Util corre à parte: enquanto ela não termina, o bloco pergunta de novo. */
async function mostrarGranadas(mapa, vale, rolar, tentativas = 12) {
  const bloco = el('painel').querySelector('#suas-granadas');
  if (!bloco) return;
  try {
    const dados = await ler('granadas', { mapa });
    if (!vale()) return;
    bloco.innerHTML = minhasGranadas(dados);
    if (dados.buscando && tentativas) setTimeout(() => vale() && mostrarGranadas(mapa, vale, false, tentativas - 1), 2500);
  } catch (erro) { if (vale()) bloco.innerHTML = resumoGranadas('Suas granadas', esc(erro.message)); }
  if (rolar && vale()) bloco.scrollIntoView?.({ block: 'start' });
}

const listarTermos = () => escrever('glossario-lista', listaDeTermos(el('glossario-busca').value));
/** A lista aparece na hora; os números do jogador entram nela quando chegam. */
async function mostrarGlossario() {
  const minha = vezTela;
  listarTermos();
  const completar = async (rota, guardar) => {
    try { guardar(await ler(rota)); } catch (erro) { console.error(erro); }
    if (minha === vezTela) listarTermos();
  };
  await Promise.all([completar('perfil', r => guardarPerfil(r.partidas)), completar('raiox', r => guardarMedidas(r.medidas))]);
}

let armasDe = '', dadosDasArmas = null, armaVista = '';
async function mostrarArmas() {
  armasDe = chaveMapas();
  const minha = vezTela;
  if (!el('painel').firstChild) el('painel').innerHTML = '<div class="espera">Juntando suas partidas... Na primeira vez leva alguns segundos.</div>';
  try {
    const dados = await ler('armas');
    if (minha === vezTela) { dadosDasArmas = dados; el('painel').innerHTML = arsenal(dados, armaVista); }
  } catch (erro) { armasDe = ''; if (minha === vezTela) el('painel').innerHTML = `<div class="espera">${esc(erro.message)}</div>`; }
}
function verArma({ dataset: { verArma: arma } }) {
  armaVista = arma;
  el('painel').innerHTML = arsenal(dadosDasArmas, arma);
  el('painel').querySelector('.arma-aberta').scrollIntoView?.({ block: 'start' });
  focar(`.armas-lista [data-ver-arma="${arma}"]`);
}

// ---- skins: o inventário fica na memória; o servidor só consulta a internet de novo depois de uma hora ou pelo botão
let dadosDasSkins = { quando: 0, itens: [] }, skinVista = { ...SKINS_INICIO }, buscandoSkins = false, recadoDasSkins;
const historicoDasSkins = {};
const desenharSkins = () => { if (tela === 'skins') el('painel').innerHTML = skins(dadosDasSkins, historicoDasSkins, skinVista, buscandoSkins, recadoDasSkins); };
async function mostrarSkins(agora = false) {
  if (!buscandoSkins) {
    buscandoSkins = true;
    desenharSkins();
    try { dadosDasSkins = await ler('skins', agora ? { agora: 1 } : {}); }
    catch (erro) { dadosDasSkins = { quando: 0, itens: [], erro: erro.message }; }
    buscandoSkins = false;
  }
  desenharSkins();
}
el('painel').addEventListener('input', async ev => {
  if (!ev.target.matches('[data-skins-colar]') || !ev.target.value.trim()) return;
  try {
    const { itens, faltou } = await mandar('skins_colar', { texto: ev.target.value });
    recadoDasSkins = { texto: `Pronto: ${qtd(itens, 'item').replace('items', 'itens')}.${faltou ? ' Seu inventário é maior que isso: a Steam mandou só a primeira parte.' : ''}` };
  } catch (erro) { recadoDasSkins = { texto: erro.message, ruim: true }; return desenharSkins(); }
  mostrarSkins();
});
async function historicoDaSkin() {
  const { item, mercado } = skinVista, chave = `${mercado}|${item}`;
  if (!item || Array.isArray(historicoDasSkins[chave])) return;
  delete historicoDasSkins[chave];
  desenharSkins();
  try { historicoDasSkins[chave] = await ler('skin', { item, mercado }); } catch (erro) { historicoDasSkins[chave] = erro.message; }
  desenharSkins();
  return true;
}
async function verSkin(b) {
  const { skin, skinCampo: campo, skinValor: valor } = b.dataset;
  const antes = skinVista.item;
  if (campo) skinVista = { ...skinVista, [campo]: isNaN(valor) ? valor : +valor, ...(campo === 'tipo' && { item: '', quantas: SKINS_INICIO.quantas }) };
  else skinVista = { ...skinVista, item: skin === antes ? '' : skin };
  desenharSkins();
  const foco = campo ? `[data-skin-campo="${campo}"][data-skin-valor="${valor}"]` : `.skin[data-skin="${CSS.escape(skin || antes)}"]`;
  focar(foco);
  if (!campo && skinVista.item) el('painel').querySelector('.skin-aberta')?.scrollIntoView?.({ block: 'nearest' });
  if (await historicoDaSkin() && tela === 'skins' && document.activeElement === document.body) focar(foco);
}
el('painel').addEventListener('pointermove', ev => {
  const caixa = ev.target.closest?.('.preco');
  if (!caixa) return;
  const { left, width } = caixa.getBoundingClientRect();
  apontar(caixa, 100 * (ev.clientX - left) / width);
});
el('painel').addEventListener('keydown', ev => {
  const passo = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
  if (!passo || !ev.target.matches('.preco')) return;
  ev.preventDefault();
  apontar(ev.target, 0, passo);
});

let raioxDe = '';
async function mostrarRaiox() {
  raioxDe = chaveMapas();
  const minha = vezTela, raiz = document.createElement('div');
  if (!el('painel').firstChild) el('painel').innerHTML = '<div class="espera">Cruzando suas partidas... Na primeira vez leva alguns segundos.</div>';
  try {
    await montarRaiox(raiz, escopo => ler('raiox', { escopo }), abrirNoReplay, ids => ler('balanco', { ids }));
    if (minha === vezTela) el('painel').replaceChildren(raiz);
  } catch (erro) { raioxDe = ''; if (minha === vezTela) el('painel').innerHTML = `<div class="espera">${esc(erro.message)}</div>`; }
}

/** Abre a partida direto no replay, 4 s antes do instante pedido. */
function abrirNoReplay(id, round, seg) {
  if (!estado.partidas.some(m => m.id === id)) return;
  const comecar = Math.max(0, seg - 4);
  aba = REPLAY;
  irTela('partida');
  if (ctx && id === escolhida) { ctx.round = round; mostrar(comecar); } else abrir(id, { round, comecar });
}

let evo = { aba: 0, medida: 'rating', historico: null, s: null, erro: '' };
const desenharEvolucao = () => { el('painel').innerHTML = evolucao(evo); };
async function mostrarEvolucao() {
  // o jogador escolhido na partida aberta; sem nenhuma, o padrão
  const jogador = ctx?.eu?.sid || estado.jogador_padrao || '0', minha = vezTela;
  if (!el('painel').firstChild) el('painel').innerHTML = '<div class="espera">Juntando suas partidas...</div>';
  try {
    const historico = await ler('historico', { jogador });
    if (minha !== vezTela) return;
    evo = { ...evo, nome: ctx?.eu?.nome, historico, s: null, erro: '' };
    desenharEvolucao();
  } catch (erro) { if (minha === vezTela) el('painel').innerHTML = `<div class="espera">${esc(erro.message)}</div>`; return; }
  // chegam depois do resto: na primeira vez o cálculo leva alguns segundos
  try { const s = await ler('sugestoes', { jogador }); if (minha !== vezTela) return; evo.s = s; }
  catch (erro) { if (minha !== vezTela) return; evo.erro = erro.message; }
  if (dependeDasSugestoes(evo.aba)) desenharEvolucao();  // nas outras, redesenhar só fecharia o que está aberto
}

function mostrar(comecar = 0) {
  if (tela === 'evolucao') mostrarEvolucao();
  if (tela !== 'partida') return;
  limparTela();
  el('topo').innerHTML = telas.topo(ctx);
  el('abas').innerHTML = ABAS.map(([nome], i) => `<button role="tab" data-aba="${i}" aria-selected="${i === aba}">${nome}</button>`).join('');
  el('abas').querySelector('[aria-selected=true]').scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
  const html = ABAS[aba][1](ctx, comecar);
  if (typeof html === 'string') el('painel').innerHTML = html;
}

function abaSuaPartida(c) {
  el('painel').innerHTML = telas.suaPartida(c);
  for (const tela of el('painel').querySelectorAll('[data-recorte]')) {
    const duelos = tela.dataset.recorte.split(',').map(i => c.p.mortes[i]).map(m => m.de === c.eu.sid ? { matou: true, pos: m.pde, pos_rival: m.pem } : { matou: false, pos: m.pem, pos_rival: m.pde });
    recorte(tela, c.p, duelos).catch(() => tela.remove());
  }
}

/** Desenha já com o que está na partida e de novo quando chega a rota detalhes, pedida uma vez por partida. */
function comDetalhes(c, desenhar) {
  const minha = vezTela;
  el('painel').innerHTML = desenhar(c.extra ?? null);
  if (c.extra) return;
  const chegou = extra => {
    if (minha !== vezTela) return;
    const d = document.activeElement?.dataset || {}, foco = ['rival', 'parte', 'modoUtil'].find(k => k in d);
    el('painel').innerHTML = desenhar(extra);
    if (foco) focar(`[data-${foco === 'modoUtil' ? 'modo-util' : foco}="${d[foco]}"]`);
  };
  c.pedido ??= ler('detalhes', { id: c.id });
  c.pedido.then(r => { c.extra = r; chegou(r); }, erro => { c.pedido = null; console.error(erro); chegou({ erro: erro.message }); });
}
let parteAberta = 'geral', ladoAbertura = 0, modoUtil = 'total';  // valem enquanto o app está aberto
const abaDetalhes = c => comDetalhes(c, extra => detalhes(c, parteAberta, ladoAbertura, extra));
const abaUtilitarias = c => comDetalhes(c, extra => (extra?.balanco ? balancoDeGranadas(extra.balanco[c.eu.sid], 'nesta partida') : `<div class="cx"><p>${extra ? 'Não consegui comparar suas granadas nesta partida.' : 'Comparando suas granadas com as dos outros...'}</p></div>`)
  + recolhido('uma', 'Ver cada smoke e flash no replay', granadasDaPartida(c.p, extra?.granadas?.[c.eu.sid])) + recolhido('tabela', 'Ver a tabela dos 10 jogadores', telas.utilitarias(c, modoUtil, extra)));
const abaDuelos = c => comDetalhes(c, extra => telas.duelos(c, extra));

async function abaClutches(c) {
  const minha = vezTela, painel = el('painel');
  painel.innerHTML = '<div class="espera">Procurando os clutches...</div>';
  try {
    const dela = await (c.clutches ??= ler('clutches', { id: c.id }));
    if (minha !== vezTela) return;
    painel.innerHTML = clutches(c, dela, c.ladoClutch);
    if (c.ladoClutch !== undefined) focar(`[data-lado-clutch="${c.ladoClutch}"]`);
    const geral = await ler('clutches', { jogador: c.eu.sid });
    if (minha === vezTela) painel.querySelector('[data-geral]').innerHTML = clutchesGerais(geral);
  } catch (erro) {
    c.clutches = null;
    console.error(erro);
    if (minha === vezTela) (painel.querySelector('[data-geral]') || painel).innerHTML = `<div class="dica">Não consegui juntar os clutches: ${esc(erro.message)}</div>`;
  }
}

async function abaArmas(c) {
  const minha = vezTela, painel = el('painel'), desenhar = (dela, geral) => { if (minha === vezTela) painel.innerHTML = armasDaPartida(c.eu, dela[c.eu.sid] || {}, geral, estado.jogador_padrao); };
  painel.innerHTML = '<div class="espera">Juntando as armas...</div>';
  try {
    const dela = await (c.armas ??= ler('armas', { id: c.id }));
    desenhar(dela, null);
    desenhar(dela, await ler('armas', { jogador: c.eu.sid }));
  } catch (erro) {
    c.armas = null;
    console.error(erro);
    if (minha === vezTela) painel.innerHTML = `<div class="dica">Não consegui juntar as armas: ${esc(erro.message)}</div>`;
  }
}

function abaMapa(c) {
  if (!c.p.radar) return '<div class="dica">Sem radar para este mapa.</div>';
  const minha = vezTela;
  montarMapa(el('painel'), c).catch(erro => { if (minha === vezTela) el('painel').innerHTML = `<div class="espera">${esc(erro.message)}</div>`; });
}

async function abaReplay(c, comecar) {
  const painel = el('painel');
  if (!c.p.radar) { painel.innerHTML = '<div class="dica">Sem radar para este mapa.</div>'; return; }
  const minha = vezTela;
  painel.className = 'replay';
  painel.innerHTML = '<div class="espera">Abrindo o replay...</div>';
  try {
    const fim = await montarReplay(painel, { p: c.p, eu: c.eu, round: c.round, comecar,
      buscarRound: n => ler('round', { id: c.id, n }), aoMudar: n => { c.round = n; }, emUso: () => minha === vezTela });
    if (minha !== vezTela) { fim(); return; }
    encerrar = fim;
  } catch (erro) {
    console.error(erro);
    if (minha === vezTela) painel.innerHTML = `<div class="dica">Não consegui abrir o replay: ${esc(erro.message)}</div>`;
  }
}

// ---- cliques

el('abas').onclick = ev => {
  const b = ev.target.closest('[data-aba]');
  if (b) { aba = +b.dataset.aba; mostrar(); }
};
function verSugestao({ dataset: { ver, qual } }) {
  if (ver === 'raiox') escolherAba(+qual);
  else if (ver === 'evolucao') evo.aba = +qual;
  else if (ver === 'armas') armaVista = qual;
  else if (ver === 'treino') treinoVisto = qual === 'como' ? { gravar: true } : { gravar: treinoVisto.gravar, modo: qual.split('/')[0], exercicio: qual.split('/')[1] };
  else { mapaEscolhido = qual || mapaEscolhido; destino = ver === 'granadas' ? '#suas-granadas' : qual ? '#lugares-do-mapa' : ''; }
  irTela(ver === 'granadas' ? 'mapas' : ver);
}
el('agora').onclick = el('perfil').onclick = ev => {
  const b = ev.target.closest('[data-ver]');
  if (b) verSugestao(b);
};
/** Mostra um round na aba Round a round, com o foco no botão dele. */
function verRound(round) {
  const jaNaAba = aba === ROUNDS;
  ctx.roundVisto = round; aba = ROUNDS;
  mostrar();
  focar(`[data-ver-round="${round}"]`, jaNaAba);
}
// a aba foi redesenhada: devolve o foco ao botão clicado
const focar = (seletor, parado = true) => el('painel').querySelector(seletor)?.focus({ preventScroll: parado });
el('topo').onclick = ev => {
  const b = ev.target.closest('[data-ver-round]');
  if (b) verRound(+b.dataset.verRound);
};
el('glossario-busca').oninput = listarTermos;
el('painel').onclick = ev => {
  const b = ev.target.closest('button');
  if (!b) return;
  if (b.dataset.ver) verSugestao(b);
  else if (b.dataset.verRound) verRound(+b.dataset.verRound);
  else if (b.dataset.rival) {
    const jaNaAba = aba === DUELOS;
    ctx.rival = b.dataset.rival; aba = DUELOS;
    mostrar();
    if (!jaNaAba) el('principal').scrollTop = 0;
    focar(`[data-rival="${ctx.rival}"]`);
  }
  else if (b.dataset.parte) { parteAberta = b.dataset.parte; mostrar(); focar(`[data-parte="${parteAberta}"]`); }
  else if (b.dataset.verArma) verArma(b);
  else if (b.dataset.copiar) copiar(b);
  else if (b.dataset.skin !== undefined || b.dataset.skinCampo) verSkin(b);
  else if (b.dataset.skinsAtualizar !== undefined) mostrarSkins(true);
  else if (b.dataset.treinoCampo) escolherNoTreino(b.dataset);
  else if (b.dataset.apagarTreino !== undefined) apagarTreino(b);
  else if (b.dataset.gravarSozinho !== undefined) gravarSozinho(b);
  else if (b.dataset.lado) { ladoAbertura = +b.dataset.lado; mostrar(); focar(`[data-lado="${ladoAbertura}"]`); }
  else if (b.dataset.ladoClutch) { ctx.ladoClutch = +b.dataset.ladoClutch; mostrar(); }
  else if (b.dataset.modoUtil) { modoUtil = b.dataset.modoUtil; mostrar(); focar(`[data-modo-util="${modoUtil}"]`); }
  else if (b.dataset.clutch) abrirNoReplay(b.dataset.clutch, +b.dataset.noRound, +b.dataset.noSeg);
  else if (b.dataset.evo) { evo.aba = +b.dataset.evo; desenharEvolucao(); focar(`[data-evo="${evo.aba}"]`); }
  else if (b.dataset.medida) {
    evo.medida = b.dataset.medida;
    desenharEvolucao(); focar(`[data-medida="${evo.medida}"]`);
  }
  else if (b.dataset.mapa) { mapaEscolhido = b.dataset.mapa; mostrarMapas(); }
  else if (b.dataset.colega) { if (!comigo.delete(b.dataset.colega)) comigo.add(b.dataset.colega); mostrarMapas(); }
  else if (b.dataset.replay) { ctx.round = +b.dataset.replay; aba = REPLAY; mostrar(Math.max(0, b.dataset.seg - 4)); }
  else if (b.dataset.jogo) {
    const caixa = b.closest('.corpo') || b.parentElement, aberto = caixa.querySelector('.no-jogo');
    if (aberto) aberto.remove(); else caixa.insertAdjacentHTML('beforeend', telas.comandosDoJogo(ctx.id, b.dataset.jogo));
  }
};
el('painel').addEventListener('change', ev => {
  if (ev.target.matches('[data-outro-colega]') && ev.target.value) { comigo.add(ev.target.value); mostrarMapas(); }
});
el('partidas').onclick = el('grade').onclick = ev => {
  const b = ev.target.closest('[data-i]');
  if (!b) return;
  verPartida(estado.partidas[b.dataset.i].id);
};
function verPartida(id) {
  irTela('partida');
  if (ctx && id === escolhida) mostrar(); else abrir(id);
}
for (const b of document.querySelectorAll('[data-ir]')) b.onclick = () => {
  if (!estado) return;
  irTela(b.dataset.ir);
};
el('recolher').onclick = () => recolher(!document.body.classList.contains('recolhida'));
el('jogador').onchange = ev => escolherJogador(ev.target.value).catch(erro => esperar(erro.message));

const acao = (id, evento, fazer, alvo = 'pasta-aviso') => el(id).addEventListener(evento, async () => {
  try { await fazer(); await atualizar(); } catch (erro) { el(alvo).hidden = false; el(alvo).textContent = erro.message; }
});
acao('buscar', 'click', () => mandar('steam'), 'steam-aviso');
acao('ao-abrir', 'change', () => mandar('steam_ao_abrir', { valor: el('ao-abrir').checked }));
acao('ler-todas', 'click', () => mandar('ler_todas'), 'steam-aviso');
acao('pasta', 'change', () => mandar('pasta', { pasta: el('pasta').value }));
acao('padrao', 'click', async () => { await mandar('jogador', { id: ctx.eu.sid }); esquecerNumeros(); }, 'padrao-aviso');
async function mudarPrazo(certeza) {
  const caixa = el('apagar-certeza'), r = await mandar('apagar_dias', { dias: +el('apagar-dias').value, certeza });
  caixa.hidden = !r.confirmar;
  if (r.confirmar) caixa.querySelector('p').textContent = `Com este prazo, ${r.confirmar === 1 ? '1 demo já analisada será apagada' : `${r.confirmar} demos já analisadas serão apagadas`} agora (${tamanho(r.tamanho)}). As análises e o replay 2D continuam.`;
}
acao('apagar-dias', 'change', () => mudarPrazo(false), 'demos-aviso');
el('apagar-certeza').addEventListener('click', async ev => {
  const b = ev.target.closest('button');
  if (!b) return;
  try { if (b.className) await mudarPrazo(true); else { el('apagar-certeza').hidden = true; el('apagar-dias').value = estado.apagar_dias; } el('apagar-dias').focus(); await atualizar(); }
  catch (erro) { el('demos-aviso').textContent = erro.message; }
});
acao('biblioteca-buscar', 'click', () => mandar('steam'), 'biblioteca-aviso');
acao('biblioteca-ler', 'click', () => mandar('ler_todas'), 'biblioteca-aviso');
el('biblioteca-modo').onchange = ev => { soModo = ev.target.value; apagando = null; mostrarBiblioteca(); };
el('biblioteca-mapa').onchange = ev => { soMapa = ev.target.value; apagando = null; mostrarBiblioteca(); };
const focarNaLista = seletor => el('biblioteca').querySelector(seletor)?.focus();
const desistir = () => { const id = apagando; apagando = null; mostrarBiblioteca(); focarNaLista(`[data-apagar="${CSS.escape(id)}"]`); };
el('biblioteca').addEventListener('keydown', ev => { if (ev.key === 'Escape' && apagando) desistir(); });
el('biblioteca').addEventListener('click', async ev => {
  const b = ev.target.closest('button'), d = b?.dataset;
  if (!b) return;
  const mudarFiltro = novo => { filtro = novo; apagando = null; mostrarBiblioteca(); focarNaLista(`[data-filtro="${filtro}"]`); };
  if (d.filtro) mudarFiltro(d.filtro);
  else if ('limpar' in d) { soMapa = soModo = ''; mudarFiltro('todas'); }
  else if ('verTreino' in d) irTela('treino');
  else if (d.abrirPartida) verPartida(d.abrirPartida);
  else if (d.abrirReplay) abrirNoReplay(d.abrirReplay, 0, 0);
  else if (d.analisar) {
    b.disabled = true;
    try { await ler('partida', { id: d.analisar }); } catch (erro) { el('demos-aviso').textContent = erro.message; }  // só pede a leitura; a lista mostra o andamento
    await atualizar();
    b.disabled = false;  // se nada mudou, a lista não foi refeita
  } else if (d.apagar === '') desistir();
  else if (d.apagar && !d.certeza) { el('demos-aviso').textContent = ''; apagando = d.apagar; mostrarBiblioteca(); focarNaLista('[data-apagar=""]'); }
  else if (d.apagar) {
    b.disabled = true;
    try { await mandar('apagar', { id: d.apagar }); } catch (erro) { el('demos-aviso').textContent = erro.message; }
    apagando = null;
    await atualizar();
    focarNaLista(`[data-filtro="${filtro}"]`);
  }
});
// ---- configurações

const camposDePreferencia = [...el('config').querySelectorAll('[data-pref]')];
function mostrarPreferencias() {
  const p = estado.preferencias;
  document.documentElement.dataset.destaque = p.destaque;
  for (const c of camposDePreferencia) {
    if (c === document.activeElement) continue;
    if (c.type === 'checkbox') c.checked = p[c.dataset.pref];
    else if (c.type === 'radio') c.checked = p.destaque === c.value;
    else c.value = String(p[c.dataset.pref]);
  }
}
for (const c of camposDePreferencia) c.onchange = async () => {
  const chave = c.dataset.pref, valor = c.type === 'checkbox' ? c.checked : ['conjunto', 'velocidade'].includes(chave) ? +c.value : c.value;
  el('config-aviso').textContent = '';
  try {
    await mandar('preferencia', { chave, valor });
    if (chave === 'velocidade') definirVelocidade(valor);
    if (chave === 'conjunto') { sugeridas = { de: '', dados: null }; esquecerNumeros(); }
    await atualizar();
  } catch (erro) { el('config-aviso').textContent = erro.message; }
};
let nomesAbertos = false;
function abrirSecao(qual) {
  for (const b of el('config-secoes').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.secao === qual);
  for (const s of el('config').querySelectorAll('[data-de-secao]')) s.hidden = s.dataset.deSecao !== qual;
  if (qual !== 'nomes' || nomesAbertos) return;
  nomesAbertos = true;
  const jogado = estado?.partidas.find(m => m.resumo?.mapa)?.resumo.mapa;
  montarNomes(el('nomes-mapa'), { inicial: jogado || 'de_mirage', aoMudar: () => {
    sugeridas = { de: '', dados: null };
    const c = ctx;  // a partida aberta também passa a usar os lugares novos
    if (c) ler('partida', { id: c.id }).then(p => { if (p.mortes) c.p.mortes = p.mortes; }).catch(() => {});
  } })
    .catch(erro => { nomesAbertos = false; el('nomes-mapa').textContent = erro.message; });
}
el('config-secoes').onclick = ev => { const b = ev.target.closest('button'); if (b) abrirSecao(b.dataset.secao); };
abrirSecao('geral');
acao('conta-sincronizar', 'click', () => mandar('conta_sincronizar'), 'conta-copia');
acao('conta-sair', 'click', async () => { el('conta-aviso').textContent = ''; await mandar('conta_sair'); }, 'conta-copia');
acao('versao-procurar', 'click', () => mandar('atualizacao_procurar'), 'versao-aviso');
for (const id of ['atualizar', 'versao-atualizar']) el(id).onclick = async () => {
  irTela('config');
  abrirSecao('versao');
  try { await mandar('atualizar'); await atualizar(); } catch (erro) { el('versao-aviso').className = 'aviso-steam erro'; el('versao-aviso').textContent = erro.message; }
  el('versao-aviso').scrollIntoView?.({ block: 'center' });
};
el('conta-entrar').onsubmit = async ev => {
  ev.preventDefault();
  const aviso = el('conta-aviso'), botoes = ev.target.querySelectorAll('button'), travar = sim => botoes.forEach(b => { b.disabled = sim; });
  const rota = ev.submitter?.value || 'conta_entrar', senha = el('conta-senha').value;
  aviso.className = 'nota'; aviso.textContent = 'Um momento...';
  travar(true);
  try {
    aviso.textContent = (await mandar(rota, { email: el('conta-email').value, senha })).aviso || '';
    el('conta-senha').value = '';
    await atualizar();
  } catch (erro) { aviso.className = 'nota erro'; aviso.textContent = erro.message; }
  travar(false);
};
async function procurarDemo() {
  const { id } = await mandar('procurar');
  if (!id) return;
  estado = await ler('estado');
  irTela('partida');
  await abrir(id);
}
acao('procurar', 'click', procurarDemo);
acao('biblioteca-procurar', 'click', procurarDemo, 'biblioteca-aviso');

ligarTermos();
recolher(false);
await carregarNomes().catch(() => {});
await atualizar();
if (estado) {
  definirVelocidade(estado.preferencias.velocidade);
  // só se ninguém clicou em nada enquanto carregava
  if (tela === 'inicio' && estado.preferencias.tela !== 'inicio') irTela(estado.preferencias.tela);
}
