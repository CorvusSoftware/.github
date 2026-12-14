// Amélioration progressive des menus en <details data-menu> : ils restent utilisables sans script.
// Le script ferme un menu après un choix, avec Échap, au clic extérieur, et n'en laisse qu'un ouvert.
const menus = [...document.querySelectorAll('details[data-menu]')];

const close = (menu, refocus = false) => {
  if (!menu.open) return;
  menu.open = false;
  if (refocus) menu.querySelector('summary').focus();
};

for (const menu of menus) {
  menu.addEventListener('click', (event) => {
    if (event.target instanceof Element && event.target.closest('a')) close(menu);
  });
  menu.addEventListener('toggle', () => {
    if (menu.open) menus.filter((other) => other !== menu).forEach((other) => close(other));
  });
}

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  const open = menus.find((menu) => menu.open);
  if (open) close(open, true);
});

document.addEventListener('pointerdown', (event) => {
  for (const menu of menus) {
    if (menu.open && event.target instanceof Node && !menu.contains(event.target)) close(menu);
  }
});
