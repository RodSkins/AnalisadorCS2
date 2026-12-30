// O que cada modo do 5e_aimhub treina e como melhorar nele. As opções citadas são as do próprio mapa.
const PARADO = {
  frase: 'Você fica parado e os bots aparecem à sua volta.',
  treina: ['Levar a mira até a cabeça com um movimento só.', 'Acertar o primeiro tiro, sem depender da rajada.', 'Passar rápido de um bot para o próximo.'],
  melhora: ['Comece devagar: primeiro acerte, depois acelere.', 'Dê um tiro por vez. Se errou, corrija a mira antes de atirar de novo.', 'Varie a distância dos bots entre perto, médio e longe. No jogo, você precisa das três.', 'Quando estiver fácil, faça os bots andarem.'],
};
const STRAFE = {
  frase: 'Você corre para um lado, freia com a tecla oposta e atira.',
  treina: ['Parar na hora com a tecla oposta: se vai para a direita (D), toque em A.', 'Atirar no instante em que a arma volta a ficar precisa.', 'Manter a mira na altura da cabeça enquanto anda.'],
  melhora: ['Solte a primeira tecla antes de tocar na oposta. Com as duas apertadas, você desliza.', 'Só um toque na tecla oposta: se segurar, você começa a correr para o outro lado.', 'Faça devagar até o tiro sair preciso, depois acelere.', 'Alterne direita e esquerda. Quase todo mundo tem um lado pior.'],
};
export const GUIA = {
  Aquecimento: {
    frase: 'Bots à sua volta, no estilo do Aim Botz. Serve para soltar a mão antes de jogar.',
    treina: ['Levar a mira até a cabeça e acertar o primeiro tiro.', 'Counter-strafe: correr, frear e só então atirar.', 'Trocar de alvo rápido.'],
    melhora: ['Comece parado, buscando só a cabeça. Depois passe para o counter-strafe, que é o que você usa na partida.', 'Priorize o acerto. A velocidade vem com a repetição.', 'Treine com as armas que você compra: rifle e pistola.', 'Compare Parado e Counter-strafe nos botões acima: a diferença entre os dois é o que o movimento custa à sua mira.'],
  },
  Parado: PARADO, 'Atirando parado': PARADO, 'Counter-strafe': STRAFE,
  Recoil: {
    frase: 'Rajada contra a parede ou o boneco, para aprender o recuo de cada arma.',
    treina: ['Puxar o mouse no sentido contrário ao recuo.', 'Decorar o desenho da rajada de cada arma.'],
    melhora: ['Aprenda por partes: primeiro as 10 primeiras balas, que decidem quase todo duelo.', 'Use o guia do mapa no começo. Depois desligue e repita de memória.', 'Quando a rajada estiver junta, aumente a distância do alvo.', 'Treine uma arma por vez: cada uma tem um recuo diferente.'],
  },
  Peek: {
    frase: 'Você sai da cobertura e o bot aparece.',
    treina: ['Abrir o ângulo com a mira já na altura da cabeça.', 'Parar antes de atirar.', 'Reagir ao bot que aparece fora do ponto esperado.'],
    melhora: ['Antes de sair, imagine onde vai estar a cabeça e leve a mira para lá.', 'Saia, pare, atire e volte para a cobertura. Não fique exposto depois do tiro.', 'Comece com o bot estático e passe para o dinâmico quando acertar com facilidade.', 'Treine os dois lados e alturas diferentes.'],
  },
  Cravada: {
    frase: 'Você segura um ângulo, e o bot passa correndo ou andando.',
    treina: ['Esperar com a mira parada no lugar certo.', 'Reagir quando o bot aparece, sem atirar antes.', 'Acertar um alvo que cruza a mira.'],
    melhora: ['Deixe um espaço entre a mira e a parede: com a mira colada no canto, o bot já passou quando você reage.', 'Espere o bot entrar na mira, em vez de correr atrás dele.', 'Comece com o bot andando e o vão da porta largo. Depois, aumente a velocidade e diminua o vão.', 'Se tiver, treine também com a AWP: cravar ângulo é o trabalho dela.'],
  },
  Flick: {
    frase: 'Você mira no ponto fixo, e o bot surge de repente em outro lugar.',
    treina: ['Levar a mira ao alvo num movimento rápido e único.', 'Tempo de reação.'],
    melhora: ['Solte a tensão da mão: com o braço duro, a mira passa do alvo.', 'Não atire no meio do movimento. Chegue, confirme e atire.', 'Comece com o bot perto e estático. Depois use mais distância e o bot dinâmico.', 'Treine pouco tempo por vez: cansado, você repete o erro.'],
  },
  'Áudio': {
    frase: 'Você ouve um som e aponta de onde ele veio.',
    treina: ['Descobrir a direção e a distância pelos passos.'],
    melhora: ['Use fone e a mesma configuração de som das partidas.', 'Antes de girar, decida de onde veio o som. Depois confira.', 'Repare nos sons de trás e de cima, que são os que mais confundem.'],
  },
  Minigames: {
    frase: 'Bolinhas para seguir ou clicar e teste de tempo de reação.',
    treina: ['Seguir um alvo em movimento sem perder a mira.', 'Clicar rápido e com precisão.', 'Tempo de reação.'],
    melhora: ['Ao seguir, mova o mouse sem trancos, na velocidade do alvo.', 'Use como complemento: aqui não há recuo nem movimento, como na partida.'],
  },
  'Prática': {
    frase: 'Rotas de mapas com bots em posições comuns.',
    treina: ['Prefire: atirar no canto onde o adversário costuma estar.', 'Deixar a mira pronta para o próximo canto enquanto anda.'],
    melhora: ['Faça a rota devagar, até decorar cada posição. Depois acelere.', 'Escolha mapas que você joga.', 'Limpe um canto de cada vez, sem se expor a dois.'],
  },
};
