/* ZebraTrack — tracker analityczny i konwersji.
 * Szablon serwowany przez backend (TrackerScriptService): znaczniki __ZT_*__ w CONFIG są
 * podmieniane na konfigurację projektu, a całość jest minifikowana. Nie edytuj ich ręcznie.
 * Endpointy przyjmują POST application/x-www-form-urlencoded.
 */
(function () {
'use strict';

var CONFIG = {
  apiBaseUrl: '__ZT_API_BASE_URL__', // adres backendu, bez końcowego /
  projectId: '__ZT_PROJECT_ID__', // ID projektu w backendzie
  privacyMode: '__ZT_PRIVACY_MODE__', // consent | cookieless | standard
  botPattern: '__ZT_BOT_PATTERN__', // User-Agenty botów AI (liczy je wtyczka serwerowa, nie ten skrypt)
  endpoints: {
    pageview: '/collect/pageview',
    ads: '/collect/ads',
    conversion: '/collect/conversion',
    booksy: '/collect/booksy'
  }
};

var PROJECT_ID = Number(CONFIG.projectId), API_BASE;
try {
  var base = new URL(CONFIG.apiBaseUrl);
  if (base.protocol !== 'https:' || base.username || base.password || base.search || base.hash) throw new Error('Nieprawidłowy adres HTTPS');
  API_BASE = base.href.replace(/\/+$/, '');
} catch(e) { console.warn('[ZebraTrack] Ustaw CONFIG.apiBaseUrl na własny adres HTTPS.'); return; }
if (!Number.isInteger(PROJECT_ID) || PROJECT_ID <= 0) { console.warn('[ZebraTrack] Ustaw CONFIG.projectId.'); return; }
if (['consent','cookieless','standard'].indexOf(CONFIG.privacyMode) < 0) { console.warn('[ZebraTrack] Nieznany tryb prywatności.'); return; }
/* Boty AI renderujące JS i przeglądarki sterowane automatycznie nie są liczone jako odsłony:
 * boty AI rejestruje wtyczka serwerowa (BotVisit), więc wysyłka stąd dublowałaby wizytę.
 */
try { if (navigator.webdriver || new RegExp(CONFIG.botPattern, 'i').test(navigator.userAgent || '')) return; } catch(e) {}
var registry = window.__zebraTrack = window.__zebraTrack || {};
if (registry[PROJECT_ID]) return; // blokada dwukrotnego uruchomienia
registry[PROJECT_ID] = true;

/* Nie wysyłamy fragmentów # ani dowolnych parametrów z adresu (np. tokenów płatności).
 * Zachowujemy wyłącznie parametry kampanii; identyfikatory zamówień są pobierane osobno.
 */
var CAMPAIGN_KEYS = ['utm_source','utm_medium','utm_campaign','utm_content','utm_term','utm_id','gclid','fbclid','msclkid','ttclid','dclid','twclid','srsltid'];
function ztSafeUrl(raw) {
  if(!raw)return '';
  try { var u = new URL(raw, location.href); if(!/^https?:$/.test(u.protocol))return '';
    var params = new URLSearchParams(); CAMPAIGN_KEYS.forEach(function(k){var v=u.searchParams.get(k);if(v)params.set(k,v.slice(0,500));});
    return u.origin+u.pathname+(params.toString()?'?'+params.toString():'');
  } catch(e){return '';}
}
var url=ztSafeUrl(location.href), ref=ztSafeUrl(document.referrer), ttl=(document.title||'').slice(0,300);
var SESSION_ID='', VISITOR_ID='', AD_SESSION_ID='', ztActive=false, ztPageSent=false;
var KEY_PREFIX='zt_'+PROJECT_ID+'_';
function ztKey(k){return KEY_PREFIX+k;}
function ztRead(storage,k){try{return window[storage].getItem(ztKey(k))||'';}catch(e){return '';}}
function ztWrite(storage,k,v){try{window[storage].setItem(ztKey(k),String(v));}catch(e){}}
function ztRemove(storage,k){try{window[storage].removeItem(ztKey(k));}catch(e){}}
function ztCookie(k){try{var m=document.cookie.split(';').map(function(x){return x.trim();}).find(function(x){return x.indexOf(ztKey(k)+'=')===0;});return m?m.slice(ztKey(k).length+1):'';}catch(e){return '';}}
function ztSetCookie(k,v,seconds){try{document.cookie=ztKey(k)+'='+v+';Max-Age='+seconds+';Path=/;SameSite=Lax'+(location.protocol==='https:'?';Secure':'');}catch(e){}}
function ztRandom(prefix){try{if(window.crypto&&window.crypto.randomUUID)return prefix+window.crypto.randomUUID().replace(/-/g,'');}catch(e){}return prefix+Math.random().toString(36).slice(2)+Date.now().toString(36);}

/* consent: bez zgody nie wysyła zdarzeń ani nie utrwala identyfikatorów.
 * cookieless: tylko identyfikatory sesyjne (sessionStorage), wysyłka aktywna.
 * standard: trwałe identyfikatory i wysyłka niezależnie od CMP.
 * Własny CMP: window.zebraTrackConsent(true/false).
 */
function ztCmp(){try{
  var cb=window.Cookiebot;if(cb&&cb.consent&&(cb.hasResponse||cb.consented||cb.declined))return !!cb.consent.statistics;
  if(typeof window.getCkyConsent==='function'){var c=window.getCkyConsent();if(c&&c.categories&&(c.isUserActionCompleted||c.categories.analytics))return !!c.categories.analytics;}
  var cz=document.cookie.match(/(^|;)\s*cmplz_statistics=(allow|deny)/);if(cz)return cz[2]==='allow';
  var dl=window.dataLayer||[],g='';for(var i=0;i<dl.length;i++){var a=dl[i];if(a&&a[0]==='consent'&&a[2]&&a[2].analytics_storage)g=a[2].analytics_storage;}
  if(g==='granted')return true;if(g==='denied')return false;
}catch(e){}return null;}
function ztConsent(){if(typeof window.__zebraTrackConsent==='boolean')return window.__zebraTrackConsent;var c=ztCmp();return c!==null?c:ztRead('localStorage','consent')==='1';}
function ztMayTrack(){return CONFIG.privacyMode!=='consent'||ztConsent();}
function ztPersist(){return CONFIG.privacyMode==='standard'||(CONFIG.privacyMode==='consent'&&ztConsent());}
window.zebraTrackConsent=function(v){window.__zebraTrackConsent=!!v;ztWrite('localStorage','consent',v?'1':'0');ztRefreshConsent();};

// Storage danych pomocniczych: projektowy namespace, bez odczytu trwałych danych w trybie cookieless.
function ztLS(){return {
  getItem:function(k){if(!ztMayTrack())return null;return (ztPersist()?ztRead('localStorage',k):'')||ztRead('sessionStorage',k)||null;},
  setItem:function(k,v){if(!ztMayTrack())return;ztWrite(ztPersist()?'localStorage':'sessionStorage',k,v);},
  removeItem:function(k){ztRemove('localStorage',k);ztRemove('sessionStorage',k);}
};}
function ztForget(){['visitor','visitor_exp','zt_dl_atc','zt_co_cart'].forEach(function(k){ztRemove('localStorage',k);ztRemove('sessionStorage',k);});
  ['session','visitor','ad_session'].forEach(function(k){ztRemove('sessionStorage',k);});ztSetCookie('visitor','',0);ztSetCookie('ad_session','',0);
  SESSION_ID=VISITOR_ID=AD_SESSION_ID='';
}
function ztCampaign(){var p=new URLSearchParams(location.search),out={};CAMPAIGN_KEYS.forEach(function(k){out[k]=(p.get(k)||'').slice(0,500);});return out;}
function ztInitIdentity(){
  SESSION_ID=ztRead('sessionStorage','session')||ztRandom('s_');ztWrite('sessionStorage','session',SESSION_ID);
  if(ztPersist()){
    var exp=Number(ztRead('localStorage','visitor_exp'));
    VISITOR_ID=(exp>Date.now()?ztRead('localStorage','visitor'):'')||ztCookie('visitor')||ztRandom('v_');
    ztWrite('localStorage','visitor',VISITOR_ID);ztWrite('localStorage','visitor_exp',Date.now()+7776000000);ztSetCookie('visitor',VISITOR_ID,7776000);
    AD_SESSION_ID=ztCookie('ad_session');
  }else{VISITOR_ID=ztRead('sessionStorage','visitor')||ztRandom('v_');ztWrite('sessionStorage','visitor',VISITOR_ID);AD_SESSION_ID=ztRead('sessionStorage','ad_session');}
  var p=ztCampaign();if(!AD_SESSION_ID&&CAMPAIGN_KEYS.some(function(k){return !!p[k];})){
    AD_SESSION_ID=ztRandom('ad_');if(ztPersist())ztSetCookie('ad_session',AD_SESSION_ID,2592000);else ztWrite('sessionStorage','ad_session',AD_SESSION_ID);
  }
}

/* Transport: fallback XHR również gdy sendBeacon zwróci false. */
function ztPost(endpoint,data){
  if(!ztMayTrack())return false;
  if(typeof endpoint!=='string'||endpoint.charAt(0)!=='/'||endpoint.charAt(1)==='/')return false;
  try{var body=Object.keys(data).map(function(k){return encodeURIComponent(k)+'='+encodeURIComponent(data[k]);}).join('&');
    if(navigator.sendBeacon){try{if(navigator.sendBeacon(API_BASE+endpoint,new Blob([body],{type:'application/x-www-form-urlencoded'})))return true;}catch(e){}}
    var x=new XMLHttpRequest();x.open('POST',API_BASE+endpoint,true);x.setRequestHeader('Content-Type','application/x-www-form-urlencoded');x.timeout=3000;x.send(body);return true;
  }catch(e){return false;}
}
function ztPageview(event){return ztPost(CONFIG.endpoints.pageview,{url:url,referrer:ref,title:ttl,project_id:PROJECT_ID,session_id:SESSION_ID,ad_session_id:AD_SESSION_ID,visitor_id:VISITOR_ID,event:event});}
function ztTrackAds(){var p=ztCampaign();if(!CAMPAIGN_KEYS.some(function(k){return !!p[k];}))return;
  p.url=url;p.referrer=ref;p.project_id=PROJECT_ID;p.session_id=AD_SESSION_ID;
  ztPost(CONFIG.endpoints.ads,p);
}
function ztRefreshConsent(){
  if(!ztMayTrack()){if(ztActive){ztForget();ztActive=false;ztPageSent=false;}return;}
  if(ztActive)return;ztActive=true;ztLeft=false;ztInitIdentity();ztPageSent=ztPageview('pageview');ztTrackAds();
}
var ztLeft=false;
function ztLeave(){if(ztLeft||!ztPageSent||!ztMayTrack())return;ztLeft=true;ztPageview('leave');}
window.addEventListener('beforeunload',ztLeave);
window.addEventListener('pagehide',ztLeave);
document.addEventListener('visibilitychange',function(){if(document.visibilityState==='hidden')ztLeave();else ztLeft=false;});
window.addEventListener('CookiebotOnAccept',ztRefreshConsent);
window.addEventListener('CookiebotOnDecline',ztRefreshConsent);
document.addEventListener('cookieyes_consent_update',ztRefreshConsent);

/* ── Conversion tracking ── */
/* CONV_ITEMS_v1: opcjonalne pozycje (produkty) -> api zapisuje je w conversion_items */
function ztConversion(t,v,l,items){ztRefreshConsent();if(!ztMayTrack())return;var d={project_id:PROJECT_ID,session_id:SESSION_ID,ad_session_id:AD_SESSION_ID||'',visitor_id:VISITOR_ID,url:url,event_type:t,event_value:v||'',event_label:l||''};
  if(items&&items.length){try{d.items=JSON.stringify(items.slice(0,50));}catch(e){}}
  ztPost(CONFIG.endpoints.conversion,d);}

/* ── CMS_SPLIT_v1: detekcja platformy + cena/nazwa produktu (per CMS) ── */
function ztDetectCMS(){try{
  if(typeof window.prestashop!=='undefined'&&window.prestashop)return'presta';
  var b=document.body;
  /* SHOPER_TRACK_v1: Shoper = globalny Shop.values + klasa body shop_* (lub frontAPI); SHOPER_DETECT_FN_v1: Shop w Shoperze to funkcja, nie obiekt */
  if(window.Shop&&(typeof window.Shop==='object'||typeof window.Shop==='function')&&window.Shop.values&&(window.frontAPI||(b&&/(^|\s)shop_[a-z]/.test(b.className||''))))return'shoper';
  if(b&&(b.className.indexOf('woocommerce')!==-1||document.querySelector('body.woocommerce,body.woocommerce-page,.woocommerce-checkout')))return'woo';
  if(typeof window.wc_add_to_cart_params!=='undefined')return'woo';
  if(window.Shopify)return'shopify';
}catch(e){}return'generic';}
var CMS=ztDetectCMS();
/* SHOPER_TRACK_v1: tracker w <head> startuje przed globalami sklepu (Shoper definiuje Shop na koncu body) - ponowna detekcja po DOM */
if(CMS==='generic'&&document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){CMS=ztDetectCMS();});
function ztAmount(s){s=String(s||'').replace(/[^\d,.\-]/g,'');if(!s)return 0;s=s.replace(/\s/g,'');
  if(s.indexOf(',')!==-1&&s.indexOf('.')!==-1){if(s.lastIndexOf(',')>s.lastIndexOf('.'))s=s.replace(/\./g,'').replace(',','.');else s=s.replace(/,/g,'');}
  else if(s.indexOf(',')!==-1)s=s.replace(',','.');var n=parseFloat(s);return(isFinite(n)&&n>0)?n:0;}
function ztProductPrice(){var sels;
  if(CMS==='presta'){var mt=document.querySelector('meta[property="product:price:amount"]');if(mt&&mt.getAttribute('content')){var mv=ztAmount(mt.getAttribute('content'));if(mv>0)return mv;}
    var cp=document.querySelector('.current-price-display[content],.current-price [content],[itemprop="price"][content]');if(cp&&cp.getAttribute('content')){var cv2=ztAmount(cp.getAttribute('content'));if(cv2>0)return cv2;}
    sels=['.current-price-display','.current-price .price','.product-price .price','.current-price','[itemprop="price"]'];}
  else if(CMS==='woo')sels=['.summary .price ins .amount','.summary .price .amount','p.price .amount','.woocommerce-Price-amount'];
  /* SHOPER_ITEMS_v1: .main-price Shoper odswieza po zmianie wariantu - ma pierwszenstwo przed statycznym itemprop */
  else if(CMS==='shoper')sels=['#box_productfull .main-price','#box_productfull [itemprop="price"]','[itemprop="price"]','.main-price'];
  else sels=['[itemprop="price"]','.product-price','.price','.current-price'];
  for(var i=0;i<sels.length;i++){var el=document.querySelector(sels[i]);if(el){var v=ztAmount(el.getAttribute&&el.getAttribute('content')?el.getAttribute('content'):(el.textContent||''));if(v>0)return v;}}return 0;}
function ztProductName(){var sels;
  if(CMS==='presta')sels=['h1.h1','#main h1','[itemprop="name"]','h1.page-title'];
  else if(CMS==='woo')sels=['.product_title','h1.entry-title','[itemprop="name"]'];
  else if(CMS==='shoper')sels=['#box_productfull h1.name','h1.name','h1[itemprop="name"]','h1'];
  else sels=['h1.product-title','h1[itemprop="name"]','[itemprop="name"]:not(meta):not(script)','h1'];
  for(var i=0;i<sels.length;i++){var el=document.querySelector(sels[i]);var tx=el?ztCleanName(el.textContent):'';if(tx)return tx;}
  var og=document.querySelector('meta[property="og:title"]');if(og&&ztCleanName(og.getAttribute('content')))return ztCleanName(og.getAttribute('content'));
  return(document.title||'').replace(/\s+/g,' ').slice(0,150);}
function ztOnProductPage(){
  if(CMS==='presta'){try{return(window.prestashop.page&&window.prestashop.page.page_name==='product');}catch(e){return!!document.querySelector('#product,body#product');}}
  if(CMS==='woo')return!!document.querySelector('body.single-product,.single-product');
  if(CMS==='shoper')return/(^|\s)shop_product(\s|$)/.test(document.body.className||'');
  return!!document.querySelector('[itemprop="price"],.current-price,.product-price');}
/* Emituj add_to_cart: value=CENA (nie URL), label=NAZWA produktu */
/* ATC_CLEAN_v1: jeden klik = jedno zdarzenie; koszyk/zamowienie to nie dodanie do koszyka; nazwa bez smieci */
var ztAtcLast={k:'',t:0};
function ztCleanName(s){s=String(s||'').replace(/\s+/g,' ').trim();if(!s||s.charAt(0)==='{'||s.charAt(0)==='<'||s.indexOf('@context')!==-1)return'';return s.slice(0,150);}
/* SHOPER_ITEMS_v1: item = {id,vid,name,variant,price,qty} z formularza Shopera (karta produktu lub kafelek listy);
   event_value zostaje cena jednostkowa jak w innych CMS, ilosc i wariant ida w pozycji */
function ztAddToCart(fallbackName,item){if(!ztMayTrack())return;var op=ztOnProductPage();
  if(!op&&!(item&&item.price>0)&&/\/(order|zamowienie|zam%C3%B3wienie|checkout|koszyk|cart|basket|kasa|zamowienie-krok)(\/|$|\?|-)/i.test(location.pathname))return;
  var price=(item&&item.price>0)?item.price:(op?ztProductPrice():0);
  var name=ztCleanName(item&&item.name)||ztCleanName(op?ztProductName():'')||ztCleanName(fallbackName);
  var key=name+'|'+price+'|'+(item?item.vid+'|'+item.qty:''),now=Date.now();if(key===ztAtcLast.k&&now-ztAtcLast.t<3000)return;ztAtcLast={k:key,t:now};
  if(item){item.name=name;item.price=price;}
  ztConversion('add_to_cart',price>0?String(price):'',name,item?[item]:null);}
function ztShoperQty(s){var n=parseFloat(String(s||'').replace(',','.'));return(isFinite(n)&&n>0)?Math.round(n*1000)/1000:1;}
function ztShoperItem(btn){try{
  var f=btn.closest?btn.closest('form'):null,box=btn.closest?btn.closest('.product,[data-product-id]'):null,pf=document.getElementById('box_productfull');
  var onPf=!!(pf&&pf.contains(btn))||(!box&&ztOnProductPage());
  function iv(n){var e=f&&f.querySelector('[name="'+n+'"]');return e?String(e.value||''):'';}
  var it={id:iv('product_id')||(box&&box.getAttribute('data-product-id'))||'',vid:iv('stock_id'),name:'',variant:'',price:0,qty:ztShoperQty(iv('quantity'))};
  if(onPf){
    if(!it.id){var bm=(document.body.id||'').match(/(\d+)$/);if(bm)it.id=bm[1];}
    if(!it.vid){var se=document.querySelector('#box_productfull [name="stock_id"]');if(se)it.vid=String(se.value||'');}
    if(!f){var qe=document.querySelector('#box_productfull [name="quantity"]');if(qe)it.qty=ztShoperQty(qe.value);}
    it.price=ztProductPrice();it.name=ztProductName();
    var vs=[],sc=pf?pf.querySelectorAll('.stocks select'):[],k;
    for(k=0;k<sc.length;k++){var o=sc[k].options[sc[k].selectedIndex];if(o&&o.value!=='')vs.push(ztCleanName(o.textContent));}
    var rc=pf?pf.querySelectorAll('.stocks input[type="radio"]:checked'):[];
    for(k=0;k<rc.length;k++){var lb=rc[k].id?pf.querySelector('label[for="'+rc[k].id+'"]'):null;vs.push(ztCleanName(lb?lb.textContent:rc[k].value));}
    it.variant=vs.filter(Boolean).join(', ').slice(0,200);
  }else if(box){
    var pe=box.querySelector('.price > p > em')||box.querySelector('.price em');if(pe)it.price=ztAmount(pe.textContent);
    var ne=box.querySelector('.productname,.prodname,[itemprop="name"]:not(meta)');if(ne)it.name=ztCleanName(ne.textContent);
  }
  it.id=String(it.id).slice(0,64);it.vid=String(it.vid).slice(0,64);
  return it;}catch(e){return null;}}

/* ATC_LEAK_FIX_v1: napis koszyka tylko na krotkim tekscie samego przycisku (nie na calej karcie produktu) */
function ztCartText(t){t=String(t||'');return t.length>0&&t.length<=60&&(t.indexOf('dodaj do koszyka')!==-1||t.indexOf('add to cart')!==-1||t.indexOf('kup teraz')!==-1||t.indexOf('buy now')!==-1);}
/* PS_UPDATECART_v1: PrestaShop emituje updateCart po udanym dodaniu (rowniez gdy tracker jest wpiety przez GTM).
   Klik w przycisk tylko otwiera okno 5 s; gdy motyw nie emituje zdarzenia, po 5 s liczymy klik jak dawniej. */
var ZT_PS_HOOK=false,ztPsT=null,ztPsName='',ztPsLast=0;
function ztPsPending(nm){ztPsName=nm||'';if(ztPsT)clearTimeout(ztPsT);ztPsT=setTimeout(function(){ztPsT=null;if(Date.now()-ztPsLast>6000)ztAddToCart(ztPsName);},5000);}
function ztPsHook(){try{
  if(ZT_PS_HOOK||!window.prestashop||typeof window.prestashop.on!=='function')return;
  ZT_PS_HOOK=true;
  window.prestashop.on('updateCart',function(ev){try{
    var r=ev&&ev.reason;if(!r||r.linkAction!=='add-to-cart')return;
    ztPsLast=Date.now();if(ztPsT){clearTimeout(ztPsT);ztPsT=null;}
    var cart=r.cart||(ev.resp&&ev.resp.cart)||null,pr=null,ps=(cart&&cart.products)||[],k;
    for(k=0;k<ps.length;k++){if(String(ps[k].id_product)===String(r.idProduct)&&String(ps[k].id_product_attribute||0)===String(r.idProductAttribute||0)){pr=ps[k];break;}}
    var price=pr?ztAmount(pr.price_amount!=null?pr.price_amount:(pr.price_wt!=null?pr.price_wt:pr.price)):0;
    var q=(ev.resp&&parseFloat(ev.resp.quantity))||1;
    var it={id:String(r.idProduct||'').slice(0,64),vid:String(r.idProductAttribute||'').slice(0,64),name:ztCleanName(pr&&pr.name)||'',variant:ztCleanName(pr&&pr.attributes_small)||'',price:price,qty:q>0?q:1};
    ztAddToCart(it.name||ztPsName,it);
  }catch(x){}});
}catch(e){}}
ztPsHook();
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ztPsHook);
/* ATC_API_v1: publiczne API dla GTM / sklepow na wlasnym silniku.
   zebraTrackAddToCart({value, currency, items:[{item_id, item_name, item_variant, price, quantity}]}) - format GA4 ecommerce,
   albo plasko {name, price, id, quantity}. Tagi odpalone przed zaladowaniem trackera: window._ztq.push(['add_to_cart', {...}]). */
