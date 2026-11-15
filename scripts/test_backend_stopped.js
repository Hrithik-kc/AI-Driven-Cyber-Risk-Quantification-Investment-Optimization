async function testBackendStopped() {
  const baseUrl = "http://localhost:8000";
  try {
    const res = await fetch(`${baseUrl}/api/dashboard/overview`);
    console.log("Unexpected success:", res.status);
  } catch (err) {
    console.log("EXPECTED BACKEND STOPPED ERROR:", err.message);
  }
}
testBackendStopped();

