// "Meus produtos": diz se um item de edital é o que a empresa vende. Sem IA e sem rede.
const SOLTAS = new Set("de da do das dos em com para e a o ao tipo in natura".split(" "));
// Palavra que, vindo ANTES do produto, muda o que se compra: "vinagre de maçã" não é maçã, "biscoito de leite" não é leite.
const OUTRO_PRODUTO = new Set(("achocolatado amido azeite bala barra bebida biscoito bolacha bolinho bolo caldo cereal cesta cha chocolate bombom mariola composto concentrado creme doce essencia extrato farelo farinha fecula flocao flocos fuba gelatina geleia " +
  "goma hamburguer iogurte leite macarrao maionese margarina massa milharina mingau mistura molho nectar oleo pao pascoa picole pipoca pirulito polpa polvilho preparado pudim queijo refresco refrigerante rosca rosquinha salgadinho sorvete suco tempero torrada vinagre xarope").split(" "));
// E a palavra que, vindo logo DEPOIS, também muda: "leite de coco", "batata palha".
const VIRA_OUTRO: Record<string, string[]> = { leite: ["coco", "condensado", "soja", "amendoa", "aveia"], ovo: ["pascoa", "chocolate"], batata: ["palha", "chip", "frita"], milho: ["pipoca"], coco: ["ralado"], cafe: ["manha"], pao: ["queijo"], uva: ["passa"], ameixa: ["seca", "preta"] };
// Também são adjetivo ou complemento ("batata doce", "pão de sal", "couve manteiga", "carne chã"): só valem abrindo a descrição.
const SO_ABRINDO = new Set("doce polpa salgado sal manteiga cha sonho".split(" "));
const EMBALAGEM = new Set("pacote pct caixa cx lote unico saco kit po".split(" "));
const INICIO = 7; // o produto precisa aparecer entre as primeiras palavras; o resto da descrição é ingrediente, embalagem e exigência

export const GRUPOS: Record<string, { nome: string; produtos: string[] }> = {
  hortifruti: { nome: "Hortifruti", produtos: ("abacate,abacaxi,abóbora,abobrinha,ameixa,acelga,agrião,alface,alho,banana,batata,batata doce,berinjela,beterraba,brócolis,cará,cebola,cebolinha,cenoura,cheiro verde,chuchu,coentro,couve,couve flor,espinafre,gengibre," +
    "goiaba,inhame,jiló,kiwi,laranja,limão,maçã,mamão,mandioca,manga,maracujá,melancia,melão,mexerica,morango,moranga,ovo,pepino,pera,pimentão,quiabo,repolho,rúcula,salsa,salsinha,tangerina,tomate,uva,vagem").split(",") },
  carnes: { nome: "Carnes e frios", produtos: "acém,alcatra,apresuntado,bacon,bisteca,carne,costela,coxa,coxão,fígado,filé,frango,linguiça,lombo,mortadela,músculo,paleta,patinho,peito,peixe,pernil,presunto,salame,salsicha,sobrecoxa,tilápia,toucinho".split(",") },
  padaria: { nome: "Padaria", produtos: "bolo,broa,pão,pão de queijo,rosca,rosquinha,salgado,sonho,torta".split(",") },
  laticinios: { nome: "Leite e derivados", produtos: "bebida láctea,creme de leite,iogurte,leite,leite condensado,leite em pó,manteiga,muçarela,mussarela,queijo,requeijão,ricota".split(",") },
  mercearia: { nome: "Mercearia", produtos: ("achocolatado,açúcar,adoçante,amendoim,amido,arroz,atum,aveia,azeite,azeitona,batata palha,bicarbonato,biscoito,bolacha,cacau,açafrão,café,caldo,canela,cesta básica,colorífico,coloral,cravo,louro,canjica,canjiquinha,chá,coco ralado,colorau,ervilha,extrato de tomate,farinha,feijão,fermento,fubá,gelatina,ketchup,leite de coco,leite de soja," +
    "lentilha,macarrão,maionese,margarina,milho,milho de pipoca,molho de tomate,mostarda,óleo,orégano,pimenta,polvilho,proteína de soja,sal,sardinha,tapioca,tempero,trigo,vinagre").split(",") },
  doces: { nome: "Doces e sobremesas", produtos: "bala,bombom,chocolate,doce,goiabada,paçoca,picolé,pirulito,sorvete".split(",") },
  bebidas: { nome: "Bebidas e polpas", produtos: "água mineral,néctar,polpa,refresco,refrigerante,suco".split(",") },
};

