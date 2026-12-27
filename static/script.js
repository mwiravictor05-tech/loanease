const amountInput = document.getElementById("amount");
const interestInput = document.getElementById("interest");
const termInput = document.getElementById("term");
const monthlyPaymentEl = document.getElementById("monthlyPayment");

function calculate() {
    const P = parseFloat(amountInput.value) || 0;
    const annualRate = parseFloat(interestInput.value) || 0;
    const years = parseInt(termInput.value) || 0;
    const n = years * 12;
    const r = annualRate / 100 / 12;

    let monthly = 0;
    if (P > 0 && n > 0) {
        monthly = r === 0 ? P / n : P * r * Math.pow(1 + r, n) / (Math.pow(1 + r, n) - 1);
    }
    monthlyPaymentEl.textContent = "KSh " + monthly.toLocaleString(undefined, {
        minimumFractionDigits: 2, maximumFractionDigits: 2
    });
    return monthly;
}

[amountInput, interestInput, termInput].forEach(el => el.addEventListener("input", calculate));
calculate();

document.getElementById("loanForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const resultEl = document.getElementById("result");
    const btn = document.getElementById("submitBtn");
    btn.disabled = true;
    resultEl.textContent = "Submitting...";

    const data = {
        applicant_name: document.getElementById("name").value.trim(),
        email: document.getElementById("email").value.trim(),
        phone: document.getElementById("phone").value.trim(),
        loan_amount: parseFloat(amountInput.value),
        interest_rate: parseFloat(interestInput.value),
        loan_term: parseInt(termInput.value)
    };

    try {
        const res = await fetch("/api/applications", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data)
        });
        const body = await res.json();
        if (!res.ok) throw new Error(JSON.stringify(body.detail || body));

        const id = body.application_id ?? body.id ?? body.application?.id ?? "";
        const monthly = body.monthly_payment ?? body.application?.monthly_payment;
        resultEl.innerHTML = "Application submitted successfully." +
            (id ? "<br>Your Application ID: <strong>" + id + "</strong>" : "") +
            (monthly ? "<br>Monthly repayment: KSh " + Number(monthly).toLocaleString(undefined,{minimumFractionDigits:2}) : "");
        e.target.reset();
        interestInput.value = 12; termInput.value = 1; calculate();
    } catch (err) {
        resultEl.textContent = "Error: " + err.message;
    } finally {
        btn.disabled = false;
    }
});

document.getElementById("trackBtn").addEventListener("click", async () => {
    const id = document.getElementById("trackingId").value;
    const out = document.getElementById("trackingResult");
    if (!id) { out.textContent = "Enter an application ID."; return; }
    out.textContent = "Checking...";
    try {
        const res = await fetch("/api/applications/" + id);
        const body = await res.json();
        if (!res.ok) throw new Error(body.detail || "Not found");
        const app = body.application || body;
        out.textContent = "Status: " + (app.status || JSON.stringify(app));
    } catch (err) {
        out.textContent = "Error: " + err.message;
    }
});