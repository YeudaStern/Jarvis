// Movie-Accurate Articulated Iron Man Mark 85 Helmet + Mini Gauntlet + 6 Marvel Hero Avatars

window.MARVEL_AVATARS = {
  stark: {
    name: "טוני סטארק",
    badge: "Iron Man",
    svg: `
      <g class="hero-face">
        <!-- Skin -->
        <ellipse cx="60" cy="68" rx="23" ry="26" fill="#f1c29b"/>
        <!-- Slick Dark Hair -->
        <path d="M37 60C36 42 46 34 60 34C74 34 84 42 83 60C79 49 71 45 60 46C49 45 41 49 37 60Z" fill="#1c1917"/>
        <!-- Thinking Eyebrows (one raised!) -->
        <path d="M44 59Q50 56 55 59" stroke="#1c1917" stroke-width="2.4" stroke-linecap="round" fill="none"/>
        <path d="M65 57Q71 53 77 57" stroke="#1c1917" stroke-width="2.4" stroke-linecap="round" fill="none"/>
        <!-- Animated Thinking Eyes -->
        <ellipse cx="49.5" cy="64" rx="4.5" ry="3.2" fill="#fff"/>
        <ellipse cx="70.5" cy="64" rx="4.5" ry="3.2" fill="#fff"/>
        <circle class="think-pupil" cx="50.5" cy="63.5" r="2.1" fill="#3b2214"/>
        <circle class="think-pupil" cx="71.5" cy="63.5" r="2.1" fill="#3b2214"/>
        <!-- Iconic Tony Goatee -->
        <path d="M47 77Q60 74 73 77L71 81Q60 79 49 81Z" fill="#1c1917"/>
        <path d="M51 82Q60 93 69 82L66 89Q60 94 54 89Z" fill="#1c1917"/>
        <path d="M54 80Q60 83 66 80" stroke="#9a5b3c" stroke-width="1.8" stroke-linecap="round" fill="none"/>
      </g>
    `,
  },
  spiderman: {
    name: "ספיידרמן",
    badge: "Peter Parker",
    svg: `
      <g class="hero-face">
        <ellipse cx="60" cy="68" rx="23" ry="26" fill="#dc2626"/>
        <!-- Webbing Lines -->
        <path d="M60 42V94M37 68H83M43 50L77 86M77 50L43 86" stroke="#111827" stroke-width="1.1" opacity="0.45"/>
        <ellipse cx="60" cy="68" rx="14" ry="16" stroke="#111827" stroke-width="1" fill="none" opacity="0.4"/>
        <!-- Expressive Squinting Thinking Lenses -->
        <path d="M40 60L56 64L53 72L42 69Z" fill="#f8fafc" stroke="#0f172a" stroke-width="2.8" stroke-linejoin="round"/>
        <path class="think-pupil" d="M80 58L64 63L67 71L78 68Z" fill="#f8fafc" stroke="#0f172a" stroke-width="2.8" stroke-linejoin="round"/>
      </g>
    `,
  },
  thor: {
    name: "תור",
    badge: "God of Thunder",
    svg: `
      <g class="hero-face">
        <ellipse cx="60" cy="68" rx="23" ry="26" fill="#f3c6a5"/>
        <!-- Golden Hair -->
        <path d="M35 66C34 40 46 33 60 33C74 33 86 40 85 66C81 51 73 46 60 47C47 46 39 51 35 66Z" fill="#eab308"/>
        <!-- Golden Beard -->
        <path d="M39 74C41 90 50 96 60 96C70 96 79 90 81 74C74 82 68 85 60 85C52 85 46 82 39 74Z" fill="#ca8a04"/>
        <!-- Glowing Lightning Thinking Eyes -->
        <ellipse cx="50" cy="63" rx="4.5" ry="3.2" fill="#e0f2fe"/>
        <ellipse cx="70" cy="63" rx="4.5" ry="3.2" fill="#e0f2fe"/>
        <circle class="think-pupil" cx="50" cy="63" r="2.2" fill="#38bdf8"/>
        <circle class="think-pupil" cx="70" cy="63" r="2.2" fill="#38bdf8"/>
        <path d="M44 57L55 59M76 56L65 59" stroke="#a16207" stroke-width="2.4" stroke-linecap="round"/>
      </g>
    `,
  },
  strange: {
    name: "דוקטור סטריינג'",
    badge: "Sorcerer",
    svg: `
      <g class="hero-face">
        <!-- Mystical Orange Mandala Glow -->
        <circle cx="60" cy="67" r="26" stroke="#f59e0b" stroke-width="1.4" stroke-dasharray="4 3" fill="none" opacity="0.7"/>
        <ellipse cx="60" cy="68" rx="22" ry="25" fill="#eec09e"/>
        <!-- Dark Hair with Silver Temples -->
        <path d="M37 61C37 42 46 35 60 35C74 35 83 42 83 61C78 49 70 46 60 47C50 46 42 49 37 61Z" fill="#1f2937"/>
        <path d="M38 56L42 62M82 56L78 62" stroke="#cbd5e1" stroke-width="3" stroke-linecap="round"/>
        <!-- Thinking Eyes -->
        <ellipse cx="50" cy="64" rx="4.2" ry="3" fill="#fff"/>
        <ellipse cx="70" cy="64" rx="4.2" ry="3" fill="#fff"/>
        <circle class="think-pupil" cx="50.5" cy="63.5" r="2" fill="#0f766e"/>
        <circle class="think-pupil" cx="70.5" cy="63.5" r="2" fill="#0f766e"/>
        <path d="M44 58Q50 56 55 58M65 56Q71 53 76 57" stroke="#1f2937" stroke-width="2.2" stroke-linecap="round" fill="none"/>
        <!-- Classic Goatee -->
        <path d="M48 77Q60 75 72 77L69 89Q60 94 51 89Z" fill="#1f2937"/>
      </g>
    `,
  },
  cap: {
    name: "קפטן אמריקה",
    badge: "First Avenger",
    svg: `
      <g class="hero-face">
        <ellipse cx="60" cy="68" rx="23" ry="26" fill="#f1c29b"/>
        <!-- Blue Cowl -->
        <path d="M37 68C37 42 46 34 60 34C74 34 83 42 83 68H76V59H44V68H37Z" fill="#1d4ed8"/>
        <text x="60" y="51" text-anchor="middle" fill="#fff" font-size="13" font-weight="900" font-family="sans-serif">A</text>
        <!-- Determined Thinking Eyes -->
        <ellipse cx="50" cy="64" rx="4.2" ry="3" fill="#fff"/>
        <ellipse cx="70" cy="64" rx="4.2" ry="3" fill="#fff"/>
        <circle class="think-pupil" cx="50" cy="63.5" r="2" fill="#2563eb"/>
        <circle class="think-pupil" cx="70" cy="63.5" r="2" fill="#2563eb"/>
        <path d="M52 81Q60 83 68 81" stroke="#9a5b3c" stroke-width="2" stroke-linecap="round" fill="none"/>
      </g>
    `,
  },
  panther: {
    name: "הפנתר השחור",
    badge: "Vibranium",
    svg: `
      <g class="hero-face">
        <!-- Panther Ears -->
        <path d="M41 46L44 33L52 42Z" fill="#111827" stroke="#a855f7" stroke-width="1.2"/>
        <path d="M79 46L76 33L68 42Z" fill="#111827" stroke="#a855f7" stroke-width="1.2"/>
        <ellipse cx="60" cy="68" rx="23" ry="26" fill="#111827" stroke="#a855f7" stroke-opacity="0.55" stroke-width="1.4"/>
        <!-- Vibranium Kinetic Lines -->
        <path d="M60 44V58M44 54L54 60M76 54L66 60M44 80L60 86L76 80" stroke="#c084fc" stroke-width="1.4" opacity="0.8" fill="none"/>
        <!-- Glowing White/Purple Thinking Eyes -->
        <path class="think-pupil" d="M42 62L55 65L53 69L44 67Z" fill="#e9d5ff"/>
        <path class="think-pupil" d="M78 62L65 65L67 69L76 67Z" fill="#e9d5ff"/>
      </g>
    `,
  },
};

