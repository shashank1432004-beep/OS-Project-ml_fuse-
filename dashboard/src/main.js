async function fetchMetrics() {
  try {
    const response = await fetch('http://localhost:5000/metrics');
    const data = await response.json();
    
    document.getElementById('read-count').textContent = data.read;
    document.getElementById('write-count').textContent = data.write;
    document.getElementById('hit-rate').textContent = (data.hit_rate * 100).toFixed(1) + '%';
    document.getElementById('hits-misses').textContent = `${data.hits} / ${data.misses}`;
  } catch (error) {
    console.error('Failed to fetch metrics:', error);
  }
}

// Initial fetch
fetchMetrics();

// Poll every 2 seconds
setInterval(fetchMetrics, 2000);
