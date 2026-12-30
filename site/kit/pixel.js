// Pixel da Meta (conjunto "Licitações no Radar - site"). Só carrega para quem veio de um anúncio nosso (utm_source=meta ou fbclid) E aceitou a medição.
// Quem chega por outro caminho não vê aviso nem carrega nada da Meta. Uso nas páginas: radarEvento('InitiateCheckout',{...},id).
(function(){
  var ID='2059200691421410', K='radar_medicao', fila=[], ligado=false;
  var ler=function(a,k){try{return a.getItem(k)}catch(e){return null}}, por=function(a,k,v){try{a.setItem(k,v)}catch(e){}};
  var L,S; try{L=localStorage; S=sessionStorage}catch(e){return}
  var q=new URLSearchParams(location.search), volta=/\/painel\/ativar\.html$/.test(location.pathname);
  if(q.get('utm_source')==='meta'||q.has('fbclid')) por(S,'radar_ad','1');
  var anuncio=ler(S,'radar_ad')==='1', escolha=function(){return ler(L,K)};
  function liga(){ if(ligado) return; ligado=true;
    !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');
    fbq('set','autoConfig',false,ID); // sem captura automática de botões e formulários: só os eventos escritos aqui
    fbq('init',ID); fbq('track','PageView');
    fila.splice(0).forEach(envia);
  }
  function envia(x){ fbq('track',x[0],x[1]||{},x[2]?{eventID:x[2]}:undefined) }
  window.radarEvento=function(nome,dados,id){
    if(!anuncio||escolha()==='nao') return;
    if(nome==='Purchase'){ if(ler(L,'radar_compra')===id) return; if(escolha()==='sim') por(L,'radar_compra',id) }
    // a volta do pagamento traz o número da assinatura no endereço: ele sai do endereço antes de o pixel ligar
    if(volta){ if(escolha()!=='sim') return; try{history.replaceState(null,'',location.pathname)}catch(e){return} liga() }
    ligado?envia([nome,dados,id]):fila.push([nome,dados,id]);
  };
  function aviso(){
    var d=document.createElement('div'); d.id='medicao'; d.setAttribute('role','region'); d.setAttribute('aria-label','Medição de anúncios');
    d.innerHTML='<p>Podemos medir este anúncio com o pixel da Meta? <a href="/privacidade.html#medicao-anuncios">Entenda</a></p><div><button type="button" data-v="nao">Recusar</button><button type="button" data-v="sim">Aceitar</button></div>';
    d.onclick=function(ev){var v=ev.target.getAttribute&&ev.target.getAttribute('data-v'); if(!v)return; por(L,K,v); d.remove(); v==='sim'?liga():fila=[]};
    document.body.appendChild(d);
    // enquanto a pessoa digita, o aviso sai da frente do formulário
    document.addEventListener('focusin',function(ev){d.hidden=/^(INPUT|SELECT|TEXTAREA)$/.test(ev.target.tagName)}); document.addEventListener('focusout',function(){d.hidden=false});
  }
  var m=/^\/([a-z]+)\/(?:([a-z]{2})\.html)?$/.exec(location.pathname);
  if(m&&m[1]!=='painel') radarEvento('ViewContent',{content_category:m[1],content_name:m[1]+(m[2]?'-'+m[2]:'')});
  if(anuncio&&!volta){ escolha()==='sim'?liga():escolha()!=='nao'&&aviso() }
  var b=document.getElementById('mudar-medicao'); // página de privacidade: quem aceitou pode voltar atrás
  if(b){ var t=document.getElementById('estado-medicao'), diz=function(){t.textContent=escolha()==='sim'?'Neste navegador, a medição está permitida.':'Neste navegador, a medição está desligada.'; b.hidden=escolha()!=='sim'}; diz();
    b.onclick=function(){por(L,K,'nao'); ['_fbp','_fbc'].forEach(function(c){['',';domain='+location.hostname,';domain=.'+location.hostname].forEach(function(x){document.cookie=c+'=;path=/;max-age=0'+x})}); diz()} }
})();