window.zebraTrackAddToCart=function(o){try{o=o||{};if(o.ecommerce)o=o.ecommerce;
  var it=(o.items&&o.items[0])?o.items[0]:o;
  var q=parseFloat(it.quantity!=null?it.quantity:(it.qty!=null?it.qty:o.quantity))||1;
  var price=ztAmount(it.price!=null?it.price:o.price);
  if(!(price>0)&&o.value!=null)price=Math.round(ztAmount(o.value)/q*100)/100;
  var item={id:String(it.item_id||it.id||'').slice(0,64),vid:String(it.item_variant_id||it.vid||'').slice(0,64),name:ztCleanName(it.item_name||it.name||o.name),variant:ztCleanName(it.item_variant||it.variant),price:price>0?price:0,qty:q>0?q:1};
  ztAddToCart(item.name,item);
}catch(e){}};
/* DL_ATC_READ_v1 (2026-11-05): BIERNY odczyt add_to_cart z dataLayer - tylko sklepy na wlasnym silniku (CMS generic).
   Tylko czytamy wpisy tablicy co 0,7 s: zero nadpisywania push(), zero zapisu do dataLayer, zero zmian w obiektach sklepu
   (zgodnie z DLREMOVE_v1). Format GA4 (event add_to_cart + ecommerce.items), gtag('event','add_to_cart',{...}) i stary UA (addToCart).
   Klik w przycisk czeka 4 s: gdy sklep wysle add_to_cart do dataLayer, liczy sie zdarzenie sklepu (z cena), klik przepada.
   Gdy w tej przegladarce sklep raz wyslal add_to_cart, kliki w ogole nie sa juz liczone (localStorage zt_dl_atc). */
