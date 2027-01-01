/* Dix Mille Escales – script commun : thème, recherche, heure locale, filtres */
(function(){
  var root=document.documentElement, base=document.body.getAttribute('data-root')||'';
  /* Thème */
  var TH=['auto','clair','sombre'],th='auto',btn=document.getElementById('theme-btn');
  try{th=localStorage.getItem('dme-theme')||'auto';}catch(e){}
  function apply(){if(th==='clair')root.setAttribute('data-theme','light');else if(th==='sombre')root.setAttribute('data-theme','dark');else root.removeAttribute('data-theme');if(btn)btn.textContent='Thème : '+th;}
  if(btn)btn.addEventListener('click',function(){th=TH[(TH.indexOf(th)+1)%3];try{localStorage.setItem('dme-theme',th);}catch(e){}apply();});
  apply();

  function initVivant(scope){
  /* Heure locale et décalage */
  scope.querySelectorAll('[data-tz]').forEach(function(el){
    var tz=el.getAttribute('data-tz');
    function tick(){try{el.textContent=new Intl.DateTimeFormat('fr-FR',{timeZone:tz,hour:'2-digit',minute:'2-digit'}).format(new Date());}catch(e){el.textContent='–';}}
    tick();setInterval(tick,30000);
  });
  scope.querySelectorAll('[data-offset]').forEach(function(el){
    try{var now=new Date();function f(z){var o={};new Intl.DateTimeFormat('en-US',{timeZone:z,hour12:false,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}).formatToParts(now).forEach(function(x){o[x.type]=x.value;});return Date.UTC(+o.year,+o.month-1,+o.day,+o.hour%24,+o.minute);}
      var d=(f(el.getAttribute('data-offset'))-f('Europe/Paris'))/3600000;
      if(d===0)el.textContent='Même heure qu’à Paris';else{var h=Math.abs(d);el.textContent='Paris '+(d>0?'+ ':'− ')+Math.floor(h)+' h'+(h%1?' '+Math.round(h%1*60):'');}
      /* Prochain changement d'heure de la ville (base des fuseaux horaires IANA intégrée au navigateur, domaine public), 08/12/2026 */
      var z=el.getAttribute('data-offset');function g(t){var o={};new Intl.DateTimeFormat('en-US',{timeZone:z,hour12:false,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}).formatToParts(t).forEach(function(x){o[x.type]=x.value;});return (Date.UTC(+o.year,+o.month-1,+o.day,+o.hour%24,+o.minute)-t.getTime())/60000;}
      var t0=Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate(),12),o0=Math.round(g(new Date(t0))),ch=null;
      for(var k=1;k<=366&&!ch;k++){var ok=Math.round(g(new Date(t0+k*864e5)));if(ok!==o0){var th=t0+(k-1)*864e5;while(Math.round(g(new Date(th)))===o0&&th<t0+k*864e5)th+=36e5;ch=[new Date(th),ok-o0];}}
      el.textContent+=ch?' · changement d’heure le '+new Intl.DateTimeFormat('fr-FR',{timeZone:z,day:'numeric',month:'long'}).format(ch[0])+' ('+(ch[1]>0?'on avance':'on recule')+' de '+(Math.abs(ch[1])%60?Math.abs(ch[1])+' min':Math.abs(ch[1])/60+' h')+')':' · pas de changement d’heure';}catch(e){el.textContent='–';}
  });
  scope.querySelectorAll('[data-season]').forEach(function(el){
    var lat=+el.getAttribute('data-season'),m=new Date().getMonth();
    if(Math.abs(lat)<23.5){el.textContent='Tropical : saisons sèche et humide';return;}
    var s=['hiver','hiver','printemps','printemps','printemps','été','été','été','automne','automne','automne','hiver'][m];
    if(lat<0)s={hiver:'été',printemps:'automne','été':'hiver',automne:'printemps'}[s];
    el.textContent=s.charAt(0).toUpperCase()+s.slice(1);
  });

  /* Lever et coucher du soleil (calcul astronomique, à quelques minutes près) */
  scope.querySelectorAll('[data-sun]').forEach(function(el){
    var p=el.getAttribute('data-sun').split(','),LAT=+p[0],LON=+p[1],R=Math.PI/180,tz=el.getAttribute('data-suntz');
    var jd=Date.now()/864e5+2440587.5,n=Math.round(jd-2451545-0.0009+LON/360),Js=n+0.0009-LON/360;
    var M=(357.5291+0.98560028*Js)%360,C=1.9148*Math.sin(M*R)+0.02*Math.sin(2*M*R)+0.0003*Math.sin(3*M*R);
    var L=(M+C+282.9372)%360,Jt=2451545+Js+0.0053*Math.sin(M*R)-0.0069*Math.sin(2*L*R);
    var sd=Math.sin(L*R)*Math.sin(23.4397*R),cd=Math.cos(Math.asin(sd));
    var cw=(Math.sin(-0.833*R)-Math.sin(LAT*R)*sd)/(Math.cos(LAT*R)*cd);
    if(cw<-1){el.textContent='Soleil de minuit';return;} if(cw>1){el.textContent='Nuit polaire';return;}
    var w=Math.acos(cw)/R,f=function(j){try{return new Intl.DateTimeFormat('fr-FR',{timeZone:tz,hour:'2-digit',minute:'2-digit'}).format(new Date((j-2440587.5)*864e5));}catch(e){return '–';}};
    el.textContent='↑ '+f(Jt-w/360)+'  ↓ '+f(Jt+w/360);
  });

  /* Lune ce soir (31/12/2026, « Ciel de nuit ») : âge de la lune depuis la nouvelle lune du 6 janvier 2000 à 18 h 14 UTC,
     mois synodique moyen de 29,530589 jours (à quelques heures près) ; phase, part éclairée et prochaine pleine lune */
  scope.querySelectorAll('[data-moon]').forEach(function(el){
    try{var S=29.530588853,N0=947182440000,j=(Date.now()-N0)/864e5,age=((j%S)+S)%S,fr=age/S,ecl=Math.round((1-Math.cos(2*Math.PI*fr))/2*100);
      var nom=age<1||age>S-1?'nouvelle lune':Math.abs(age-S/2)<1?'pleine lune':fr<0.23?'premier croissant':fr<0.27?'premier quartier':fr<0.5?'gibbeuse croissante':fr<0.73?'gibbeuse décroissante':fr<0.77?'dernier quartier':'dernier croissant';
      if(+el.getAttribute('data-moon')<0&&/croissant|quartier|gibbeuse/.test(nom))nom+=' (vue « à l’envers » dans l’hémisphère sud)';
      var pl=Date.now()+((S/2-age+S)%S)*864e5,z=el.getAttribute('data-moontz')||undefined;
      if(Math.abs(age-S/2)<1)pl+=S*864e5;
      var d=new Intl.DateTimeFormat('fr-FR',{timeZone:z,day:'numeric',month:'long'}).format(new Date(pl));
      el.textContent=nom.charAt(0).toUpperCase()+nom.slice(1)+' ('+ecl+' % éclairée) · pleine lune vers le '+d;}catch(e){el.textContent='–';}
  });

  /* Week-end du pays (01/01/2027, « Jour de repos hebdomadaire ») : données CLDR intégrées au navigateur (Intl.Locale weekInfo) */
  scope.querySelectorAll('[data-weekend]').forEach(function(el){
    try{var lc=new Intl.Locale('und-'+el.getAttribute('data-weekend')),w=lc.getWeekInfo?lc.getWeekInfo():lc.weekInfo;if(!w||!w.weekend){el.closest('div').hidden=true;return;}
      var J=['','lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche'],we=w.weekend.map(function(x){return J[x];});
      el.textContent=we.join(' et ')+(we.join(',')==='samedi,dimanche'?' (comme en France)':we.length<2?' seulement (banques et administrations fermées ce jour-là)':' (différent de la France : banques et administrations fermées ces jours-là)');}catch(e){var p_=el.closest('div');if(p_)p_.hidden=true;}
  });

  /* Filtres des listes de lieux */
  scope.querySelectorAll('[data-filter-for]').forEach(function(box){
    var list=document.getElementById(box.getAttribute('data-filter-for'));if(!list)return;
    var types={};list.querySelectorAll('li[data-type]').forEach(function(li){var t=li.getAttribute('data-type');types[t]=(types[t]||0)+1;});
    var keys=Object.keys(types).sort(function(a,b){return types[b]-types[a];});if(keys.length<2)return;
    function mk(label,t){var b=document.createElement('button');b.type='button';b.className='chip';b.textContent=label;b.setAttribute('aria-pressed',t===''?'true':'false');
      b.addEventListener('click',function(){box.querySelectorAll('.chip').forEach(function(x){x.setAttribute('aria-pressed','false');});b.setAttribute('aria-pressed','true');
        list.querySelectorAll('li[data-type]').forEach(function(li){li.hidden=!!t&&li.getAttribute('data-type')!==t;});});box.appendChild(b);}
    mk('Tout',''); keys.slice(0,10).forEach(function(k){mk(k+' ('+types[k]+')',k);});
  });

  }
  window.DME_initVivant=initVivant;
  initVivant(document);

  /* Compteur de données du guide */
  document.querySelectorAll('[data-compteur]').forEach(function(el){fetch(base+'static/compteur.json').then(function(r){return r.json();}).then(function(c){el.textContent=new Intl.NumberFormat('fr-FR').format(c.informations);}).catch(function(){el.textContent='–';});});
  document.querySelectorAll('[data-maj]').forEach(function(el){fetch(base+'static/compteur.json').then(function(r){return r.json();}).then(function(c){el.textContent=c.mis_a_jour||'–';}).catch(function(){el.textContent='–';});});

  /* Recherche : voir static/recherche.js (recherche universelle, 15/12/2026) */
})();
