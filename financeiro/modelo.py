"""Conta do Radar de Licitações. Toda hipótese está nomeada aqui; nada é receita medida até haver venda real.
Uso: python financeiro/modelo.py
"""
import math

PRECO = 49.00
H = {  # hipóteses (H) e medidos (M)
    "taxa_pix": 0.0099,          # H: MP, Pix no Checkout (página oficial de taxas deu 403; valor de página do MP via busca, 30/11)
    "taxa_cartao_na_hora": 0.0498,  # H: idem, crédito com liberação na hora
    "fatia_pix": 0.70,           # H: compradores PJ/MEI pagando R$ 49 preferem Pix
    "reembolso": 0.05,           # H: 5% das vendas pedem reembolso; taxa do MP não volta (pior caso)
    "aquisicao_por_venda": 0.0,  # M: sem anúncio; prévia grátis é gerada pelo robô (custo marginal ~0)
    "amostra_perdida_por_venda": 0.0,  # M: não há amostra sob medida; a prévia pública serve a todos
    "processamento_por_venda": 0.0,    # M: Actions de repositório público é grátis; função Supabase dentro do plano já pago
    "ia_por_venda": 0.0,         # M: nenhuma chamada de IA no fluxo
    "humano_por_venda": 0.0,     # M: nenhuma etapa humana por venda (exceções raras não estimadas)
    "fixo_mensal_mei": 81.05,    # H: DAS do MEI 2026 (comércio/serviço) — confirmar enquadramento da atividade
    "ir_pf_marginal": 0.275,     # H: alternativa sem CNPJ, carnê-leão na faixa máxima (pior caso)
    "saque": 0.0,                # H: transferência do MP para conta própria por Pix sem tarifa
}


def margem_variavel():
    taxa = PRECO * (H["fatia_pix"] * H["taxa_pix"] + (1 - H["fatia_pix"]) * H["taxa_cartao_na_hora"])
    perda_reembolso = H["reembolso"] * PRECO  # o valor estornado some; a taxa da venda estornada já está em `taxa`
    outros = sum(H[k] for k in ("aquisicao_por_venda", "amostra_perdida_por_venda", "processamento_por_venda", "ia_por_venda", "humano_por_venda", "saque"))
    return PRECO - taxa - perda_reembolso - outros, taxa, perda_reembolso


def vendas_para(meta_dia, dias, imposto_pf=False):
    m, *_ = margem_variavel()
    if imposto_pf: return math.ceil(meta_dia * dias / (m * (1 - H["ir_pf_marginal"])))
    return math.ceil((meta_dia * dias + H["fixo_mensal_mei"]) / m)  # arredonda PARA CIMA: meta não pode ficar abaixo


if __name__ == "__main__":
    m, taxa, perda = margem_variavel()
    assert math.ceil(6 * 355 / 22) and 6 * 355 / 22 < 100 and math.ceil(100 * 22 / 355) == 7  # erro do relatório antigo: 6 pedidos de R$ 355 dão R$ 96,82/dia útil
    print(f"Preço R$ {PRECO:.2f} | taxa MP média R$ {taxa:.2f} | perda esperada com reembolso R$ {perda:.2f} | margem variável R$ {m:.2f}/venda")
    for meta in (100, 500):
        for dias, nome in ((22, "22 dias úteis"), (30, "30 dias corridos")):
            v = vendas_para(meta, dias); vpf = vendas_para(meta, dias, True)
            print(f"Meta R$ {meta}/dia líquido, base {nome}: MEI {v} vendas/mês ({v / dias:.1f}/dia) | PF pior caso {vpf} vendas/mês ({vpf / dias:.1f}/dia)")
