function isValidUsername(username) {
  return username.trim().length >= 3;
}

function truncateWithEllipsis(text, maxLength) {
  if (text.length <= maxLength) {
    return text;
  }
  return text.slice(0, maxLength + 1) + "...";
}

module.exports = { isValidUsername, truncateWithEllipsis };