export const norm = (t: string) => String(t ?? "").replace(/<[^>]*>/g, " ").replace(/([A-ZÀ-Ü]{2,})(?=[A-ZÀ-Ü][a-zà-ü])/g, "$1 ").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
// Singular aproximado, igual dos dois lados da comparação.
const raiz = (p: string) => p.length < 4 ? p : p.replace(/(oes|aes|aos)$/, "ao").replace(/ns$/, "m").replace(/ais$/, "al").replace(/eis$/, "el").replace(/([rz])es$/, "$1").replace(/([^s])s$/, "$1");
export const palavras = (t: string) => norm(t).split(" ").filter((p) => p && !SOLTAS.has(p)).map(raiz);

type Alvo = { ordem: number; nome: string; c: string[] };
export type Produto = { nome: string; chaves: string[][]; indice?: { porPalavra: Map<string, Alvo[]>; longas: Alvo[] } };
// O que o cliente escreveu (ou o nome de um grupo) vira a lista de palavras a procurar.
export const preparar = (produtos: string[]): Produto[] => produtos.map((nome) => {
  const g = Object.values(GRUPOS).find((g) => norm(g.nome) === norm(nome));
  return { nome: g?.nome ?? nome, chaves: (g?.produtos ?? [nome]).map(palavras).filter((c) => c.length) };
});

// Índice pela primeira palavra de cada produto, guardado no primeiro da lista: cinco estados grandes são uns 90 mil itens, e a função do servidor tem 2 s de processador.
function indice(produtos: Produto[]) {
  if (produtos[0].indice) return produtos[0].indice;
  const porPalavra = new Map<string, Alvo[]>(), longas: Alvo[] = []; let ordem = 0;
  for (const p of produtos) for (const c of p.chaves) {
    const a = { ordem: ordem++, nome: p.nome, c };
    porPalavra.set(c[0], [...porPalavra.get(c[0]) ?? [], a]);
    if (c.length === 1 && c[0].length > 5) longas.push(a);
  }
  return produtos[0].indice = { porPalavra, longas };
}
export function vende(texto: string | string[], produtos: Produto[]): string | null {
  if (!produtos.length) return null;
  const t = Array.isArray(texto) ? texto : palavras(texto), { porPalavra, longas } = indice(produtos), alvos = new Set<Alvo>();
  for (let k = 0; k < INICIO && k < t.length; k++) for (const a of porPalavra.get(t[k]) ?? []) alvos.add(a);
  if (t[0]?.length > 6) for (const a of longas) if (t[0].startsWith(a.c[0])) alvos.add(a);
  for (const { nome, c } of [...alvos].sort((a, b) => a.ordem - b.ordem)) {
    let i = t.indexOf(c[0]);
    if (i < 0 && c.length === 1 && c[0].length > 5 && t[0]?.startsWith(c[0]) && !t[0].endsWith("ada")) i = 0; // "MELANCIADE TAMANHO": o órgão cola o nome no texto
    if (i < 0 || i >= INICIO || (c.length > 1 && !c.every((x) => t.includes(x)))) continue;
    if (SO_ABRINDO.has(c[0]) && t.slice(0, i).some((x) => !EMBALAGEM.has(x))) continue;
    if (t.slice(0, i).some((x) => OUTRO_PRODUTO.has(x) && !c.includes(x))) continue;
    if (t.slice(i + 1, i + 3).some((x) => VIRA_OUTRO[c[0]]?.includes(x) && !c.includes(x))) continue;
    return nome;
  }
  return null;
}
// Sem os itens, só o objeto do edital diz alguma coisa: o produto pode estar em qualquer lugar da frase, e o nome do grupo também conta.
export function citadoNoObjeto(objeto: string, produtos: Produto[]): string | null {
  const t = new Set(palavras(objeto));
  return produtos.find((p) => [palavras(p.nome), ...p.chaves].some((c) => c.every((x) => t.has(x))))?.nome ?? null;
}

