// Photorealistic 3D Studio Avatars Registry with matched themes & thinking aura colors

window.MARVEL_AVATARS = {
  jarvis: {
    name: "Jarvis",
    badge: "3D Armor",
    img: "/static/avatars/jarvis.jpg",
    accent: "ironman",
    aura1: "#ef4444",
    aura2: "#f59e0b",
  },
  hulk: {
    name: "הענק הירוק",
    badge: "Gamma 3D",
    img: "/static/avatars/hulk.jpg",
    accent: "gamma",
    aura1: "#22c55e",
    aura2: "#10b981",
  },
  panther: {
    name: "הפנתר השחור",
    badge: "Vibranium 3D",
    img: "/static/avatars/panther.jpg",
    accent: "cyber",
    aura1: "#a855f7",
    aura2: "#ec4899",
  },
  thor: {
    name: "תור",
    badge: "Thunder 3D",
    img: "/static/avatars/thor.jpg",
    accent: "jarvis",
    aura1: "#38bdf8",
    aura2: "#6366f1",
  },
  spiderman: {
    name: "ספיידרמן",
    badge: "Spider Tech 3D",
    img: "/static/avatars/spiderman.jpg",
    accent: "spider",
    aura1: "#ef4444",
    aura2: "#2563eb",
  },
  strange: {
    name: "דוקטור סטריינג'",
    badge: "Mystic 3D",
    img: "/static/avatars/strange.jpg",
    accent: "mystic",
    aura1: "#f59e0b",
    aura2: "#eab308",
  },
  captain: {
    name: "קפטן אמריקה",
    badge: "Shield 3D",
    img: "/static/avatars/captain.jpg",
    accent: "captain",
    aura1: "#3b82f6",
    aura2: "#e2e8f0",
  },
};

window.getAvatarInfo = function (heroId) {
  if (heroId === "stark") return window.MARVEL_AVATARS.hulk;
  return window.MARVEL_AVATARS[heroId] || window.MARVEL_AVATARS.jarvis;
};
