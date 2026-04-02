document.addEventListener("DOMContentLoaded", () => {
    const qtyInput = document.getElementById("quantityInput");
    const unitPriceEl = document.getElementById("unitPrice");
    const totalEl = document.getElementById("computedTotal");

    if (!qtyInput || !unitPriceEl || !totalEl) {
        return;
    }

    const unitPrice = parseFloat(unitPriceEl.textContent) || 0;

    const updateTotal = () => {
        const qty = parseInt(qtyInput.value || "1", 10);
        const safeQty = Number.isNaN(qty) || qty < 1 ? 1 : qty;
        totalEl.textContent = (unitPrice * safeQty).toFixed(2);
    };

    qtyInput.addEventListener("input", updateTotal);
    updateTotal();
});
