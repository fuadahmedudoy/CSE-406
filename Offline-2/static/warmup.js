/* Find the cache line size by running `getconf -a | grep CACHE` */
const LINESIZE = 64;

function readNlines(n) {
  /*
   * Implement this function to read n cache lines.
   * 1. Allocate a buffer of size n * LINESIZE.
   * 2. Read each cache line (read the buffer in steps of LINESIZE) 10 times.
   * 3. Collect total time taken in an array using `performance.now()`.
   * 4. Return the median of the time taken in milliseconds.
   */
  try {
    // Allocate a buffer of size n * LINESIZE
    const bufferSize = n * LINESIZE;
    const buffer = new ArrayBuffer(bufferSize);
    const view = new Uint8Array(buffer);
    
    const times = [];
    
    // Read the entire buffer 10 times and measure each time
    for (let iteration = 0; iteration < 10; iteration++) {
      const startTime = performance.now();
      
      // Read through buffer at intervals of LINESIZE to access different cache lines
      for (let i = 0; i < bufferSize; i += LINESIZE) {
        // Force a read by accessing the byte (volatile access)
        const dummy = view[i];
      }
      
      const endTime = performance.now();
      times.push(endTime - startTime);
    }
    
    // Calculate and return the median time
    times.sort((a, b) => a - b);
    const medianIndex = Math.floor(times.length / 2);
    return times.length % 2 === 0 
      ? (times[medianIndex - 1] + times[medianIndex]) / 2
      : times[medianIndex];
      
  } catch (error) {
    // Return null if allocation fails (e.g., out of memory)
    return null;
  }
}

self.addEventListener("message", function (e) {
  if (e.data === "start") {
    const results = {};

    /* Call the readNlines function for n = 1, 10, ... 10,000,000 and store the result */
    const nValues = [];
    
    // Generate n values: 1, 10, 100, 1000, ... up to 10,000,000
    for (let n = 1; n <= 10000000; n *= 10) {
      nValues.push(n);
    }
    
    // Collect timing data for each n value
    for (const n of nValues) {
      const medianTime = readNlines(n);
      
      // If readNlines fails (returns null), break the loop
      if (medianTime === null) {
        break;
      }
      
      results[n] = medianTime;
    }
    self.postMessage(results);
  }
});
