const mobileMenu = document.querySelector('.mobile-nav');

if (mobileMenu) {
  mobileMenu.addEventListener('click', (event) => {
    if (event.target instanceof Element && event.target.closest('a')) {
      mobileMenu.open = false;
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && mobileMenu.open) {
      mobileMenu.open = false;
      mobileMenu.querySelector('summary').focus();
    }
  });

  document.addEventListener('pointerdown', (event) => {
    if (mobileMenu.open && event.target instanceof Node && !mobileMenu.contains(event.target)) {
      mobileMenu.open = false;
    }
  });
}