var ztDlIdx=ztMayTrack()?0:(window.dataLayer||[]).length,ztDlPend=null,ztDlPendT=null;
function ztDlSeen(){try{return ztLS().getItem('zt_dl_atc')==='1';}catch(e){return false;}}
function ztDlFlush(){if(ztDlPendT){clearTimeout(ztDlPendT);ztDlPendT=null;var n=ztDlPend;ztDlPend=null;ztAddToCart(n);}}
function ztClickAtc(nm){if(!ztMayTrack())return;
  if(CMS!=='generic')return ztAddToCart(nm);
  if(ztDlSeen())return;
  ztDlPend=nm;if(ztDlPendT)clearTimeout(ztDlPendT);ztDlPendT=setTimeout(ztDlFlush,4000);}
window.addEventListener('pagehide',ztDlFlush);
function ztDlConv(x){try{
  if(!x||typeof x!=='object')return null;
  var ev='',p=null,i,its;
  if(x[0]==='event'&&typeof x[1]==='string'){ev=x[1];p=x[2];}else{ev=x.event;p=x.ecommerce;}
  if(!p||typeof p!=='object')return null;
  if(ev==='add_to_cart'){its=p.items;if(!its||!its.length)return null;i=its[0]||{};
    return{value:p.value,items:[{item_id:i.item_id||i.id||'',item_name:i.item_name||i.name||'',item_variant:i.item_variant||i.variant||'',price:i.price,quantity:i.quantity}]};}
  if(ev==='addToCart'&&p.add&&p.add.products&&p.add.products.length){i=p.add.products[0]||{};
    return{items:[{item_id:i.id||'',item_name:i.name||'',item_variant:i.variant||'',price:i.price,quantity:i.quantity}]};}
}catch(e){}return null;}
function ztDlScan(){try{
  if(!ztMayTrack()){ztDlIdx=(window.dataLayer||[]).length||0;return;}
  if(CMS!=='generic'||document.readyState==='loading')return;
  var dl=window.dataLayer;if(!dl||typeof dl.length!=='number')return;
  if(ztDlIdx>dl.length)ztDlIdx=0;
  for(;ztDlIdx<dl.length;ztDlIdx++){var o=ztDlConv(dl[ztDlIdx]);if(!o)continue;
    try{ztLS().setItem('zt_dl_atc','1');}catch(e){}
    if(ztDlPendT){clearTimeout(ztDlPendT);ztDlPendT=null;ztDlPend=null;}
    window.zebraTrackAddToCart(o);}
}catch(e){}}
setInterval(ztDlScan,700);

