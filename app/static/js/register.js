// register.js — ฟอร์มลงทะเบียนใน LINE (LIFF)
// ลำดับ: เชื่อม LINE → ถาม server ว่าลงทะเบียนหรือยัง → กรอก 3 ขั้น → ส่งพร้อม ID token

document.addEventListener("DOMContentLoaded", () => {
    const root = document.getElementById("register");
    const form = document.getElementById("register-form");
    if (!form) return;

    const steps = [...form.querySelectorAll("fieldset[data-step]")];
    const backButton = document.getElementById("back-button");
    const nextButton = document.getElementById("next-button");
    const closeButton = document.getElementById("close-button");
    const formError = document.getElementById("form-error");
    const birthInputs = ["birth_day", "birth_month", "birth_year"].map((id) => document.getElementById(id));
    let current = 0;
    let sending = false;

    closeButton.addEventListener("click", () => liff.closeWindow());
    backButton.addEventListener("click", () => showStep(current - 1));
    form.addEventListener("submit", onSubmit);
    form.addEventListener("input", (e) => clearError(fieldOf(e.target)));
    start();

    async function start() {
        try {
            if (!window.liff) throw new Error("โหลด LIFF SDK ไม่ได้");
            await liff.init({ liffId: root.dataset.liffId });
            if (!liff.isLoggedIn()) {
                liff.login({ redirectUri: location.href }); // เปิดนอก LINE → ไปหน้า login ของ LINE
                return;
            }
            const { ok, status, data } = await post("/register/status", {});
            if (status === 401) return sessionExpired();
            if (!ok) return showMessage("เกิดข้อผิดพลาด", detailOf(data));
            if (data.registered) return showDone("ท่านลงทะเบียนแล้ว", "หากต้องการแก้ไขข้อมูล กรุณาแจ้งเจ้าหน้าที่คลินิกค่ะ");
            showView("register-form");
            showStep(0);
        } catch (err) {
            console.error("LIFF:", err.message);
            showMessage("เชื่อมต่อไม่สำเร็จ", "กรุณาปิดหน้านี้ แล้วเปิดใหม่จากปุ่มใน LINE ค่ะ");
        }
    }

    async function onSubmit(e) {
        e.preventDefault();
        if (sending || !checkStep()) return;
        if (current < steps.length - 1) return showStep(current + 1);

        sending = true;
        nextButton.disabled = backButton.disabled = true;
        nextButton.textContent = "กำลังบันทึก…";
        formError.hidden = true;
        try {
            const { ok, status, data } = await post("/register/submit", { form: collect() });
            if (ok && data.status === "already_registered") showDone("ท่านลงทะเบียนแล้ว", "ไม่ต้องลงทะเบียนซ้ำค่ะ");
            else if (ok) showDone("ลงทะเบียนเรียบร้อยแล้ว", "ขอบคุณค่ะ ทีมคลินิกได้รับข้อมูลของท่านแล้ว");
            else if (status === 401) sessionExpired();
            else if (status === 422 && data.errors) showServerErrors(data.errors);
            else showFormError(detailOf(data));
        } catch {
            showFormError("ส่งข้อมูลไม่สำเร็จ กรุณาตรวจสอบอินเทอร์เน็ตแล้วลองใหม่ค่ะ");
        } finally {
            sending = false;
            nextButton.disabled = backButton.disabled = false;
            updateNextLabel();
        }
    }

    async function post(url, body) {
        const res = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id_token: liff.getIDToken() || "-", ...body }),
        });
        return { ok: res.ok, status: res.status, data: await res.json().catch(() => ({})) };
    }

    // ID token มีอายุประมาณ 1 ชั่วโมง และ LIFF จำของเก่าไว้
    function sessionExpired() {
        if (liff.isInClient()) {
            showMessage("หมดเวลาการเชื่อมต่อ", "กรุณาปิดหน้านี้ แล้วเปิดใหม่จากปุ่มใน LINE ค่ะ");
            closeButton.hidden = false;
        } else {
            liff.logout();
            showMessage("หมดเวลาการเชื่อมต่อ", "กรุณาโหลดหน้านี้ใหม่เพื่อเข้าสู่ระบบ LINE อีกครั้งค่ะ");
        }
    }

    // ---------------------------------------------------------------- ข้อมูลในฟอร์ม

    function collect() {
        const data = Object.fromEntries(new FormData(form));
        const [day, month, year] = birthInputs.map((el) => el.value.padStart(2, "0"));
        data.birth_date = `${year}-${month}-${day}`;
        data.consent = document.getElementById("consent").checked;
        return data;
    }

    function checkStep() {
        const invalid = new Map();
        steps[current].querySelectorAll("input, select, textarea").forEach((el) => {
            const message = errorMessage(el);
            if (message && !invalid.has(fieldOf(el))) invalid.set(fieldOf(el), message);
        });
        if (current === 0 && !invalid.has("birth_date") && !isRealDate()) invalid.set("birth_date", "ไม่มีวันที่นี้ในปฏิทิน");
        invalid.forEach((message, field) => setError(field, message));
        focusField([...invalid.keys()][0]);
        return invalid.size === 0;
    }

    function errorMessage(el) {
        if (el.name === "citizen_id" && el.value.trim() && !isCitizenId(el.value)) {
            return "เลขบัตรประชาชนไม่ถูกต้อง กรุณาตรวจสอบอีกครั้ง";
        }
        if (el.type === "checkbox" && el.required && !el.checked) return "กรุณากดยอมรับก่อนลงทะเบียน";
        if (el.required && !el.value.trim()) return "กรุณากรอกข้อมูลช่องนี้";
        if (!el.validity.valid) return el.validity.valueMissing ? "กรุณาเลือก" : "กรุณาตรวจสอบข้อมูลช่องนี้";
        return "";
    }

    function isRealDate() {
        const [d, m, y] = birthInputs.map((el) => Number(el.value));
        return new Date(y, m - 1, d).getDate() === d;
    }

    // หลักที่ 13 เป็นเลขตรวจสอบ (server ตรวจซ้ำเสมอ — app/core/pii.py)
    function isCitizenId(value) {
        const id = value.replace(/[\s-]/g, "");
        if (!/^[1-9]\d{12}$/.test(id)) return false;
        const total = [...id.slice(0, 12)].reduce((sum, d, i) => sum + Number(d) * (13 - i), 0);
        return (11 - (total % 11)) % 10 === Number(id[12]);
    }

    // ---------------------------------------------------------------- การแสดงผล

    function fieldOf(el) {
        return el.id.startsWith("birth_") ? "birth_date" : el.name;
    }

    function inputsOf(field) {
        return field === "birth_date" ? birthInputs : [...form.elements].filter((el) => el.name === field);
    }

    function setError(field, message) {
        const box = document.getElementById(`${field}-error`);
        if (!box) return false;
        box.textContent = message;
        inputsOf(field).forEach((el) => el.classList.add("is-invalid"));
        return true;
    }

    function clearError(field) {
        const box = document.getElementById(`${field}-error`);
        if (box) box.textContent = "";
        inputsOf(field).forEach((el) => el.classList.remove("is-invalid"));
    }

    function focusField(field) {
        if (field) inputsOf(field)[0]?.focus();
    }

    function showServerErrors(errors) {
        const shown = Object.keys(errors).filter((field) => setError(field, errors[field]));
        if (!shown.length) return showFormError("ข้อมูลไม่ถูกต้อง กรุณาตรวจสอบอีกครั้งค่ะ");
        const step = steps.findIndex((s) => shown.some((field) => s.contains(inputsOf(field)[0])));
        showStep(step);
        focusField(shown.find((field) => steps[step].contains(inputsOf(field)[0])));
    }

    function showFormError(message) {
        formError.textContent = message;
        formError.hidden = false;
    }

    function showStep(index) {
        current = index;
        steps.forEach((s, i) => { s.hidden = i !== index; });
        document.getElementById("step-label").textContent = `ขั้นที่ ${index + 1} จาก ${steps.length} · ${steps[index].dataset.step}`;
        document.getElementById("step-bar").className = `progress-bar ${["tchi-w-30", "tchi-w-70", "tchi-w-100"][index]}`;
        backButton.hidden = index === 0;
        formError.hidden = true;
        updateNextLabel();
        window.scrollTo(0, 0);
    }

    function updateNextLabel() {
        nextButton.textContent = current === steps.length - 1 ? "ลงทะเบียน" : "ถัดไป";
    }

    function showView(id) {
        ["view-loading", "view-message", "register-form"].forEach((v) => { document.getElementById(v).hidden = v !== id; });
    }

    function showMessage(title, text) {
        document.getElementById("message-title").textContent = title;
        document.getElementById("message-text").textContent = text;
        showView("view-message");
        document.getElementById("view-message").focus();
    }

    function showDone(title, text) {
        showMessage(title, text);
        closeButton.hidden = !liff.isInClient(); // ปิดหน้าต่างได้เฉพาะตอนเปิดใน LINE
    }

    function detailOf(data) {
        return typeof data.detail === "string" ? data.detail : "กรุณาลองใหม่อีกครั้งค่ะ";
    }
});
