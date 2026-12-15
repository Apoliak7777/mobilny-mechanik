/* Mobilný mechanik – objednávka výjazdu.
   Formulár nič neposiela na server: poskladá správu a otvorí ju vo WhatsAppe, v SMS alebo v e-maile,
   odoslanie potvrdí návštevník sám. Nič sa neukladá (žiadne cookies ani úložisko prehliadača). */
/* Stav „teraz pracujem“ podľa pracovného času z údajov webu (slovenský čas, počíta sa len v prehliadači). */
(function () {
  'use strict';
  var stav = document.getElementById('teraz');
  if (!stav || !window.Intl) return;
  try {
    var dni = (stav.getAttribute('data-dni') || '').split(',');
    var od = stav.getAttribute('data-od') || '';
    var po = stav.getAttribute('data-do') || '';
    var casti = {};
    new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Bratislava', weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(new Date()).forEach(function (c) { casti[c.type] = c.value; });
    var den = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(casti.weekday) + 1;
    var cas = casti.hour + ':' + casti.minute;
    var otvorene = dni.indexOf(String(den)) >= 0 && cas >= od && cas < po;
    stav.textContent = otvorene
      ? 'Teraz pracujem – zavolajte, cenu poviem hneď.'
      : 'Teraz je mimo pracovného času – v noci a cez víkend prídem po dohode.';
    stav.className = 'teraz ' + (otvorene ? 'teraz-ano' : 'teraz-nie');
    stav.hidden = false;
  } catch (e) { /* bez stavu, web funguje ďalej */ }
})();