/* ── Click listener (tel / email / cart / external / AI buttons) ── */
document.addEventListener('click',function(e){
  if(!ztMayTrack())return;
  var el=e.target;
  for(var i=0;i<5;i++){if(!el||el===document)return;if(el.tagName==='A')break;el=el.parentElement;}
  if(!el||el.tagName!=='A'){
    /* ATC_LEAK_FIX_v1: szukamy prawdziwego przycisku (BUTTON, input submit, role=button) do 5 poziomow w gore.
       Bez przycisku = koniec. Wczesniej petla zostawiala dowolny element nadrzedny (np. cala karte produktu)
       i klik w opis/zdjecie/odstep obok przycisku liczyl sie jako add_to_cart. */
    var btn=e.target,bok=false;
    for(var j=0;j<5;j++){if(!btn||btn===document||!btn.tagName)return;if(btn.tagName==='BUTTON'||(btn.tagName==='INPUT'&&btn.type==='submit')||(btn.getAttribute&&btn.getAttribute('role')==='button')){bok=true;break;}btn=btn.parentElement;}
    if(!bok)return;
    if(btn){
      var t=(btn.textContent||btn.value||'').replace(/\s+/g,' ').trim().toLowerCase(),c=String(btn.className||'').toLowerCase();
      var isSubmit=(btn.type==='submit'||btn.getAttribute('data-button-action')==='add-to-cart');
      var hasCartClass=c.indexOf('add_to_cart')!==-1||c.indexOf('add-to-cart')!==-1;
      /* SHOPER_TRACK_v1: przycisk Shopera .addtobasket (tekst bywa samo "Do koszyka"); na liscie nazwa z kafelka produktu */
      if(CMS==='shoper'&&/(^|\s)addtobasket(\s|$)/.test(c)&&!btn.disabled){
        ztAddToCart(t,ztShoperItem(btn));return;
      }
      var hasCartText=ztCartText(t);
      /* PS_UPDATECART_v1: PrestaShop - liczy zdarzenie sklepu updateCart (faktyczne dodanie); klik tylko czeka na nie */
      if(CMS==='presta'&&ZT_PS_HOOK&&(btn.getAttribute('data-button-action')==='add-to-cart'||hasCartClass||hasCartText)){ztPsPending(btn.getAttribute('data-product-name')||t);return;}
      /* Woo AJAX add (single_add_to_cart_button) obsłuży hook jQuery 'added_to_cart' — nie dubluj */
      var isWooAjax=(CMS==='woo'&&c.indexOf('single_add_to_cart_button')!==-1);
      /* Tylko śledź jeśli: prawdziwy submit LUB tekst pasuje — nie każdy button z klasą cart */
      if(((hasCartClass&&(isSubmit||hasCartText))||hasCartText)&&!isWooAjax)
        ztClickAtc(btn.getAttribute('data-product-name')||t); /* DL_ATC_READ_v1 */
    }
    return;
  }
  var href=(el.getAttribute('href')||'').trim();
  /* ── WooCommerce <a class="add_to_cart_button"> ── */
  var ac=(el.className||'').toLowerCase();
  var hasCartData=el.getAttribute('data-button-action')==='add-to-cart'||el.getAttribute('data-product-id');
  if(ac.indexOf('add_to_cart_button')!==-1||(ac.indexOf('add_to_cart')!==-1&&hasCartData)){ztAddToCart(el.getAttribute('data-product_name')||el.textContent.trim());return;}
  /* ATC_LEAK_FIX_v1: link-przycisk sklepu na wlasnym silniku (href pusty / # / javascript:) z krotkim napisem "Dodaj do koszyka" */
  if((!href||href.charAt(0)==='#'||/^javascript:/i.test(href))&&ztCartText((el.textContent||'').replace(/\s+/g,' ').trim().toLowerCase())){if(CMS==='presta'&&ZT_PS_HOOK)ztPsPending(el.textContent.trim());else ztClickAtc(el.textContent.trim());return;}
  if(!href||href==='#')return;
  if(href.indexOf('tel:')===0)ztConversion('phone_click',href.replace('tel:',''),el.textContent.trim().slice(0,100));
  else if(href.indexOf('mailto:')===0){var em=href.replace('mailto:','').split('?')[0];if(em.indexOf('@')!==-1)ztConversion('email_click',em,el.textContent.trim().slice(0,100));}
  else if(el.className&&(el.className.indexOf('ai-share')!==-1||el.className.indexOf('aisb-')!==-1))ztConversion('ai_button',el.getAttribute('data-ai')||el.textContent.trim().slice(0,50),'AI Share Button');
  else{try{
    var _pu=new URL(href,location.href); if(_pu.protocol!=='http:'&&_pu.protocol!=='https:')return; var lh=_pu.hostname;
    var skipHosts=['chat.deepseek.com','perplexity.ai','chat.openai.com','claude.ai','gemini.google.com','copilot.microsoft.com','chat.mistral.ai','meta.ai','kimi.ai'];
    var skipParams=href.indexOf('udm=50')!==-1||href.indexOf('x.com/i/grok')!==-1;
    var isSkip=skipParams||skipHosts.some(function(h){return lh===h||lh.endsWith('.'+h);});
    var isSocialShare=href.indexOf('facebook.com/sharer')!==-1||href.indexOf('pinterest.com/pin/create')!==-1||href.indexOf('twitter.com/intent/tweet')!==-1||href.indexOf('linkedin.com/sharing')!==-1;
    var _socHosts=['facebook.com','fb.com','m.me','messenger.com','instagram.com','tiktok.com','youtube.com','youtu.be','x.com','twitter.com','linkedin.com','pinterest.com','threads.net','snapchat.com','whatsapp.com','wa.me','t.me'];
    var _isSoc=_socHosts.some(function(h){return lh===h||lh.endsWith('.'+h);});
    var _bookHosts=['booksy.com','znanylekarz.pl','moment.pl','calendly.com','reservio.com','setmore.com','fresha.com','versum.com','zjedz.my','mojstolik.pl','opentable.com','opentable.pl','thefork.pl','thefork.com','glovoapp.com','wolt.com','pyszne.pl','ubereats.com','food.bolt.eu'];
    var _isBook=_bookHosts.some(function(h){return lh===h||lh.endsWith('.'+h);});
    if(lh&&lh!==location.hostname&&lh!=='www.'+location.hostname&&location.hostname!=='www.'+lh&&!isSkip){if(_isBook)ztConversion('booking_click',ztSafeUrl(href).slice(0,500),el.textContent.trim().slice(0,100));else if(_isSoc||isSocialShare)ztConversion('social_exit',ztSafeUrl(href).slice(0,500),el.textContent.trim().slice(0,100));else ztConversion('external_link',ztSafeUrl(href).slice(0,500),el.textContent.trim().slice(0,100));}
  }catch(err){}}
},true);

/* ── WooCommerce add_to_cart (natywny event AJAX) ── */
/* WOO_FORM_SUBMIT_v1: karta produktu Woo bez AJAX wysyla form.cart i przeladowuje strone - 'added_to_cart' nie pada,
   wiec liczymy submit formularza. Gdy motyw robi AJAX po submit, 'added_to_cart' w ciagu 10 s jest pomijane. */
var ztWooSubmitT=0;
document.addEventListener('submit',function(e){try{var f=e.target;
  if(CMS!=='woo'||!f||!f.matches||!f.matches('form.cart')||f.matches('.woocommerce-cart-form'))return;
  ztWooSubmitT=Date.now();ztAddToCart('');}catch(x){}},true);
if(CMS==='woo'&&typeof jQuery!=='undefined')jQuery(document.body).on('added_to_cart',function(ev,fr,h,btn){if(Date.now()-ztWooSubmitT<10000)return;var nm=btn?(btn.data('product_name')||btn.attr('aria-label')||btn.text().trim()):'';if(!nm)nm=ztProductName();var pr=ztProductPrice();ztConversion('add_to_cart',pr>0?String(pr):'',(nm||'').slice(0,150));});

