(function(){
  var d=document;
  if(!('IntersectionObserver' in window))return;
  // Só esconde o que ainda está abaixo da tela: nada pisca na abertura e, sem JavaScript, tudo aparece.
  var alvo='.grid-cards>li,.trust2 li,.edital:not(.locked),.lock-cta,.faq details,.site-footer .rd>*';
  if(!/\/(painel\/|fornecedores|assinar)/.test(location.pathname))alvo+=',main.casca h2,main.casca ol>li';
  // Na versão suave o kit não anima os blocos dele; aqui eles só esmaecem.
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)alvo+=',.reveal:not(.grid-cards)';
  var visto=new WeakSet();
  var io=new IntersectionObserver(function(es){
    var n=0;
    es.forEach(function(x){
      var el=x.target;
      if(x.isIntersecting){
        io.unobserve(el);
        if(el.classList.contains('mv')){el.style.setProperty('--mvd',Math.min(n++,7)*.07+'s');el.classList.remove('mv');el.classList.add('mv-in')}
      }else if(!visto.has(el)&&x.boundingClientRect.top>0)el.classList.add('mv');
      visto.add(el);
    });
  },{rootMargin:'0px 0px -3% 0px'});
  [].forEach.call(d.querySelectorAll(alvo),function(el){io.observe(el)});
  d.addEventListener('animationend',function(e){if(e.animationName==='sobe'||(e.animationName==='surge'&&e.target.classList.contains('mv-in')))e.target.classList.remove('mv-in')});
  // Fora da tela, a faixa para.
  var f=d.querySelector('.faixa-uf');
  if(f)new IntersectionObserver(function(es){f.classList.toggle('fora',!es[es.length-1].isIntersecting)}).observe(f);
})();