(function () {
  'use strict';

  var form = document.getElementById('formular');
  if (!form) return;

  var hotovo = document.getElementById('hotovo');
  var znova = document.getElementById('hotovo-znova');
  var upravit = document.getElementById('hotovo-upravit');
  var polohaTlacidlo = document.getElementById('f-poloha');
  var polohaStav = document.getElementById('f-poloha-stav');
  var kanalChyba = document.getElementById('f-kanal-chyba');
  var ciel = { tel: form.getAttribute('data-tel') || '', wa: form.getAttribute('data-wa') || '', email: form.getAttribute('data-email') || '' };
  var poloha = null;
  var posledneTlacidlo = null;

  function pole(meno) { return form.elements[meno]; }
  function hodnota(meno) {
    var p = pole(meno);
    if (!p) return '';
    if (p.length !== undefined && !p.tagName) {
      for (var i = 0; i < p.length; i++) if (p[i].checked) return p[i].value;
      return '';
    }
    return String(p.value || '').trim();
  }

  function nastavChybu(meno, text) {
    var vstup = pole(meno);
    var hlaska = document.getElementById('f-' + meno + '-chyba');
    if (!vstup || !hlaska) return;
    if (text) {
      hlaska.textContent = text;
      hlaska.hidden = false;
      vstup.setAttribute('aria-invalid', 'true');
    } else {
      hlaska.textContent = '';
      hlaska.hidden = true;
      vstup.removeAttribute('aria-invalid');
    }
  }

  function over() {
    var adresaChyba = !hodnota('adresa') && !poloha ? 'Napíšte, kde je auto, aby som vedel, kam prísť. Alebo pridajte polohu z telefónu.' : '';
    var cislice = hodnota('telefon').replace(/\D/g, '');
    var telefonChyba = cislice.length < 9 ? 'Napíšte telefón, aby som vám mohol zavolať späť.' : '';
    nastavChybu('adresa', adresaChyba);
    nastavChybu('telefon', telefonChyba);
    if (adresaChyba) { pole('adresa').focus(); return false; }
    if (telefonChyba) { pole('telefon').focus(); return false; }
    return true;
  }

  function sprava() {
    var riadky = [
      'Dobrý deň, potrebujem výjazd mobilného mechanika.',
      'Problém: ' + hodnota('problem'),
      hodnota('adresa') ? 'Adresa: ' + hodnota('adresa') : '',
      poloha ? 'Poloha auta: https://www.google.com/maps?q=' + poloha.lat + ',' + poloha.lon : '',
      hodnota('auto') ? 'Auto: ' + hodnota('auto') : '',
      hodnota('meno') ? 'Meno: ' + hodnota('meno') : '',
      'Telefón: ' + hodnota('telefon'),
      hodnota('poznamka') ? 'Poznámka: ' + hodnota('poznamka') : ''
    ];
    return riadky.filter(Boolean).join('\n');
  }

  function adresa(kanal, text) {
    if (kanal === 'whatsapp' && ciel.wa) return 'https://wa.me/' + ciel.wa + '?text=' + encodeURIComponent(text);
    if (kanal === 'email' && ciel.email) return 'mailto:' + ciel.email + '?subject=' + encodeURIComponent('Objednávka výjazdu') + '&body=' + encodeURIComponent(text);
    if (kanal === 'sms' && ciel.tel) return 'sms:' + ciel.tel + '?&body=' + encodeURIComponent(text);
    return '';
  }

  form.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('button[type=submit]') : null;
    if (t) posledneTlacidlo = t;
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    kanalChyba.hidden = true;
    if (!over()) return;
    var tlacidlo = e.submitter || posledneTlacidlo || form.querySelector('button[type=submit]');
    var kanal = tlacidlo ? tlacidlo.value : 'sms';
    var url = adresa(kanal, sprava());
    if (!url) {
      kanalChyba.textContent = 'Objednávku sa teraz nedá pripraviť, chýba kontakt. Zavolajte, prosím.';
      kanalChyba.hidden = false;
      return;
    }
    znova.href = url;
    if (kanal === 'whatsapp') {
      znova.target = '_blank';
      znova.rel = 'noopener';
      window.open(url, '_blank', 'noopener');
    } else {
      znova.removeAttribute('target');
      window.location.href = url;
    }
    form.hidden = true;
    hotovo.hidden = false;
    hotovo.focus();
  });

  upravit.addEventListener('click', function () {
    hotovo.hidden = true;
    form.hidden = false;
    var vybrane = form.querySelector('input[name=problem]:checked');
    if (vybrane) vybrane.focus();
  });

  // Dlaždice služieb: klik vyberie problém vo formulári (odkaz potom posunie stránku na objednávku).
  document.querySelectorAll('[data-volba]').forEach(function (odkaz) {
    odkaz.addEventListener('click', function () {
      var volba = form.querySelector('input[name=problem][value="' + odkaz.getAttribute('data-volba') + '"]');
      if (volba) volba.checked = true;
      if (!hotovo.hidden) { hotovo.hidden = true; form.hidden = false; }
    });
  });

  ['adresa', 'telefon'].forEach(function (meno) {
    pole(meno).addEventListener('input', function () {
      if (pole(meno).getAttribute('aria-invalid')) nastavChybu(meno, '');
    });
  });

  if (!('geolocation' in navigator) || window.isSecureContext === false) {
    polohaTlacidlo.hidden = true;
  } else {
    polohaTlacidlo.addEventListener('click', function () {
      polohaStav.textContent = 'Zisťujem polohu…';
      polohaTlacidlo.disabled = true;
      navigator.geolocation.getCurrentPosition(function (p) {
        poloha = { lat: p.coords.latitude.toFixed(5), lon: p.coords.longitude.toFixed(5) };
        var presnost = Math.round(p.coords.accuracy);
        polohaStav.textContent = 'Poloha je pridaná' + (presnost ? ' (presnosť asi ' + presnost + ' m)' : '') + ' a pošle sa v správe ako odkaz na mapu.';
        polohaTlacidlo.querySelector('span').textContent = 'Zistiť polohu znova';
        polohaTlacidlo.disabled = false;
        nastavChybu('adresa', '');
      }, function (chyba) {
        polohaStav.textContent = chyba && chyba.code === 1
          ? 'Prístup k polohe ste nepovolili. Napíšte, prosím, adresu.'
          : 'Polohu sa nepodarilo zistiť. Napíšte, prosím, adresu.';
        polohaTlacidlo.disabled = false;
      }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 });
    });
  }
})();