// Conta da sobra: teto do edital menos o custo digitado. Não é previsão de lance nem de ganho.
export function sobra(item: { qtd: number | null; valor_unit: number | null }, custo: number) {
  if (!item.valor_unit) return { estado: "sem_referencia" as const };
  const c = (x: number) => Math.round((x + Number.EPSILON) * 100) / 100, u = item.valor_unit - custo;
  return { estado: u > 0 ? "acima" as const : "abaixo" as const, unitario: Math.round(u * 1e4) / 1e4, percentual: c(100 * u / item.valor_unit), total: item.qtd ? c(u * item.qtd) : null };
}

// Resposta do dia: do que está aberto nos estados do cliente, o que serve, por quê, e o que é novo.
export type Perfil = { produtos: string[]; ufs: string[]; porte: string };
type Item = { n: number; valor_total: number | null; me_epp: string | null; descricao?: string; t?: string[] }; // t = palavras já separadas
// Forma curta dos itens, gravada na coleta: número, selo, valor e as palavras. Mudou `palavras`? A releitura de cada edital (3 dias) atualiza.
const CABECA = INICIO + 3; // daqui para a frente a posição não importa, só se a palavra existe
export const compacto = (itens: { n: number; me_epp: string | null; valor_total: number | null; descricao: string }[]) => itens.map((i) => {
  const t = palavras(i.descricao), inicio = t.slice(0, CABECA);
  return [i.n, i.me_epp, i.valor_total, [...inicio, ...new Set(t.slice(CABECA).filter((p) => !inicio.includes(p)))].join(" ")];
});
export const expandir = (itens: any[]): Item[] => itens.map((i) => Array.isArray(i) ? { n: i[0], me_epp: i[1], valor_total: i[2], t: i[3].split(" ") } : i);
const SO_PEQUENA = ["exclusivo", "cota"];
export function itensQueVende(itens: Item[], produtos: Produto[], porte: string) {
  const meus: { n: number; produto: string }[] = []; let barrados = 0;
  for (const i of itens) {
    const produto = vende(i.t ?? i.descricao ?? "", produtos);
    if (!produto) continue;
    if (porte === "maior" && SO_PEQUENA.includes(i.me_epp ?? "")) { barrados++; continue; }
    meus.push({ n: i.n, produto });
  }
  return { meus, barrados };
}
export function respostaDoDia(linhas: any[], itens: Map<string, Item[]>, perfil: Perfil) {
  const produtos = preparar(perfil.produtos), servem: any[] = [], nao: any[] = [], vistos = new Set<string>();
  for (const l of linhas) {
    if (vistos.has(l.id)) continue;
    vistos.add(l.id);
    if (!perfil.ufs.includes(l.uf)) continue;
    const lista = itens.get(l.id);
    if (!lista) { // itens ainda não lidos: vale o que o objeto diz, e o painel avisa que falta conferir
      const produto = citadoNoObjeto(l.objeto, produtos);
      if (produto) servem.push({ id: l.id, base: "objeto", produtos: [produto], itens: [], total_itens: null, valor: null });
      else nao.push({ id: l.id, motivo: "objeto_nao_cita" });
      continue;
    }
    const { meus, barrados } = itensQueVende(lista, produtos, perfil.porte);
    if (!meus.length) { nao.push({ id: l.id, motivo: barrados ? "so_me_epp" : "nenhum_item" }); continue; }
    const ns = new Set(meus.map((m) => m.n)), valores = lista.filter((i) => ns.has(i.n) && i.valor_total != null).map((i) => i.valor_total!);
    servem.push({ id: l.id, base: "itens", produtos: [...new Set(meus.map((m) => m.produto))], itens: [...ns], total_itens: lista.length, reservados: barrados,
      valor: valores.length ? Math.round(valores.reduce((s, v) => s + v, 0) * 100) / 100 : null, sem_valor: ns.size - valores.length });
  }
  return { servem, nao };
}
