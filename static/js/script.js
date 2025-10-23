// =====================
// DOCTOR IMAGE SLIDESHOW
// =====================
const doctorImages = [
  "/static/img/doctor1.png",
  "/static/img/doctor2.png",
  "/static/img/doctor3.png",
  "/static/img/doctor4.png",
  "/static/img/doctor5.png"
];

let current = 0;
const imgEl = document.getElementById("doctorImage");

function changeDoctorImage() {
  if (!imgEl) return;
  imgEl.classList.add("fade");
  setTimeout(() => {
    current = (current + 1) % doctorImages.length;
    imgEl.src = doctorImages[current];
    imgEl.classList.remove("fade");
  }, 1000);
}

setInterval(changeDoctorImage, 5000);

// =====================
// DOM READY
// =====================
document.addEventListener("DOMContentLoaded", () => {
  // ===== LOGIN MODAL =====
  const modal = document.getElementById("loginModal");
  const closeBtn = modal ? modal.querySelector(".close") : null;
  const btnFind = document.getElementById("btnFindClinics");
  const btnBook = document.getElementById("btnBookAppt");
  const bookNowButtons = document.querySelectorAll(".openModal");

  // Modal buttons inside
  const userBtn = modal ? modal.querySelector("a.btn-green") : null;
  const clinicBtn = modal ? modal.querySelector("a.btn-outline") : null;

  function openModal(type) {
    if (!modal) return;
    modal.style.display = "flex";
    modal.classList.add("show");

    if (type === "user") {
      if (userBtn) userBtn.style.display = "inline-block";
      if (clinicBtn) clinicBtn.style.display = "none";
    } else {
      if (userBtn) userBtn.style.display = "inline-block";
      if (clinicBtn) clinicBtn.style.display = "inline-block";
    }
  }

  function closeModal() {
    if (!modal) return;
    modal.classList.remove("show");
    setTimeout(() => (modal.style.display = "none"), 200);
  }

  if (btnFind) btnFind.addEventListener("click", e => { e.preventDefault(); openModal("user"); });
  if (btnBook) btnBook.addEventListener("click", e => { e.preventDefault(); openModal("user"); });
  bookNowButtons.forEach(btn => btn.addEventListener("click", e => { e.preventDefault(); openModal("user"); }));

  if (closeBtn) closeBtn.addEventListener("click", closeModal);
  window.addEventListener("click", e => { if (e.target === modal) closeModal(); });

  // ===== HAMBURGER MENU =====
  const menuToggle = document.getElementById("menuToggle");
  const navMenu = document.getElementById("navMenu");
  if (menuToggle && navMenu) {
    menuToggle.addEventListener("click", () => {
      navMenu.classList.toggle("show");
      menuToggle.querySelector("i").classList.toggle("bx-x");
    });
  }

});
document.querySelectorAll('.carousel-wrapper').forEach(wrapper => {
  const container = wrapper.querySelector('.carousel-container');
  const btnLeft = wrapper.querySelector('.carousel-btn.left');
  const btnRight = wrapper.querySelector('.carousel-btn.right');

  // Arrow click scroll
  btnLeft.addEventListener('click', () => {
    container.scrollBy({ left: -300, behavior: 'smooth' });
  });
  btnRight.addEventListener('click', () => {
    container.scrollBy({ left: 300, behavior: 'smooth' });
  });

  // Drag/swipe support for desktop
  let isDown = false;
  let startX;
  let scrollLeft;

  container.addEventListener('mousedown', (e) => {
    isDown = true;
    container.classList.add('dragging');
    startX = e.pageX - container.offsetLeft;
    scrollLeft = container.scrollLeft;
  });
  container.addEventListener('mouseleave', () => {
    isDown = false;
    container.classList.remove('dragging');
  });
  container.addEventListener('mouseup', () => {
    isDown = false;
    container.classList.remove('dragging');
  });
  container.addEventListener('mousemove', (e) => {
    if (!isDown) return;
    e.preventDefault();
    const x = e.pageX - container.offsetLeft;
    const walk = (x - startX) * 2; // scroll-fast
    container.scrollLeft = scrollLeft - walk;
  });
});