/* FORM_SUBMIT_v1 (2026-11-06): wyslany formularz kontaktowy = form_submit.
   Wtyczki (CF7, WPForms, Elementor, Gravity, Fluent, Formidable, Ninja, HubSpot) liczone dopiero po SUKCESIE - ich wlasne zdarzenia.
   Pozostale formularze: submit po walidacji przegladarki, gdy formularz wyglada na kontaktowy (pole wiadomosci / telefon / e-mail + 2 pola).
   Pomijane: wyszukiwarka, logowanie, haslo, koszyk, kasa, komentarze, sam newsletter.
   RODO: tresci pol NIGDY nie wysylamy - tylko zrodlo, id i nazwa formularza. Ten sam formularz najwyzej raz na 30 s. */
var ztFormT={},ZT_FORM_PLUGIN='.wpcf7-form,.wpforms-form,.elementor-form,form[id^="gform_"],form.frm-fluent-form,form.frm-show-form,.nf-form-cont form,.hs-form';
function ztFormName(f){var n='';try{if(!f||!f.getAttribute)return'';n=f.getAttribute('aria-label')||f.getAttribute('data-form-name')||f.getAttribute('name')||'';
  if(!n){var h=f.querySelector('legend,h1,h2,h3,h4');if(h)n=h.textContent||'';}
  if(!n){var p=f.parentElement;for(var i=0;i<3&&p&&!n;i++,p=p.parentElement){var hh=p.querySelector&&p.querySelector('h1,h2,h3,h4');if(hh&&!f.contains(hh))n=hh.textContent||'';}}}catch(x){}
  return String(n).replace(/\s+/g,' ').trim().slice(0,100);}
function ztFormSent(src,id,f){if(!ztMayTrack())return;var k=src+'|'+(id||'');var now=Date.now();if(ztFormT[k]&&now-ztFormT[k]<30000)return;ztFormT[k]=now;
  ztConversion('form_submit',(src+':'+(id||'form')).slice(0,200),ztFormName(f)||src);}
/* Contact Form 7 - zdarzenie DOM po wyslaniu maila */
document.addEventListener('wpcf7mailsent',function(e){try{ztFormSent('cf7',e.detail&&e.detail.contactFormId,e.target);}catch(x){}},false);
/* HubSpot - komunikat z ramki formularza */
window.addEventListener('message',function(e){try{var d=e.data;if(/^https:\/\/([a-z0-9-]+\.)*(hubspot\.com|hsforms\.com|hsforms\.net)$/.test(e.origin)&&d&&d.type==='hsFormCallback'&&d.eventName==='onFormSubmitted')ztFormSent('hubspot',d.id,null);}catch(x){}});
/* BOOKSY_WIDGET_v1 (2026-12-08): przycisk widgetu Booksy to div (modal z ramka booksy.com), nie link - klik w link go nie lapal.
   Klik w przycisk albo komunikat ramki events.ready = otwarcie rezerwacji -> booking_click (jak klik w link Booksy, raz na 30 s).
   Komunikat events.close.appointmentCompleted===true -> booking_complete (rezerwacja potwierdzona, raz na widget). */
