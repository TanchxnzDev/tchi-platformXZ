// app.js — JS ของหน้าเว็บ (ไม่ใช้ library อื่นนอกจาก Bootstrap)

// เลื่อนหน้าจอถึงองค์ประกอบ .tchi-reveal แล้วค่อยๆ แสดง
document.addEventListener("DOMContentLoaded", () => {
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
    }, { threshold: 0.15 });

    items.forEach((el) => observer.observe(el));
});
