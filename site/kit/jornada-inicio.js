(function(){ // chegada da visita (site/kit/jornada-inicio.js): avisa antes de a página terminar de abrir. Só código sorteado, página e origem.
  var g=function(a,k){try{return window[a].getItem(k)}catch(e){return null}}, s=function(a,k,v){try{window[a].setItem(k,v)}catch(e){}}, S='sessionStorage', L='localStorage';
  if(g(L,'radar_eu')) return;
  var le=function(t){try{return JSON.parse(t)}catch(e){return null}};
  var sorteia=function(){try{return Array.from(crypto.getRandomValues(new Uint8Array(12)),function(b){return('0'+b.toString(16)).slice(-2)}).join('')}catch(e){return(Math.random().toString(36).slice(2)+Math.random().toString(36).slice(2)+'0000000000000000').slice(0,24)}};
  function abre(){try{
    var q=new URLSearchParams(location.search), t=Date.now(), h=''; try{h=document.referrer?new URL(document.referrer).hostname:''}catch(e){} if(h===location.hostname)h='';
    var m=['source','medium','campaign','content','term'].map(function(x){return(q.get('utm_'+x)||'').slice(0,80)}), marcado=m.some(Boolean)||q.has('fbclid');
    if(marcado&&!m[0]) m[0]=q.has('fbclid')?'meta sem marca':'marcado';
    if(!m[0]) m[0]=!h?'direto':/google|bing|duckduckgo|yahoo/.test(h)?'busca':/whatsapp/.test(h)?'whatsapp':/facebook|instagram|linkedin|t\.co$|youtube|tiktok/.test(h)?'social':/mail|outlook|live\.com/.test(h)?'email':'outro site';
    var volta=/\/painel\/ativar/.test(location.pathname)||/mercadopago/.test(h), v=le(g(S,'radar_j'));
    if(!v||!v.v||(marcado&&m.join('|')!==v.m.join('|'))||(!volta&&t-v.t>18e5)) v={v:sorteia(),n:0,m:m,r:h,b:g(L,'radar_ja')?1:0};
    v.n++; v.t=t; s(S,'radar_j',JSON.stringify(v)); s(L,'radar_ja','1');
    var u=le(g(L,'radar_anuncio')); if(u&&t-u.t>2592e6) u=null; // último anúncio clicado, por 30 dias, para ligar a venda ao anúncio
    var pago=/^(meta|pago|paid|cpc)/.test(m[0]+'')||/pago|paid|cpc/.test(m[1]); if(marcado&&pago){u={m:m,t:t}; s(L,'radar_anuncio',JSON.stringify(u))}
    var J=window.__rj={pv:sorteia(),v:v.v,n:v.n,p:location.pathname,m:v.m,r:v.r,b:v.b,l:innerWidth,q:0,w:navigator.webdriver?1:0};
    if(u){J.u=u.m; if(v.m[2]!==u.m[2]||v.m[3]!==u.m[3]) J.a=u.m[2]+' / '+u.m[3]}
    var pa=q.get('preapproval_id'); if(pa) J.d='mp:'+pa;
    window.__rjManda(J)
  }catch(e){}}
  window.__rjManda=function(o){try{var c=JSON.stringify(o); if(!(navigator.sendBeacon&&navigator.sendBeacon('__JORNADA__',new Blob([c],{type:'text/plain'})))) fetch('__JORNADA__',{method:'POST',body:c,keepalive:true,mode:'no-cors'}).catch(function(){})}catch(e){}};
  window.__rjAbre=abre;
  document.prerendering?document.addEventListener('prerenderingchange',abre,{once:true}):setTimeout(abre,0);
})();
