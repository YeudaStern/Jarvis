// Photorealistic 3D Studio Avatars Registry

window.MARVEL_AVATARS = {
  jarvis: {
    name: "Jarvis",
    badge: "3D Armor",
    img: "/static/avatars/jarvis.jpg",
  },
  stark: {
    name: "טוני סטארק",
    badge: "Inventor 3D",
    img: "/static/avatars/stark.jpg",
  },
  panther: {
    name: "הפנתר השחור",
    badge: "Vibranium 3D",
    img: "/static/avatars/panther.jpg",
  },
  thor: {
    name: "תור",
    badge: "Thunder 3D",
    img: "/static/avatars/thor.jpg",
  },
};

window.getAvatarInfo = function (heroId) {
  return window.MARVEL_AVATARS[heroId] || window.MARVEL_AVATARS.jarvis;
};
