// Acompanhamento da visita (29/12/2026): tempo com a página à vista, até onde desceu, em que parte parou, onde clicou e em que passo do pagamento desistiu.
// NUNCA lê o valor de campo de formulário: só o nome do campo. Texto de clique é o do botão ou link. Se falhar, a página segue igual.
(function(){
  if(!window.__rjManda) return;
  var J,E,marcos,ult,saiu,mudou,urgente,rolou,D=document,W=window,MES=/pix-30/.test(location.pathname),PX=MES?'PIX de 30 dias':'PIX anual';
  var fala=function(e){var w=D.createTreeWalker(e,4),r=[],x; while((x=w.nextNode())&&r.length<30) if(!/^(SCRIPT|STYLE|TEXTAREA)$/.test(x.parentNode.tagName)) r.push(x.nodeValue); return r.join(' ').replace(/\s+([.,:;!?])/g,'$1')}; // texto como está escrito, sem as maiúsculas do estilo
  var limpa=function(t){return(t||'').replace(/\s+/g,' ').trim().slice(0,60)}, vis=function(e){return !!e&&!e.hidden&&e.getClientRects().length>0}, um=function(s){return D.querySelector(s)};
  function comeca(){J=W.__rj; if(!J) return setTimeout(comeca,200);
    E={t:0,f:0,i:0,s:[],c:[],x:[],y:'',k:1}; ult=Date.now(); saiu=0; rolou=0; mudou=1; marcos=null}
  function acha(){ // partes da página, na ordem: títulos, faixas com nome, formulários e rodapé
    var nomes=[['#fa','Formulário do plano mensal'],['#fp','Formulário do '+PX],['#px-pagar','Tela do QR Code do PIX']], r=[];
    D.querySelectorAll('main h1,main h2,main section[aria-label],footer.site-footer,#fa,#fp,#px-pagar').forEach(function(e){
      var n=nomes.filter(function(x){return e.matches(x[0])})[0], t=n?n[1]:e.tagName==='FOOTER'?'Rodapé':limpa(e.getAttribute('aria-label')||fala(e));
      if(t) r.push([e,t])});
    return r}
  function olha(){ // em que parte a pessoa está; roda 1 vez por segundo e na saída
    if(!marcos||!marcos.length) marcos=acha();
    var a=innerHeight, alt=Math.max(D.documentElement.scrollHeight,1), y=W.scrollY, fim=y+a>=alt-8, atual=null, vistas=[];
    marcos.forEach(function(m){if(!vis(m[0])) return; var c=m[0].getBoundingClientRect().top; if(c<a-40){vistas.push(m[1]); if(fim||c<a*.6) atual=m[1]}});
    var f=Math.min(100,Math.round((y+a)/alt*100)); if(f>E.f){E.f=f; mudou=1}
    vistas.forEach(function(n){if(!E.s.some(function(x){return x[0]===n})&&E.s.length<40){E.s.push([n,0]); mudou=1}});
    var ord=marcos.map(function(m){return m[1]}); E.s.sort(function(p,q){return ord.indexOf(p[0])-ord.indexOf(q[0])});
    atual=atual||vistas[0]||'Alto da página'; if(atual!==E.y){E.y=atual; mudou=1} return atual}
  function passo(p,ja){if(E.x.indexOf(p)<0){E.x.push(p); mudou=1; if(ja!==0) urgente=1}}
  function telas(){ // estados que a própria página mostra
    if(vis(um('#px-pagar'))) passo('pagamento'); if(vis(um('#px-ok'))) passo('pago'); if(vis(um('#volta'))) passo('voltou');
    if(/\/painel\/ativar/.test(J.p)){if(vis(um('#ok'))) passo('pago'); if(vis(um('#nao'))) passo('recusado')}
    ['#erro','#pm'].forEach(function(s){var e=um(s); if(vis(e)){var t=limpa(e.textContent); if(t&&t!==E.e){E.e=t; mudou=1; urgente=1}}})}
  function manda(){if(!E||!mudou) return; mudou=0; urgente=0; J.q++; J.n=J.n||1; var o={}; [J,E].forEach(function(x){for(var k in x) o[k]=x[k]}); W.__rjManda(o)}
  var mexeu=function(){ult=Date.now()};
  function clica(ev){try{if(!E) return; var a=ev.target, b=a.closest&&a.closest('a,button,summary,label,select,input,textarea,[role=button]'), o={t:E.t};
    E.i++; mudou=1; if(b&&/^(INPUT|TEXTAREA|SELECT|LABEL)$/.test(b.tagName)) return; // campo: tratado em focusin, só pelo nome
    if(E.c.length>=40) return; olha();
    if(b){o.o=limpa(b.getAttribute('aria-label')||fala(b))||'(ícone)'; var bt=b.closest('[data-cta]'); if(bt) o.o=o.o.slice(0,45)+' [botão '+limpa(bt.getAttribute('data-cta')).slice(0,12)+']';
      if(b.tagName==='A'&&b.href){var u=new URL(b.href,location.href); o.d=u.hostname===location.hostname?u.pathname+u.hash:/^http/.test(u.protocol)?u.hostname:u.protocol.replace(':',''); if(u.pathname!==location.pathname||u.hostname!==location.hostname) saiu=[Date.now(),o.d]}}
    else{o.o=limpa(fala(a)||a.alt)||'(área vazia)'; o.m=1}
    if(E.y) o.s=E.y; E.c.push(o)}catch(e){}}
  function campo(ev){try{var a=ev.target; if(!E||!a.form||!/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)||/^(hidden|submit)$/.test(a.type)) return;
    var l=a.id&&um('label[for="'+a.id+'"]'), n=l?l.firstChild&&l.firstChild.textContent:a.name; E.g=(a.form.id==='fa'?'Mensal: ':a.form.id==='fp'?PX+': ':'')+limpa(n);
    if(/^f[ap]$/.test(a.form.id)){passo('campo',0); passo(a.form.id==='fa'?'mensal':MES?'mes':'anual',0)} mudou=1; mexeu()}catch(e){}}
  function escolhe(ev){try{var a=ev.target; if(!E||a.tagName!=='SELECT'||(a.form&&/^f[ap]$/.test(a.form.id))||E.c.length>=40) return; // lista de opções (ex.: estado): a opção é texto nosso
    var x=a.options[a.selectedIndex], o={t:E.t,o:'Escolheu: '+limpa(x&&x.text).slice(0,40),d:/uf|estado/i.test(a.id+a.name)?'estado':'lista'}; if(E.y) o.s=E.y; E.c.push(o); mudou=1}catch(e){}}
  comeca();
  ['scroll','pointerdown','pointermove','keydown','touchstart'].forEach(function(n){addEventListener(n,mexeu,{passive:true})});
  addEventListener('scroll',function(){if(E&&!rolou&&W.scrollY>150){rolou=1; E.i++; mudou=1}},{passive:true});
  D.addEventListener('click',clica,true); D.addEventListener('focusin',campo); D.addEventListener('change',escolhe,true);
  D.addEventListener('invalid',function(ev){if(!E) return; var a=ev.target, l=a.id&&um('label[for="'+a.id+'"]'); E.e='Campo recusado: '+limpa(l&&l.firstChild?l.firstChild.textContent:a.name); mudou=1; urgente=1},true);
  addEventListener('error',function(ev){if(E&&ev.message&&!E.j&&(!ev.filename||ev.filename.indexOf(location.hostname)>0)){E.j=limpa(ev.message); mudou=1}});
  try{new PerformanceObserver(function(l){var x=l.getEntries().pop(); if(E&&x) E.lcp=Math.round(x.startTime)}).observe({type:'largest-contentful-paint',buffered:true})}catch(e){}
  try{if(W.IntersectionObserver) D.querySelectorAll('#planos,#comprar-sec,#comprar,#fa,#fp,#lista,#ramos').forEach(function(e){new IntersectionObserver(function(l,ob){if(E&&l.some(function(x){return x.isIntersecting})){passo(/^(lista|ramos)$/.test(e.id)?'lista':'preco',0); ob.disconnect()}},{rootMargin:'0px 0px -25% 0px'}).observe(e)})}catch(e){}
  // checkout: os mesmos avisos que o pixel usa, com ou sem o aceite do pixel
  var velho=W.radarEvento; W.radarEvento=function(n,d,id){try{if(E){if(n==='InitiateCheckout'){passo('envio'); passo(d&&/^(anual|mes)$/.test(d.content_name)?d.content_name:'mensal')} if(n==='Purchase') passo('pago'); manda()}}catch(e){} return velho&&velho.apply(this,arguments)};
  // número da assinatura ou do pedido, para ligar a venda ao anúncio. Só lê a resposta; o pedido da página segue sem mudança.
  var busca=W.fetch; if(busca) W.fetch=function(u){var r=busca.apply(this,arguments); try{var a=String(u&&u.url||u); if(/acao=(assinar|criar_pix)\b/.test(a)) r.then(function(x){return x.clone().json()}).then(function(x){
      if(!x||!x.ok||!E) return; if(x.pedido_id&&x.token) J.d='pix:'+x.pedido_id+':'+x.token; else{var m=x.preapproval_id||(/preapproval_id=([\w-]+)/.exec(x.link||'')||[])[1]; if(m) J.d='mp:'+m} passo('pagamento'); mudou=1; manda()}).catch(function(){})}catch(e){} return r};
  setInterval(function(){try{if(!E) return; telas(); if(D.visibilityState==='visible'&&Date.now()-ult<30000){E.t++; var n=olha(); E.s.forEach(function(x){if(x[0]===n) x[1]++}); if(E.t<120||E.t%30===0) mudou=1}
    if(urgente||[3,10,30,60].indexOf(E.t)>=0||(E.t&&E.t%60===0)) manda()}catch(e){}},1000);
  function sai(){try{if(!E) return; var v=JSON.parse(sessionStorage.getItem('radar_j')||'null'); if(v){v.t=Date.now(); sessionStorage.setItem('radar_j',JSON.stringify(v))}}catch(e){}
    try{ olha(); telas(); var z=saiu&&Date.now()-saiu[0]<4000?saiu[1]:''; if(z!==(E.z||'')){E.z=z; mudou=1} manda()}catch(e){}}
  D.addEventListener('visibilitychange',function(){D.visibilityState==='hidden'?sai():mexeu()}); addEventListener('pagehide',sai);
  addEventListener('pageshow',function(ev){if(ev.persisted){E=null; W.__rj=null; W.__rjAbre(); comeca()}}); // voltou pela seta: conta como página nova
})();
