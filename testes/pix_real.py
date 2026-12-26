"""Teste real do plano anual no PIX, com o valor de ASAAS_VALOR_TESTE_CENTAVOS (R$ 5,00). Uso: python testes/pix_real.py
Abre uma página só neste computador: quem paga digita os próprios dados, lê o QR Code e vê a confirmação.
A chave de admin (~/.radar/admin.key) fica neste programa, não vai para a página; nome, CPF e e-mail não são gravados nem mostrados aqui.
"""
import http.server, json, os, secrets, urllib.error, urllib.parse, urllib.request, webbrowser

API = os.environ.get("RADAR_ASAAS_API", "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-asaas")
K = open(os.path.expanduser("~/.radar/admin.key")).read().strip()
RAIZ = "/" + secrets.token_urlsafe(16)  # caminho sorteado: outra página aberta no navegador não consegue chamar

PAGINA = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Teste do PIX anual</title>
<style>body{font:17px/1.5 system-ui;max-width:460px;margin:40px auto;padding:0 16px;color:#14233c}label{display:block;margin:12px 0}
input,textarea{width:100%;box-sizing:border-box;font:inherit;padding:10px}button{font:inherit;padding:12px 20px;background:#14233c;color:#fff;border:0;border-radius:6px}img{width:260px;display:block;margin:16px auto}</style>
<h1>Teste do PIX anual</h1><p>Vai gerar um PIX de <b>R$ 5,00</b> de verdade. Nada é cobrado até você pagar no aplicativo do seu banco.</p>
<form id="f"><label>Nome completo<input name="nome" required></label><label>CPF ou CNPJ<input name="cpfCnpj" required inputmode="numeric"></label>
<label>E-mail (o acesso chega nele)<input name="email" type="email" required></label><button>Gerar PIX</button></form><p id="m" role="status"></p><div id="q" hidden><img id="i" alt="QR Code do PIX">
<label>Copia e cola<textarea id="c" rows="4" readonly></textarea></label></div>
<script>const $=i=>document.getElementById(i),m=t=>$('m').textContent=t;
$('f').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;m('Gerando...');
 const r=await fetch(location.pathname+'/criar',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))}).then(x=>x.json()).catch(()=>({}));
 if(!r.ok){b.disabled=false;return m(r.mensagem||'Não deu certo. Tente de novo.')}
 $('f').hidden=true;$('q').hidden=false;$('i').src='data:image/png;base64,'+r.qr_image;$('c').value=r.copy_paste;m('Valor: R$ '+(r.valor_centavos/100).toFixed(2).replace('.',',')+'. Esperando o pagamento...');
 const t=setInterval(async()=>{const s=await fetch(location.pathname+'/status').then(x=>x.json()).catch(()=>({}));
  if(s.estado==='pago'){clearInterval(t);$('q').hidden=true;m('Pagamento confirmado. Confira o e-mail e entre no painel pelo link.')}},4000)};</script></html>"""
pedido = {}


def chamar(url, corpo=None, h={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, None if corpo is None else json.dumps(corpo).encode(), {"Content-Type": "application/json", **h}), timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e: return json.load(e)


class Pagina(http.server.BaseHTTPRequestHandler):
    def responde(self, corpo, tipo, st=200):
        b = corpo.encode(); self.send_response(st); self.send_header("Content-Type", tipo + "; charset=utf-8"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == RAIZ: return self.responde(PAGINA, "text/html")
        if self.path != RAIZ + "/status" or not pedido: return self.responde("{}", "application/json", 404)
        s = chamar(f"{API}?acao=status&{urllib.parse.urlencode(pedido)}")
        if s.get("estado") == "pago" and not Pagina.pago: Pagina.pago = True; print("PAGO", s, flush=True)
        self.responde(json.dumps(s), "application/json")

    def do_POST(self):
        if self.path != RAIZ + "/criar": return self.responde("{}", "application/json", 404)
        c = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        r = chamar(f"{API}?acao=criar_pix", {k: c.get(k, "") for k in ("nome", "cpfCnpj", "email")}, {"x-radar-admin": K})
        if r.get("ok"): pedido.update(pedido_id=r["pedido_id"], token=r["token"]); print("PIX criado", {k: r[k] for k in ("pedido_id", "payment_id", "valor_centavos", "expiracao")}, flush=True)
        else: print("RECUSADO", r.get("motivo"), flush=True)
        self.responde(json.dumps(r), "application/json")

    pago = False
    def log_message(self, *a): pass


if __name__ == "__main__":
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina); url = f"http://127.0.0.1:{s.server_port}{RAIZ}"
    print("Página do teste:", url, flush=True); webbrowser.open(url); s.serve_forever()