window.renderAnimatedHelmet = function (heroId = "stark") {
  const hero = window.MARVEL_AVATARS[heroId] || window.MARVEL_AVATARS.stark;
  return `
    <svg class="im-helmet-svg" viewBox="0 0 120 132" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="imRed" x1="18" y1="6" x2="102" y2="126" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#ff3b3b"/>
          <stop offset="30%" stop-color="#d91e18"/>
          <stop offset="72%" stop-color="#8b1010"/>
          <stop offset="100%" stop-color="#3d0606"/>
        </linearGradient>
        <linearGradient id="imGold" x1="28" y1="22" x2="92" y2="116" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#fff3b0"/>
          <stop offset="25%" stop-color="#facc15"/>
          <stop offset="58%" stop-color="#d97706"/>
          <stop offset="90%" stop-color="#92400e"/>
        </linearGradient>
        <linearGradient id="imEye" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#f0f9ff"/>
          <stop offset="50%" stop-color="#38bdf8"/>
          <stop offset="100%" stop-color="#f0f9ff"/>
        </linearGradient>
      </defs>

      <!-- Back Shell & Ear Pods (Pure Silhouette, No Square Frame!) -->
      <path d="M18 48L11 58L13 78L21 86L23 50Z" fill="#8b1010"/>
      <path d="M102 48L109 58L107 78L99 86L97 50Z" fill="#8b1010"/>
      <path class="im-armor-shell" d="M60 5C36 5 20 22 19 47L23 87L39 113L52 124L60 127L68 124L81 113L97 87L101 47C100 22 84 5 60 5Z" fill="url(#imRed)" stroke="#fca5a5" stroke-opacity="0.45" stroke-width="1.3"/>

      <!-- Inner Helmet Cavity & Hero Avatar (Revealed When Faceplate Opens!) -->
      <path d="M31 35L47 35L51 41H69L73 35L89 35L92 66L83 91L71 105H49L37 91L28 66L31 35Z" fill="#0b1020"/>
      <g class="im-hero-inside">${hero.svg}</g>

      <!-- Articulated Gold Faceplate (Flips Up Smoothly When Thinking!) -->
      <g class="im-faceplate">
        <path d="M32 34L47 34L51 41H69L73 34L88 34L92 65L83 91L71 105H49L37 91L28 65L32 34Z" fill="url(#imGold)" stroke="#fef08a" stroke-opacity="0.6" stroke-width="1.3"/>
        <path d="M28 65L44 76L48 92H72L76 76L92 65" stroke="#451a03" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity="0.75"/>
        <path d="M49 93H71" stroke="#290f02" stroke-width="3" stroke-linecap="round"/>
        <path d="M34 54L54 57.5L52 65L36 62L34 54Z" fill="#070b14"/>
        <path d="M86 54L66 57.5L68 65L84 62L86 54Z" fill="#070b14"/>
        <path class="im-eye-glow" d="M36 55.8L52.5 58.6L51.1 63.4L37.4 60.8L36 55.8Z" fill="url(#imEye)"/>
        <path class="im-eye-glow" d="M84 55.8L67.5 58.6L68.9 63.4L82.6 60.8L84 55.8Z" fill="url(#imEye)"/>
      </g>

      <!-- Forehead Ridge & Chin Guard -->
      <path d="M47 8.5L50.5 34H69.5L73 8.5C69 6.5 64.6 5.5 60 5.5C55.4 5.5 51 6.5 47 8.5Z" fill="#7f1d1d"/>
      <path d="M47 103H73L69 116L60 120L51 116L47 103Z" fill="url(#imRed)"/>

      <!-- Mini Iron Man Gauntlet Hand (Glides Up to Open/Close the Visor!) -->
      <g class="im-gauntlet">
        <rect x="86" y="76" width="18" height="22" rx="6" fill="url(#imRed)" stroke="#facc15" stroke-width="1.4"/>
        <rect x="89" y="68" width="4" height="10" rx="2" fill="#facc15"/>
        <rect x="94" y="66" width="4" height="12" rx="2" fill="#facc15"/>
        <rect x="99" y="69" width="4" height="10" rx="2" fill="#facc15"/>
        <circle cx="95" cy="87" r="3.2" fill="#38bdf8"/>
      </g>
    </svg>
  `;
};
