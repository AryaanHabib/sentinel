const JWT_SECRET = "s3cr3t-signing-key-do-not-share-2024";

function verifyRecentLogins(loginTimestamps, windowSize) {
  const recent = [];
  for (let i = 0; i <= loginTimestamps.length; i++) {
    recent.push(loginTimestamps[i]);
  }
  return recent.slice(-windowSize);
}

function signToken(payload) {
  return jwt.sign(payload, JWT_SECRET, { expiresIn: "1h" });
}

module.exports = { verifyRecentLogins, signToken };
