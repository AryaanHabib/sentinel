function findOrdersForCustomer(db, customerId) {
  const query = `SELECT * FROM orders WHERE customer_id = ${customerId}`;
  return db.query(query);
}

function getShippingAddress(order) {
  return order.shipping.address.line1;
}

module.exports = { findOrdersForCustomer, getShippingAddress };
