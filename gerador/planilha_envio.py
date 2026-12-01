"""Planilha de envio (Excel): aba E-mails (agenda do Bird + resultado da verificação) e aba WhatsApp (links já com o 9).
Uso: python gerador/planilha_envio.py  -> prospeccao/planilha-envio.xlsx
Rodar depois de divulgacao.py e verificar_contatos.py."""
import csv, datetime as dt, html, json, os, re, urllib.parse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

PASTA = os.path.join(os.path.dirname(__file__), "..", "prospeccao")
BRT = dt.timezone(dt.timedelta(hours=-3))
so_dig = lambda s: re.sub(r"\D", "", s or "")

ver = list(csv.DictReader(open(os.path.join(PASTA, "verificacao.csv"), encoding="utf-8-sig"), delimiter=";"))
status_mail = {v["email"].lower(): v["email_status"] for v in ver if v["email"]}
fone = {so_dig(v["telefone"]): (so_dig(v["telefone_corrigido"]), v["telefone_tipo"], v["telefone_corrigido"]) for v in ver if v["telefone"]}
# consulta Bird (lookup presence): diz se a linha está ativa na operadora, NÃO se tem WhatsApp
lp = os.path.join(PASTA, "fones-lookup.csv")
linha = {r["numero"][2:]: ("ativa" if r["reachable"] == "true" else "sem resposta") + (" (fixo)" if r["line_type"] == "fixed_line" else "")
         for r in csv.DictReader(open(lp, encoding="utf-8-sig"), delimiter=";")} if os.path.exists(lp) else {}

LEGENDA = {"ativo": "OK - caixa confirmada", "aceita qualquer": "OK - domínio aceita tudo",
           "dominio ok": "OK - servidor não deixa conferir", "incerto": "OK - servidor pediu espera"}
def leitura(s):
    if not s: return "não verificado"
    if s.startswith("INEXISTENTE"): return "NÃO ENVIAR - não existe"
    return next((v for k, v in LEGENDA.items() if s.startswith(k)), s)

wb = Workbook()
cab_fonte, cab_fundo = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3A5F")
def aba(ws, cab, larg):
    ws.append(cab)
    for c in ws[1]: c.font, c.fill = cab_fonte, cab_fundo
    for i, w in enumerate(larg): ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A2"

# --- E-mails: na ordem da agenda
ws = wb.active; ws.title = "E-mails"
aba(ws, ["Dia", "Hora", "Empresa", "E-mail", "Verificação", "Ramo", "UF", "Assunto", "Link enviado", "Enviado? (Bird marca sozinho)"],
    [11, 7, 28, 34, 30, 22, 5, 60, 45, 16])
agenda = json.load(open(os.path.join(PASTA, "agenda.json"), encoding="utf-8"))
for a in sorted(agenda, key=lambda a: a["scheduled_at"]):
    h = dt.datetime.fromisoformat(a["scheduled_at"].replace("Z", "+00:00")).astimezone(BRT)
    p, mail = a["template"]["parameters"], a["to"][0].lower()
    ws.append([h.strftime("%d/%m/%Y"), h.strftime("%H:%M"), p["empresa"], mail, leitura(status_mail.get(mail, "")),
               p["ramo"], p["uf"], p["assunto"], p["link"], ""])
ws.auto_filter.ref = ws.dimensions
n_mail = ws.max_row - 1

# --- WhatsApp: mesma ordem do whatsapp.html (mais editais primeiro), número corrigido
wz = wb.create_sheet("WhatsApp")
aba(wz, ["Empresa", "Ramo · UF · editais", "Telefone", "Tipo", "Abrir WhatsApp", "Enviado? (marque X)", "Linha (Bird)"], [34, 34, 17, 22, 18, 18, 20])
itens = re.findall(r'<b>(.*?)</b><span>(.*?)</span></div><a [^>]*href="https://wa\.me/(\d+)\?text=([^"]*)"', open(os.path.join(PASTA, "whatsapp.html"), encoding="utf-8").read())
invalidos = 0
ordem = {"ativa": 0, "": 1}  # linha ativa no Bird primeiro, depois não consultados, por último sem resposta
itens.sort(key=lambda it: ordem.get(linha.get(fone.get(it[2][2:], (it[2][2:],))[0], ""), 2))  # sort estável: mantém mais editais primeiro
for nome, info, num, txt in itens:
    corr, tipo, legivel = fone.get(num[2:], (num[2:], "não verificado", num[2:]))
    if tipo.startswith("INVALIDO"): invalidos += 1; continue
    url = f"https://wa.me/55{corr}?text={txt}"
    wz.append([html.unescape(nome), html.unescape(info), legivel, tipo, "Abrir", "", linha.get(corr, "")])
    c = wz.cell(row=wz.max_row, column=5); c.hyperlink, c.font = url, Font(color="0563C1", underline="single")
wz.auto_filter.ref = wz.dimensions

saida = os.path.join(PASTA, "planilha-envio.xlsx")
wb.save(saida)
assert n_mail == len(agenda) and all("NÃO ENVIAR" not in (r[4].value or "") for r in ws.iter_rows(min_row=2)), "inexistente na agenda"
print(f"{saida}: {n_mail} e-mails | {wz.max_row - 1} WhatsApp | {invalidos} telefone invalido fora")
