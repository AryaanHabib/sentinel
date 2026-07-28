let pendingOrders = [];
let processing = false;

async function submitOrder(order) {
  pendingOrders.push(order);
  if (!processing) {
    processing = true;
    await flushOrders();
    processing = false;
  }
}

async function flushOrders() {
  const batch = pendingOrders;
  pendingOrders = [];
  await sendToWarehouse(batch);
}

module.exports = { submitOrder, flushOrders };
