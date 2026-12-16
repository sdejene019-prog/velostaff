let fullShopUrl = "";

async function loadDashboard() {
    const res = await fetch("/transactions");
    const data = await res.json();
    document.getElementById("bizNameDisplay").innerText = data.business_name;
    document.getElementById("businessInfo").value = data.business_info || "";

    fullShopUrl = window.location.origin + "/shop/" + data.user_id;
    document.getElementById("shopLinkText").innerText = fullShopUrl;
    document.getElementById("openShopBtn").href = fullShopUrl;

    const qrApi = "https://qrserver.com" + encodeURIComponent(fullShopUrl);
    document.getElementById("qrImage").src = qrApi;
    document.getElementById("downloadQrBtn").href = qrApi;

    const tbody = document.getElementById("ledgerBody");
    tbody.innerHTML = "";
    let sales = 0;
    let expenses = 0;

    (data.transactions || []).forEach(function(tx) {
        if (tx.category === "Sales") { sales += tx.amount; }
        else { expenses += tx.amount; }
        const cls = tx.category === "Sales" ? "sales" : "expense";
        tbody.innerHTML += "<tr><td style='color:#9ca3af;'>" + tx.date + "</td><td>" + tx.description + "</td><td class='" + cls + "'>" + tx.category + "</td><td style='text-align:right; font-weight:700;'>" + tx.amount.toLocaleString() + " " + tx.currency + "</td></tr>";
    });

    let unpaidDebt = 0;
    const debtsBody = document.getElementById("debtsBody");
    debtsBody.innerHTML = "";
    (data.debts || []).forEach(function(d) {
        if (d.status === "Unpaid") { unpaidDebt += d.amount; }
        let actionHtml = "<span style='color:#10b981; font-weight:700;'>Kaffalameera</span>";
        if (d.status === "Unpaid") {
            actionHtml = "<button onclick=\"remindDebt('" + d.customer_name + "', '" + d.phone + "', " + d.amount + ")\" class='btn btn-blue' style='padding:5px 10px; font-size:12px;'>Yaadachiisi</button> <button onclick='markPaid(" + d.id + ")' class='btn btn-green' style='padding:5px 10px; font-size:12px;'>Kaffalame</button>";
        }
        debtsBody.innerHTML += "<tr><td style='font-weight:700;'>" + d.customer_name + "</td><td>" + d.phone + "</td><td style='color:#fbbf24; font-weight:700;'>" + d.amount.toLocaleString() + " ETB</td><td style='color:#9ca3af;'>" + d.due_date + "</td><td>" + d.status + "</td><td>" + actionHtml + "</td></tr>";
    });

    document.getElementById("totalSales").innerText = sales.toLocaleString() + " ETB";
    document.getElementById("totalExpenses").innerText = expenses.toLocaleString() + " ETB";
    document.getElementById("totalDebts").innerText = unpaidDebt.toLocaleString() + " ETB";
    document.getElementById("netProfit").innerText = (sales - expenses).toLocaleString() + " ETB";

    const alertBox = document.getElementById("smartAlertsBox");
    alertBox.innerHTML = "";
    let hasAlerts = false;
    const invBody = document.getElementById("inventoryBody");
    invBody.innerHTML = "";

    (data.inventory || []).forEach(function(item) {
        let statusBadge = "<span style='color:#10b981;'>Gaarii (In Stock)</span>";
        if (item.quantity <= item.min_alert) {
            hasAlerts = true;
            statusBadge = "<span style='color:#f87171; font-weight:700;'>⚠️ Dhumaa Jira (Low Stock)</span>";
            alertBox.innerHTML += "<div style='background:#ef444422; border:1px solid #ef444455; color:#fca5a5; padding:12px 16px; border-radius:12px; margin-bottom:8px; font-weight:600;'>⚠️ AKEEKKACHIISA KUUSAA: Meeshaan \"" + item.item_name + "\" mana keessaa dhumaa jira (" + item.quantity + " qofatu hafe)! Osoo hin dhumiin yeroodhaan itti dabali.</div>";
        }
        if (item.demand_count >= 3) {
            hasAlerts = true;
            statusBadge += " <span style='background:#f59e0b33; color:#fbbf24; padding:2px 8px; border-radius:8px; font-size:11px; font-weight:700;'>🔥 Baay'ee Barbaadama</span>";
            alertBox.innerHTML += "<div style='background:#f59e0b22; border:1px solid #f59e0b55; color:#fde68a; padding:12px 16px; border-radius:12px; margin-bottom:8px; font-weight:600;'>🔥 BEEKSIISA FEDHII GUDDAA: Meeshaan \"" + item.item_name + "\" maamiltoota baay'eedhaan gaafatamaa fi bitamaa jira! Baay'inaan bitadhu.</div>";
        }
        invBody.innerHTML += "<tr><td style='font-weight:700;'>" + item.item_name + "</td><td>" + item.quantity + "</td><td>" + item.demand_count + " yeroo</td><td>" + statusBadge + "</td><td><button onclick='restockItem(" + item.id + ")' class='btn btn-outline' style='padding:4px 10px; font-size:12px;'>+10 Dabali</button></td></tr>";
    });
    alertBox.style.display = hasAlerts ? "block" : "none";

    const ordersBody = document.getElementById("ordersBody");
    ordersBody.innerHTML = "";
    (data.orders || []).forEach(function(ord) {
        ordersBody.innerHTML += "<tr><td style='color:#9ca3af;'>" + ord.created_at + "</td><td style='font-weight:700;'>" + ord.customer_name + "</td><td style='color:#10b981;'>" + ord.phone + "</td><td>" + ord.items + "</td></tr>";
    });
}

