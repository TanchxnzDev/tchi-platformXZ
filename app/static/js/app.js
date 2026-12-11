// app.js — JS ของหน้าเว็บ (ไม่ใช้ library อื่นนอกจาก Bootstrap)

document.addEventListener("DOMContentLoaded", () => {
    revealOnScroll();
    navbarShadowOnScroll();
    closeMobileMenuOnClick();
});

// เลื่อนหน้าจอถึงองค์ประกอบ .tchi-reveal แล้วค่อยๆ แสดง
function revealOnScroll() {
    const items = document.querySelectorAll(".tchi-reveal");

    // เบราว์เซอร์เก่าที่ไม่รองรับ → แสดงทันที
    if (!("IntersectionObserver" in window)) {
        items.forEach((el) => el.classList.add("is-visible"));
        return;
    }

    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("is-visible");
                observer.unobserve(entry.target); // แสดงครั้งเดียวพอ
            }
        });
    }, { threshold: 0.12 });

    items.forEach((el) => observer.observe(el));
}

// เลื่อนลงแล้ว navbar มีเส้นเงาบางๆ
function navbarShadowOnScroll() {
    const nav = document.querySelector(".tchi-navbar");
    if (!nav) return;
    const update = () => nav.classList.toggle("is-scrolled", window.scrollY > 8);
    update();
    window.addEventListener("scroll", update, { passive: true });
}

// มือถือ: กดเมนูแล้วปิดเมนูอัตโนมัติ
function closeMobileMenuOnClick() {
    const menu = document.getElementById("mainNav");
    if (!menu || !window.bootstrap) return;
    menu.querySelectorAll(".nav-link").forEach((link) => {
        link.addEventListener("click", () => {
            const collapse = bootstrap.Collapse.getInstance(menu);
            if (collapse) collapse.hide();
        });
    });
}