var ztBk={o:0};
function ztBkHref(){var a=document.querySelector('a.booksy-business-link');return ztSafeUrl((a&&a.href)||'https://booksy.com/widget').slice(0,500);}
function ztBkOpen(){if(!ztMayTrack())return;var now=Date.now();if(now-ztBk.o<30000)return;ztBk.o=now;ztConversion('booking_click',ztBkHref(),'Booksy (widget)');}
document.addEventListener('click',function(e){try{var t=e.target;if(t&&t.closest&&t.closest('.booksy-widget-button'))ztBkOpen();}catch(x){}},true);
window.addEventListener('message',function(e){try{
  if(!ztMayTrack())return;
  if(!/(^|\.)booksy\.com$/.test(String(e.origin||'').replace(/^https?:\/\//,'')))return;
  var d=e.data;if(typeof d==='string'){try{d=JSON.parse(d);}catch(x){return;}}
  if(!d||!d.uniqueId||!d.events)return;
  if(d.events.ready)ztBkOpen();
  var u='c'+String(d.uniqueId).slice(0,40);
  if(d.events.close&&d.events.close.appointmentCompleted===true&&!ztBk[u]){ztBk[u]=1;ztConversion('booking_complete',ztBkHref(),'Booksy: rezerwacja potwierdzona');}
}catch(x){}});
/* BOOKSY_STEPS_v1 (2026-12-08): kroki rezerwacji w widgecie Booksy. Ramka booksy.com nie pokazuje tresci, wysyla tylko
   wysokosc okna (events.resize) i zamkniecie. Desktop (szerokosc >= 700): lista uslug (>1500 px) -> wybor terminu (760-900)
   -> logowanie (600-760) = booking_step time/login (mikro, raz na widget). Sekwencja wysokosci idzie do collect/booksy
   (kalibracja ekranu potwierdzenia, bez danych osobowych) przy zamknieciu okna albo opuszczeniu strony. */
var ztBkTr={};
function ztBkT(u){return ztBkTr[u]||(ztBkTr[u]={h:[],w:0,list:0,st:{},sent:0,done:''});}
function ztBkStep(r,s,l){if(r.st[s])return;r.st[s]=1;ztConversion('booking_step',s,'Booksy: '+l);}
function ztBkSend(r){if(!ztMayTrack())return;if(r.sent||!r.h.length)return;r.sent=1;
  try{ztPost(CONFIG.endpoints.booksy,{project_id:PROJECT_ID,session_id:SESSION_ID,url:url,w:String(r.w),trace:r.h.join(',').slice(0,600),done:r.done,steps:Object.keys(r.st).join(',')});}catch(x){}}
window.addEventListener('message',function(e){try{
  if(!ztMayTrack())return;
  if(!/(^|\.)booksy\.com$/.test(String(e.origin||'').replace(/^https?:\/\//,'')))return;
  var d=e.data;if(typeof d==='string'){try{d=JSON.parse(d);}catch(x){return;}}
  if(!d||!d.uniqueId||!d.events)return;
  var r=ztBkT(String(d.uniqueId).slice(0,40)),ev=d.events;
  if(ev.ready&&r.sent){r.sent=0;r.h=[];r.st={};r.list=0;r.done='';}
  if(ev.resize){var h=parseInt(ev.resize.height,10)||0,w=parseInt(ev.resize.width,10)||0;r.w=w;
    if(h&&r.h[r.h.length-1]!==h&&r.h.length<80)r.h.push(h);
    if(w>=700){if(h>1500)r.list=1;
      else if(h>760&&h<=900)ztBkStep(r,'time','wybor terminu');/* v2.6.5: Booksy potrafi podmienic ramke po kliknieciu Umow - bez wymogu listy w tej samej ramce */
      else if(r.st.time&&h>=600&&h<=760)ztBkStep(r,'login','logowanie');}}
  if(ev.close){r.done=ev.close.appointmentCompleted===true?'1':(ev.close.appointmentCompleted===false?'0':'');ztBkSend(r);}
}catch(x){}});
window.addEventListener('pagehide',function(){try{for(var k in ztBkTr)ztBkSend(ztBkTr[k]);}catch(x){}});
/* Wtyczki na jQuery - podpinamy, gdy jQuery jest juz na stronie */
var ztFormJq=false;
function ztFormBindJq(){var $=window.jQuery;if(ztFormJq||!$||!$.fn||!$.fn.on)return;ztFormJq=true;
  $(document).on('wpformsAjaxSubmitSuccess',function(e){var f=e.target;ztFormSent('wpforms',f&&f.getAttribute&&f.getAttribute('data-formid'),f);});
  $(document).on('submit_success',function(e){var f=e.target;if(!f||!f.matches||!f.matches('.elementor-form'))return;var fi=f.querySelector('[name="form_id"]');ztFormSent('elementor',fi?fi.value:(f.getAttribute('name')||''),f);});
  $(document).on('gform_confirmation_loaded',function(e,id){ztFormSent('gravity',id,document.getElementById('gform_wrapper_'+id));});
  $(document).on('fluentform_submission_success',function(e){var f=e.target;ztFormSent('fluent',f&&f.getAttribute&&(f.getAttribute('data-form_id')||f.id),f);});
  $(document).on('frmFormComplete',function(e,f){ztFormSent('formidable',f&&f.id,f);});
  $(document).on('nfFormSubmitResponse',function(e,r){ztFormSent('ninja',r&&r.id,null);});}
ztFormBindJq();if(!ztFormJq){document.addEventListener('DOMContentLoaded',ztFormBindJq);window.addEventListener('load',ztFormBindJq);}
/* WPForms / Gravity bez AJAX: po przeladowaniu strona pokazuje potwierdzenie (raz na adres w sesji) */
function ztFormConfirm(){try{var c=document.querySelector('.wpforms-confirmation-container-full,.wpforms-confirmation-container,.gform_confirmation_message');if(!c)return;
  if(!ztMayTrack())return;var k='zt_fs_'+url;if(ztRead('sessionStorage',k))return;ztWrite('sessionStorage',k,'1');
  ztFormSent(c.className.indexOf('gform')!==-1?'gravity':'wpforms','confirm',c);}catch(x){}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ztFormConfirm);else ztFormConfirm();
/* CHECKOUT_STEP_v1 (2026-11-25): formularz w kasie sklepu (dostawa, adres, platnosc, "przejdz do kasy") = checkout_step,
   nie form_submit - to krok zakupu, a nie zapytanie od klienta. Kasa jak w panelu (SHF_CHECKOUT_RE), bez stron potwierdzenia.
   Pomijane: wyszukiwarka i newsletter (zostaja w zwyklej obsludze). */
var ZT_CO_RE=/supercheckout|\/zamowienie|\/zamow(\/|$|\?)|\/basket\/step|\/kasa(\/|$|\?)|\/checkout|\/order(\/|$|\?)|\/podsumowanie/i,ZT_CO_EX=/potwierdzenie|success|confirmation|thank|dziekuj|order-received/i,ztCoT={};
function ztIsCheckoutForm(f,act){try{
  if(/newsletter|mailerlite|mailchimp|getresponse|freshmail|sendinblue|brevo|klaviyo/.test(act+' '+String(f.className||'')+' '+(f.id||''))||f.querySelector('[name=submitNewsletter]'))return false;
  if(f.matches('[role=search],.search-form,.searchform')||f.querySelector('input[type=search],input[name=s],input[name=search_query],input[name=search]'))return false;
  if(f.matches('.woocommerce-cart-form,form.cart'))return false;
  if(f.matches('form.checkout,.woocommerce-checkout,#js-delivery,#checkout form,#checkout-personal-information-step form,#checkout-addresses-step form,#checkout-delivery-step form,#checkout-payment-step form'))return true;
  var p=location.pathname+location.search;if(ZT_CO_RE.test(p)&&!ZT_CO_EX.test(p))return true;
  return /checkout|zamowienie|supercheckout|\/order(\/|$|\?)/.test(act)&&!ZT_CO_EX.test(act);}catch(x){return false;}}
function ztCheckoutStep(f,act){var id=(f.id||f.getAttribute('name')||act.split('?')[0].slice(-80)||location.pathname.slice(0,80));
  var now=Date.now();if(ztCoT[id]&&now-ztCoT[id]<30000)return;ztCoT[id]=now;
  ztConversion('checkout_step',('checkout:'+id).slice(0,200),ztFormName(f)||'kasa');}
/* ACCOUNT_FORM_v1 (2026-11-25): formularz na koncie klienta (adres, dane osobowe, panel uzytkownika/eksperta) = account_form,
   nie form_submit - to obsluga konta, a nie zapytanie. Wyjatek: pytania klienta w panelu (np. "twoje-pytania") zostaja formularzem. */
var ZT_ACC_RE=/\/(adres|adresy|dane-osobiste|moje-konto|my-account|identity|address|addresses)(\/|$|\?)|\/panel\/(address|account|profil|profile)|\/panel-eksperta(\/|$|\?)/i;
function ztIsAccountForm(f,act){try{
  if(/newsletter|mailerlite|mailchimp|getresponse|freshmail|sendinblue|brevo|klaviyo/.test(act+' '+String(f.className||'')+' '+(f.id||''))||f.querySelector('[name=submitNewsletter]'))return false;
  if(f.matches('[role=search],.search-form,.searchform')||f.querySelector('input[type=search],input[name=s],input[name=search_query],input[name=search]'))return false;
  var p=location.pathname;if(/pytani|question|zapytan|kontakt|contact/i.test(p))return false;
  return ZT_ACC_RE.test(p+location.search);}catch(x){return false;}}
function ztAccountForm(f,act){var id=(f.id||f.getAttribute('name')||act.split('?')[0].slice(-80)||location.pathname.slice(0,80));
  var now=Date.now();if(ztCoT['a|'+id]&&now-ztCoT['a|'+id]<30000)return;ztCoT['a|'+id]=now;
  ztConversion('account_form',('account:'+id).slice(0,200),ztFormName(f)||'konto');}
/* Pozostale formularze */
document.addEventListener('submit',function(e){try{var f=e.target;if(!f||!f.matches||!f.querySelector)return;
  if(f.matches(ZT_FORM_PLUGIN)||f.closest('.wpcf7,.wpforms-container,.elementor-widget-form,.gform_wrapper,.fluentform,.nf-form-cont,.hbspt-form'))return;
  var act0=(f.getAttribute('action')||'').toLowerCase();
  if(ztIsCheckoutForm(f,act0)){if(f.checkValidity&&!f.checkValidity())return;ztCheckoutStep(f,act0);return;} /* CHECKOUT_STEP_v1 */
  if(ztIsAccountForm(f,act0)){if(f.checkValidity&&!f.checkValidity())return;ztAccountForm(f,act0);return;} /* ACCOUNT_FORM_v1 */
  if(f.matches('form.cart,.woocommerce-cart-form,form.checkout,.woocommerce-checkout,.woocommerce-form-login,.woocommerce-form-register,#commentform,.comment-form,[role=search],.search-form,.searchform'))return;
  if(f.querySelector('input[type=password],input[type=search],input[name=s],input[name=search_query],input[name=search]'))return;
  var act=(f.getAttribute('action')||'').toLowerCase();
  if(/cart|koszyk|basket|checkout|zamowienie|order|login|logowanie|register|rejestracja|newsletter|search|szukaj/.test(act))return;
  if(f.checkValidity&&!f.checkValidity())return;
  var ta=f.querySelector('textarea'),tel=f.querySelector('input[type=tel]'),em=f.querySelector('input[type=email]');
  var nf=f.querySelectorAll('input[type=text],input:not([type]),input[type=email],input[type=tel],select,textarea').length;
  if(!(ta||tel||(em&&nf>=3)))return;
  ztFormSent('form',f.id||f.getAttribute('name')||act.split('?')[0].slice(-80)||location.pathname.slice(0,80),f);}catch(x){}},true);

/* ── E-commerce: Purchase tracking ── v1.7.0 ── */

/* Deduplicja: jeden klucz sessionStorage per orderId (lub per URL jeśli brak ID).
   Chroni przed: 1) dataLayer+DOM oba się odpalają, 2) page refresh,
   3) GTM fired twice, 4) wc-blocks_thankyou + dataLayer jednocześnie. */
function ztPurchaseDone(oid) {
  if (!ztMayTrack()) return true;
  var key = ztKey('purchase_'+ (oid || url));
  try {
    if (sessionStorage.getItem(key)) return true;
    sessionStorage.setItem(key, '1');
  } catch(e) {}
  return false;
}

/* Publiczne API: zebraTrackPurchase({orderId, value, currency}) */
/* WOO_ITEMS_v1 (2026-11-23): pozycje zamowienia na stronie podziekowania.
   1) BIERNIE z dataLayer: ostatni wpis purchase (GA4 event/gtag z items albo UA ecommerce.purchase.products) - tylko odczyt,
      bez nadpisywania push i bez zapisu (DLREMOVE_v1),
   2) WooCommerce: tabela zamowienia (tr.order_item, szablon klasyczny i blokowy) - nazwa, link, wariant, ilosc, kwota pozycji.
   Pozycja bez id dostaje id produktu na serwerze (katalog sklepu po adresie albo nazwie). */
function ztDlPurchaseItems(){try{var dl=window.dataLayer;if(!dl||typeof dl.length!=='number')return [];
  for(var j=dl.length-1;j>=0;j--){var x=dl[j],its=null;if(!x||typeof x!=='object')continue;
    if(x[0]==='event'&&x[1]==='purchase'&&x[2]&&typeof x[2]==='object')its=x[2].items;
    else if(x.event==='purchase'&&x.ecommerce&&typeof x.ecommerce==='object')its=x.ecommerce.items;
    else if(x.ecommerce&&x.ecommerce.purchase&&x.ecommerce.purchase.products)its=x.ecommerce.purchase.products;
    if(!its||!its.length)continue;
    var out=[];for(var i=0;i<its.length&&out.length<50;i++){var p=its[i]||{};
      var q=parseFloat(p.quantity);out.push({id:String(p.item_id||p.id||'').slice(0,64),name:ztCleanName(p.item_name||p.name),variant:ztCleanName(p.item_variant||p.variant).slice(0,200),price:ztAmount(p.price),qty:q>0?q:1});}
    return out;}
}catch(e){}return [];}
function ztWooDomItems(){try{var out=[],rows=document.querySelectorAll('tr.order_item');
  for(var i=0;i<rows.length&&out.length<50;i++){var r=rows[i];
    var cell=r.querySelector('.product-name,.wc-block-order-confirmation-totals__product')||r.querySelector('td,th');if(!cell)continue;
    var a=cell.querySelector('a[href]'),qEl=cell.querySelector('.product-quantity')||r.querySelector('.product-quantity');
    var name=a?a.textContent:cell.textContent;if(!a&&qEl)name=name.replace(qEl.textContent,'');
    var vm=cell.querySelector('.wc-item-meta');if(!a&&vm)name=name.replace(vm.textContent,'');
    name=ztCleanName(name);if(!name)continue;
    var qty=1;if(qEl){var qm=(qEl.textContent||'').match(/(\d+(?:[.,]\d+)?)/);if(qm)qty=parseFloat(qm[1].replace(',','.'))||1;}
    var tEl=r.querySelector('.product-total .amount,.wc-block-order-confirmation-totals__total .amount,td:last-child .amount');
    var tot=tEl?ztAmount(tEl.textContent):0;
    out.push({id:'',name:name,variant:vm?ztCleanName(vm.textContent).slice(0,200):'',price:(tot>0&&qty>0)?Math.round(tot/qty*100)/100:0,qty:qty,
      url:a?String(a.href||'').split('#')[0].split('?')[0].slice(0,500):''});}
  return out;}catch(e){return [];}}
function ztWooItems(){var it=ztDlPurchaseItems();return it.length?it:ztWooDomItems();}
window.zebraTrackPurchase = function(opts) {
  opts = opts || {};
  var oid = String(opts.orderId || opts.order_id || '');
  if (ztPurchaseDone(oid)) return;
  var val = parseFloat(opts.value) || 0;
  var cur = opts.currency || 'PLN';
  var label = cur + (val ? ' ' + val.toFixed(2) : '') + (oid ? ' #' + oid : '');
  ztConversion('purchase', val > 0 ? val.toFixed(2) : '', label, Array.isArray(opts.items) ? opts.items.slice(0,50).map(function(p){return {id:String(p.item_id||p.id||'').slice(0,64),name:ztCleanName(p.item_name||p.name),variant:ztCleanName(p.item_variant||p.variant),price:ztAmount(p.price),qty:parseFloat(p.quantity||p.qty)||1};}) : null);
};

/* Zakup wykrywany na stronie potwierdzenia lub przez publiczne API; dataLayer jest odczytywana biernie. */

/* ── 2. WooCommerce: auto-detect order-received (fallback gdy brak GTM) ── */
/* WOO_THANKYOU_v2: slug endpointu bywa tlumaczony (np. /otrzymane-zamowienie/) - rozpoznanie takze po body class i ?key=wc_order_ */
(function() {
  function isThankYou() {
    if (/\/(zamowienie-otrzymane|otrzymane-zamowienie|order-received)\/\d+/.test(location.pathname)) return true;
    var b = document.body;
    if (b && /(^|\s)woocommerce-order-received(\s|$)/.test(b.className || '')) return true;
    return /[?&]key=wc_order_/.test(location.search) && !/[?&]pay_for_order=/.test(location.search);
  }

  function getOrderValue() {
    var sel = [
      '.woocommerce-order-overview__total .amount',
      '.woocommerce-order-overview .amount',
      '[data-title="\u0141\u0105cznie"] .amount',
      '[data-title="Total"] .amount',
      '.order-total .amount'
    ];
    for (var i = 0; i < sel.length; i++) {
      var el = document.querySelector(sel[i]);
      if (el) {
        var v = parseFloat(el.textContent.replace(/[^\d,\.]/g,'').replace(',','.'));
        if (v > 0) return v;
      }
    }
    return 0;
  }

  function getOrderId() {
    var um = location.pathname.match(/\/(\d+)\/?$/);
    if (um && /[?&]key=wc_order_/.test(location.search)) return um[1];
    var el = document.querySelector('.woocommerce-order-overview__order strong') ||
             document.querySelector('li.woocommerce-order-overview__order bdi') ||
             document.querySelector('.order strong');
    if (el) return el.textContent.trim();
    var m = location.pathname.match(/(?:zamowienie-otrzymane|order-received)\/(\d+)/);
    return m ? m[1] : '';
  }

  function doTrack() {
    if (!isThankYou()) return;
    var oid = getOrderId();
    /* Jeśli dataLayer już to obsłużył — pomijamy */
    if (ztPurchaseDone(oid || url)) return;
    var val = getOrderValue();
    var label = 'PLN' + (val ? ' ' + val.toFixed(2) : '') + (oid ? ' #' + oid : '');
    ztConversion('purchase', val > 0 ? val.toFixed(2) : '', label, ztWooItems()); /* WOO_ITEMS_v1 */
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', doTrack);
  } else {
    doTrack();
  }
})();

/* ── 2b. PrestaShop: order-confirmation (PS_ORDERID_v1) ── */
/* CHECKOUT_CART_v1 (2.4.9): PrestaShop - w koszyku i kasie zapamietujemy kwote i pozycje koszyka (localStorage, 6 h).
   Zakup z powrotu bramki platnosci (Przelewy24, Paynow), ktora nie pokazuje kwoty, bierze kwote i pozycje z koszyka. */
function ztCoCart(){try{var c=JSON.parse(ztLS().getItem('zt_co_cart')||'null');if(c&&c.a>0&&(Date.now()-c.t)<6*3600*1000)return c;}catch(e){}return null;}
(function(){
  if(CMS!=='presta')return;
  var pn='';try{pn=(window.prestashop.page&&window.prestashop.page.page_name)||'';}catch(e){}
  if(!/checkout|cart|order-opc|supercheckout/i.test(pn)&&!/supercheckout|\/zamowienie|\/koszyk|\/order(\/|$|\?)|\/cart(\/|$|\?)/i.test(location.pathname))return;
  function domTotal(){try{var bt=(document.body&&document.body.textContent)||'',re=/(?:razem|do zap[a\u0142]aty|suma ca[l\u0142]kowita)[^\d]{0,40}([\d\s]{1,9}[,.]\d{2})\s*(?:z[l\u0142]|pln)/gi,m,last=0;while((m=re.exec(bt)))last=ztAmount(m[1]);return last;}catch(e){return 0;}}
  function save(cart){try{
    var c=cart||(window.prestashop&&window.prestashop.cart);if(!c||!c.totals||!c.totals.total)return;
    var amt=parseFloat(c.totals.total.amount)||0,dt=domTotal();
    if(dt>0&&(!(amt>0)||(dt>=amt*0.8&&dt<=amt*1.5)))amt=dt;
    if(!(amt>0))return;
    var it=[],ps=c.products||[];
    for(var i=0;i<ps.length&&it.length<30;i++){var p=ps[i]||{};it.push({id:String(p.id_product||p.id||'').slice(0,64),vid:String(p.id_product_attribute||'').slice(0,64),name:ztCleanName(p.name),variant:'',price:parseFloat(p.price_amount||p.price_wt||0)||0,qty:parseInt(p.quantity||p.cart_quantity||1,10)||1});}
    ztLS().setItem('zt_co_cart',JSON.stringify({a:Math.round(amt*100)/100,i:it,t:Date.now()}));
  }catch(e){}}
  setTimeout(function(){save();},1500);
  try{window.prestashop.on('updatedCart',function(ev){save(ev&&ev.resp&&ev.resp.cart);});}catch(e){}
  window.addEventListener('pagehide',function(){save();});
  document.addEventListener('click',function(ev){try{var t=ev.target&&ev.target.closest&&ev.target.closest('button,input[type=submit],a');if(t)save();}catch(e){}},true);
})();
(function(){
  if(CMS!=='presta')return;
  function isConfirm(){
    try{var pn=window.prestashop.page&&window.prestashop.page.page_name;if(pn==='order-confirmation'||pn==='order-confirmation-stripe')return true;}catch(e){}
    var u=location.href;
    /* PAYNOW_RETURN_v1: Paynow (BLIK/przelew) konczy zamowienie na wlasnej stronie /module/paynow/return
       ("Dziekujemy za zamowienie" + numer zamowienia), bez przejscia na order-confirmation */
    try{if(window.prestashop.page&&window.prestashop.page.page_name==='module-paynow-return')return true;}catch(e){}
    if(/\/module\/paynow\/return/i.test(u)||/fc=module&module=paynow&controller=return/i.test(u))return true;
    /* P24_RETURN_v1: Przelewy24 konczy platnosc na /module/przelewy24payment/confirmation?session_hash=.. (bez order-confirmation) */
    try{var pn2=window.prestashop.page&&window.prestashop.page.page_name;if(pn2==='module-przelewy24payment-confirmation'||pn2==='module-przelewy24-paymentSuccessful')return true;}catch(e){}
    if(/\/module\/przelewy24payment\/confirmation/i.test(u)||/\/module\/przelewy24\/paymentSuccessful/i.test(u)||/module=przelewy24(payment)?&controller=(confirmation|paymentSuccessful)/i.test(u))return true;
    return /\/order-confirmation/i.test(u)||/controller=order-confirmation/i.test(u)||/\/potwierdzenie-zamowienia/i.test(u)||(/[?&]id_cart=\d+/.test(u)&&/[?&]id_module=\d+/.test(u));
  }
  if(!isConfirm())return;
  function getRef(){
    var sels=['#order-reference-value','.order-reference','#order-details .order-reference','#order-details','.paynow-return .order-data'];
    for(var i=0;i<sels.length;i++){var el=document.querySelector(sels[i]);if(el){var txt=(el.textContent||'').replace(/\s+/g,' ').trim();var rm=txt.match(/referencj[\u0105a][^A-Z0-9]{0,12}([A-Z0-9]{6,16})/i)||txt.match(/\b([A-Z]{6,12})\b/);if(rm&&rm[1])return rm[1];}}
    return'';
  }
  function getOid(){
    var idOrder=(location.search.match(/[?&]id_order=([0-9]+)/)||[])[1]||'';
    var idCart=(location.search.match(/[?&]id_cart=([0-9]+)/)||[])[1]||(location.search.match(/[?&]external_id=([0-9]+)_/)||[])[1]||''; /* PAYNOW_RETURN_v1 */
    var ref=getRef();
    if(idOrder)return ref?('PS-'+idOrder+'-'+ref):('PS-'+idOrder);
    if(idCart)return ref?('PScart-'+idCart+'-'+ref):('PScart-'+idCart);
    var p24=(location.search.match(/[?&]session_hash=([A-Za-z0-9]{8,64})/)||[])[1]||''; /* P24_RETURN_v1 */
    if(p24)return'P24-'+p24.slice(0,20);
    if(ref)return'PSref-'+ref;
    return'';
  }
  function getVal(){
    var sels=['#order-details .order-line.total .value','.order-confirmation-table .total .value','.cart-summary-line.cart-total .value','.cart-total .value','tr.total .total .value','.total .price'];
    for(var i=0;i<sels.length;i++){var el=document.querySelector(sels[i]);if(el){var v=ztAmount(el.textContent||'');if(v>0)return v;}}
    /* fallback: tekst body w okolicy "razem/suma/total" */
    var bt=(document.body&&document.body.textContent)||'';
    var m=bt.match(/(?:razem|suma|total|do zap[a\u0142]aty)[^\d]{0,30}([\d\s]{1,9}[,.]?\d{0,2})\s*(?:z[l\u0142]|pln)/i);
    if(m&&m[1])return ztAmount(m[1]);
    return 0;
  }
  function doTrack(){
    if(!ztMayTrack())return;
    var payStatus=document.querySelector('.paynow-return .order-data');
    if(payStatus&&/b[lł][aą]d|odrzucon|niepowodzen|failed|cancelled/i.test(payStatus.textContent||''))return;
    var oid=getOid();
    if(ztPurchaseDone(oid||url))return;
    var val=getVal();
    var gw=/przelewy24|paynow/i.test(location.pathname+location.search),cc=null,its=ztDlPurchaseItems(); /* CHECKOUT_CART_v1 */
    if(gw&&!(val>0)){cc=ztCoCart();if(cc)val=cc.a;}
    if(!its.length){var cc2=cc||ztCoCart();if(cc2&&cc2.i&&cc2.i.length)its=cc2.i;} /* CHECKOUT_ITEMS_v1: produkty z koszyka dla kazdego zakupu bez pozycji */
    try{ztLS().removeItem('zt_co_cart');}catch(e){}
    var label='PLN'+(val?' '+val.toFixed(2):'')+(oid&&oid.indexOf('P24-')!==0?' #'+oid:'');
    /* PAYNOW_RETURN_v1: status zamowienia ze strony Paynow (np. platnosc zaakceptowana / blad) do etykiety */
    try{var pr=document.querySelector('.paynow-return .order-data');if(pr){var ps=pr.querySelectorAll('p');var st=ps.length>1?(ps[1].textContent||'').split(':').slice(1).join(':').replace(/\s+/g,' ').trim():'';label+=' paynow'+(st?' '+st.slice(0,60):'');}}catch(e){}
    if(/przelewy24/i.test(location.pathname+location.search))label=label.replace(/( #|$)/,' p24$1'); /* P24_RETURN_v1: znacznik przed numerem (dedup po #numer na koncu) */
    if(cc)label=label.replace(/( #|$)/,' kasa$1'); /* CHECKOUT_CART_v1: kwota z koszyka w kasie */
    ztConversion('purchase',val>0?val.toFixed(2):'',label,its); /* WOO_ITEMS_v1 + CHECKOUT_CART_v1 */
  }
  /* total bywa renderowany async — krótkie opóźnienie */
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){setTimeout(doTrack,1200);});
  else setTimeout(doTrack,1200);
})();

/* -- 2c. Shoper: /{lang}/basket/done/{order_id} (SHOPER_TRACK_v1) --
   Kwota z Shop.shippingDone (dane zamowienia wpisane przez sklep w strone, nie kolejka dataLayer).
   revenue = suma zamowienia z dostawa, jak w Woo/Presta. Brak danych -> kilka prob co 1 s, potem wysylka bez kwoty. */
(function(){
  var pm=location.pathname.match(/\/basket\/done(?:\/([A-Za-z0-9_-]{1,40}))?\/?$/);
  if(!pm)return;
  var tries=0;
  function sd(){try{var s=window.Shop&&window.Shop.shippingDone;return s?(s.dataClient||s.data||null):null;}catch(e){return null;}}
  function getOid(){
    if(pm[1])return pm[1];
    var d=sd(),id=d&&d.id?String(d.id):'';
    if(id.indexOf('_')!==-1)id=id.split('_').pop();
    return /^[A-Za-z0-9-]{1,40}$/.test(id)?id:'';}
  /* SHOPER_ITEMS_v1: pozycje zamowienia z Shop.shippingDone (clientProducts bez prefiksu partnera, inaczej products).
     id zapisywany surowo - format Shopera (np. produkt_wariant) do potwierdzenia na prawdziwym zamowieniu */
  function items(){try{
    var s=window.Shop.shippingDone,ps=(s&&(s.clientProducts||s.products))||[],out=[];
    for(var i=0;i<ps.length&&out.length<50;i++){var p=ps[i]||{};
      out.push({id:String(p.id||p.product_id||'').slice(0,64),vid:String(p.stock_id||'').slice(0,64),name:ztCleanName(p.name),variant:ztCleanName(p.variant).slice(0,200),price:ztAmount(p.price),qty:ztShoperQty(p.quantity||p.qty)});}
    return out;}catch(e){return [];}}
  function doTrack(){
    if(!(window.Shop&&window.Shop.values))return;
    var d=sd(),val=d?ztAmount(d.revenue):0;
    if(!val&&tries<3){tries++;setTimeout(doTrack,1000);return;}
    var oid=getOid(),key=oid?'SH-'+oid:'';
    if(ztPurchaseDone(key||url))return;
    var cur=(window.Shop.values.currency||'PLN').toString().toUpperCase().slice(0,3);
    var label=cur+(val?' '+val.toFixed(2):'')+(key?' #'+key:'');
    ztConversion('purchase',val>0?val.toFixed(2):'',label,items());}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){setTimeout(doTrack,800);});
  else setTimeout(doTrack,800);
})();

/* ── 3. WooCommerce Gutenberg blocks: wc-blocks_thankyou ── */
document.addEventListener('wc-blocks_thankyou', function(e) {
  try {
    var d   = e.detail || {};
    var oid = String(d.order_id || d.orderId || '');
    var val = parseFloat(d.total) || 0;
    var cur = d.currency || 'PLN';
    if (ztPurchaseDone(oid || val)) return;
    var label = cur + (val ? ' ' + val.toFixed(2) : '') + (oid ? ' #' + oid : '');
    ztConversion('purchase', val > 0 ? val.toFixed(2) : '', label, ztWooItems()); /* WOO_ITEMS_v1 */
  } catch(err) {}
});


/* Kolejka window._ztq: wywołania sprzed załadowania skryptu (tag async). Stub z tagu instalacyjnego
   zamienia zebraTrackConsent/Purchase/AddToCart na _ztq.push([polecenie, argument]); tu wykonujemy je
   w kolejności wpisów, a późniejsze push() od razu. */
var ZT_QUEUE_COMMANDS={consent:'zebraTrackConsent',purchase:'zebraTrackPurchase',addtocart:'zebraTrackAddToCart',add_to_cart:'zebraTrackAddToCart'};
function ztRunQueued(a){try{var f=a&&ZT_QUEUE_COMMANDS[a[0]];if(f)window[f](a[1]);}catch(e){}}
try{var _ztq=window._ztq;if(_ztq&&_ztq.length){for(var _qi=0;_qi<_ztq.length;_qi++)ztRunQueued(_ztq[_qi]);}
  window._ztq={push:function(a){ztRunQueued(a);return 0;}};}catch(e){}

// Synchronizacja zgody także z CMP/GTM bez dedykowanego eventu.
ztRefreshConsent();
setInterval(ztRefreshConsent, 700);
})();