async function addInventory() {
    const item_name = document.getElementById("invName").value.trim();
    const quantity = document.getElementById("invQty").value;
    const min_alert = document.getElementById("invMin").value || 3;
    if (!item_name || !quantity) return alert("Maqaa meeshaa fi baay'ina galchi!");
    await fetch("/api/add-inventory", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ item_name: item_name, quantity: quantity, min_alert: min_alert }) });
    document.getElementById("invName").value = "";
    document.getElementById("invQty").value = "";
    document.getElementById("invMin").value = "";
    loadDashboard();
}

async function restockItem(id) {
    await fetch("/api/restock-inventory/" + id, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ add_qty: 10 }) });
    loadDashboard();
}

function remindDebt(name, phone, amount) {
    const msg = "Akkam " + name + ", kaffaltii liqii (Asbee) " + amount + " ETB kan suuqii keenyaa yeroon isaa waan ga'eef kabajaan isin yaadachiisna. Galatoomaa!";
    navigator.clipboard.writeText(msg);
    alert("Ergaan yaadachiisaa waraabameera (Copied)! Gara SMS ykn Telegram (" + phone + ") ergi:\n\n" + msg);
}

async function addDebt() {
    const customer_name = document.getElementById("debtName").value.trim();
    const phone = document.getElementById("debtPhone").value.trim();
    const amount = document.getElementById("debtAmount").value;
    const due_date = document.getElementById("debtDue").value.trim() || "Dhiyootti";
    if (!customer_name || !amount) return alert("Maqaa fi maallaqa galchi!");
    await fetch("/api/add-debt", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ customer_name: customer_name, phone: phone, amount: amount, due_date: due_date }) });
    document.getElementById("debtName").value = "";
    document.getElementById("debtPhone").value = "";
    document.getElementById("debtAmount").value = "";
    document.getElementById("debtDue").value = "";
    loadDashboard();
}

async function markPaid(id) {
    await fetch("/api/mark-debt-paid/" + id, { method: "POST" });
    loadDashboard();
}

function startVoice() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return alert("Browser keessan sagalee kallattiin hin deeggaru; barreeffamaan galchaa.");
    const rec = new SpeechRec();
    rec.lang = "en-US";
    document.getElementById("micBtn").innerText = "Dhaggeeffachaa...";
    rec.onresult = function(e) {
        document.getElementById("voiceText").value = e.results.item(0).item(0).transcript;
        document.getElementById("micBtn").innerText = "Sagalee (Mic)";
    };
    rec.onerror = function() { document.getElementById("micBtn").innerText = "Sagalee (Mic)"; };
    rec.start();
}

async function submitVoice() {
    const text = document.getElementById("voiceText").value.trim();
    if (!text) return alert("Jalqaba sagaleedhaan dubbadhu ykn barreessi!");
    const btn = document.getElementById("voiceSaveBtn");
    btn.disabled = true;
    await fetch("/api/voice-command", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text }) });
    document.getElementById("voiceText").value = "";
    btn.disabled = false;
    loadDashboard();
}

async function getCeoBriefing() {
    const box = document.getElementById("ceoBox");
    const txt = document.getElementById("ceoText");
    box.style.display = "block";
    txt.innerText = "CEO AI-n gabaasa daldala keetii qopheessaa jira...";
    const res = await fetch("/api/ceo-briefing");
    const data = await res.json();
    txt.innerText = data.briefing;
}

function copyShopLink() {
    navigator.clipboard.writeText(fullShopUrl);
    alert("Link Copied: " + fullShopUrl);
}

async function saveBusinessInfo() {
    const info = document.getElementById("businessInfo").value;
    await fetch("/api/save-business-info", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ business_info: info }) });
    alert("Saved!");
}

async function clearLedger() {
    if (!confirm("Clear all ledger entries?")) return;
    await fetch("/clear-transactions", { method: "POST" });
    loadDashboard();
}

async function scanReceipt() {
    const input = document.getElementById("receiptInput");
    if (!input.files.length) { return alert("Select a receipt image!"); }
    const btn = document.getElementById("scanBtn");
    btn.disabled = true;
    const formData = new FormData();
    formData.append("file", input.files.item(0));
    const res = await fetch("/scan-receipt", { method: "POST", body: formData });
    const data = await res.json();
    const alertBox = document.getElementById("fraudAlert");
    alertBox.style.display = "block";
    if (data.fraud_status === "VERIFIED") {
        alertBox.className = "fraud-ok";
        alertBox.innerText = "VERIFIED RECEIPT: " + data.fraud_reason;
    } else {
        alertBox.className = "fraud-warn";
        alertBox.innerText = "WARNING (" + data.fraud_status + "): " + data.fraud_reason;
    }
    if (data.status === "success") {
        loadDashboard();
        input.value = "";
    }
    btn.disabled = false;
}

loadDashboard();
