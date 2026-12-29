// Casamento de "Meus produtos" com descrições reais do PNCP. Uso: deno run testes/produtos_teste.ts
import { citadoNoObjeto, preparar, sobra, vende } from "../supabase/functions/radar/produtos.ts";
const SIM = [["banana", "BANANA PRATA - EXTRA, EM PENCAS"], ["Banana", "Fruta tipo: bananas nanicas"], ["maçã", "MACA FUJI"], ["melancia", "MELANCIADE TAMANHO E COLORAÇÕES UNIFORMES"], ["batata doce", "BATATA. Tipo doce."], ["Hortifruti", "OVOS BRANCOS <div>"],
  ["Hortifruti", "BATATA DOCE rosada"], ["carne bovina", "Carne Chã de dentro, bovina"], ["Padaria", "PÃO DE SAL MÍNIMO 50 GRAMAS"], ["pão de queijo", "PÃO DE QUEIJO CONGELADO"], ["Mercearia", "SAL REFINADO 1KG"], ["leite de coco", "LEITE DE COCO 200ML"], ["Leite e derivados", "MANTEIGA PURA COM SAL"], ["Bebidas e polpas", "POLPA DE FRUTA SABOR MANGA"]];
const NAO = [["banana", "BISCOITO DOCE SABOR BANANA"], ["maçã", "Vinagre de fruta maçã 750ml."], ["leite", "LEITE DE COCO 200ML"], ["tomate", "EXTRATO DE TOMATE 260G"], ["batata", "BATATA PALHA 1KG"], ["pão", "FARINHA DE ROSCA BASE: DE PAO TORRADO"], ["Doces e sobremesas", "BATATA DOCE rosada"], ["Mercearia", "PÃO DE SAL MÍNIMO 50 GRAMAS"],
  ["Leite e derivados", "COUVE MANTEIGA"], ["Bebidas e polpas", "CEBOLA lisa com polpa intacta"], ["Mercearia", "Carne Chã de dentro"], ["Padaria", "TOUCINHO SALGADO"], ["Hortifruti", "UVA PASSA DESIDRATADA"], ["leite", "OVO DE PASCOA CHOC AO LEITE"]];
const ruim = [...SIM.filter(([p, d]) => !vende(d, preparar([p]))), ...NAO.filter(([p, d]) => vende(d, preparar([p])))];
if (!citadoNoObjeto("Registro de preços de hortifrutis e carnes", preparar(["Hortifruti"]))) ruim.push(["objeto"]);
if (sobra({ qtd: 3, valor_unit: 0.1 }, 0.05).total !== 0.15) ruim.push(["sobra"]);
console.log(`${SIM.length + NAO.length + 2 - ruim.length}/${SIM.length + NAO.length + 2} passaram`, ruim);
if (ruim.length) Deno.exit(1);
