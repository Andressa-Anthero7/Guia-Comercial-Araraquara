// Installed before the app so the initial consent event is observed.
(() => {
  let allowed = false;
  let visit = null;
  let start = null;
  let elapsed = 0;
  let pending = false;
  let timer;
  const onIndex = () => ['/', '/index.html'].includes(location.pathname)
    && !new URLSearchParams(location.search).has('subdomain') && !!document.querySelector('main#comercios');
  function source() {
    if (!document.referrer) return 'direct';
    const host = new URL(document.referrer).hostname;
    if (host === location.hostname || host.endsWith('.guiacomararaquara.com.br')) return 'internal';
    if (/(^|\.)(google\.com(\.br)?|bing\.com|duckduckgo\.com|search\.yahoo\.com)$/.test(host)) return 'search';
    if (/(^|\.)(facebook\.com|fb\.com|instagram\.com|t\.co|x\.com|tiktok\.com|linkedin\.com|whatsapp\.com)$/.test(host)) return 'social';
    return 'other';
  }
  function send() {
    if (!allowed || !visit) return Promise.resolve(false);
    const ms = elapsed + (start === null ? 0 : performance.now() - start);
    const csrf = document.cookie.split('; ').find(v => v.startsWith('csrftoken='))?.slice(10);
    return fetch('/api/guide/visit/', {method:'POST', credentials:'same-origin', keepalive:true,
      headers:{'Content-Type':'application/json', ...(csrf ? {'X-CSRFToken':csrf} : {})},
      body:JSON.stringify({...visit, seconds:Math.min(86400, Math.floor(ms/1000))})
    }).then(r => r.ok).catch(() => false);
  }
  function pause() {
    if (start !== null) elapsed += performance.now() - start;
    start = null;
  }
  function survey() {
    document.querySelector('#guide-survey')?.remove();
  }
  function businessSurvey() {
    document.querySelectorAll('[data-business-audience-survey]').forEach(node => node.remove());
  }
  function sync() {
    businessSurvey();
    if (location.pathname.replace(/\/$/,'') === '/backoffice/gestao/analytics') {
      const header = document.querySelector('.analytics-hero > div');
      if (header && !header.querySelector('.guide-report-link')) {
        const a = document.createElement('a'); a.className='guide-report-link'; a.href='/api/backoffice/guide-report/';
        a.textContent='Público da página inicial ↗'; a.style.cssText='font-size:12px;color:#195998;text-decoration:underline';
        header.append(a);
      }
    }
    if (!allowed || !onIndex()) {
      if (visit) { pause(); void send(); visit=null; clearInterval(timer); elapsed=0; }
      document.querySelector('#guide-survey')?.remove();
      return;
    }
    if (!visit && !document.hidden) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      const token = Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
      visit={visit:token, acted:false, device:/iPad|Tablet/i.test(navigator.userAgent) ? 'tablet' : /Mobi/i.test(navigator.userAgent) ? 'mobile' : 'desktop', source:source()};
      start=performance.now(); void send();
      timer=setInterval(()=>{if (!document.hidden) void send();},15000);
    }
    if (visit) survey();
  }
  function action(e) {
    if (!(e.target instanceof Element)) return;
    if (!visit || visit.acted || !onIndex() ||
        e.target.closest('#guide-survey,[aria-labelledby="cookie-title"],footer')) return;
    const selector=e.type==='click'?'main a, main button, header nav a, section a, [id^="category-item-"], [id^="business-details-btn-"]':'#search-input,#neighborhood-select';
    if (e.target.closest(selector)) {visit.acted=true; void send();}
  }
  for (const event of ['input','change','click']) document.addEventListener(event,action,true);
  window.addEventListener('gca:cookie-consent-change',e=>{allowed=e.detail?.analytics===true;sync();});
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){pause();void send();}
    else {sync();if(visit && start===null) start=performance.now();}
  });
  window.addEventListener('pagehide',()=>{pause();void send();});
  window.addEventListener('pageshow',()=>{sync();if(visit && !document.hidden && start===null) start=performance.now();});
  new MutationObserver(()=>{if(!pending){pending=true;queueMicrotask(()=>{pending=false;sync();});}}).observe(document.documentElement,{childList:true,subtree:true});
})();
