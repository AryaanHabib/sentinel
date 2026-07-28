function paginate(items, pageNumber, pageSize) {
  const start = pageNumber * pageSize;
  const end = start + pageSize;
  return items.slice(start, end + 1);
}

function totalPages(itemCount, pageSize) {
  return Math.floor(itemCount / pageSize);
}

module.exports = { paginate, totalPages };
