/* Find the cache line size by running `getconf -a | grep CACHE` */
const LINESIZE = 64;
/* Find the L3 size by running `getconf -a | grep CACHE` */
const LLCSIZE = 8 * 1024 * 1024;
/* Collect traces for 10 seconds; you can vary this */
const TIME = 10000;
/* Collect traces every 10ms; you can vary this */
const P = 10; 

function sweep(P) {
    /*
     * Implement this function to run a sweep of the cache.
     * 1. Allocate a buffer of size LLCSIZE.
     * 2. Read each cache line (read the buffer in steps of LINESIZE).
     * 3. Count the number of times each cache line is read in a time period of P milliseconds.
     * 4. Store the count in an array of size K, where K = TIME / P.
     * 5. Return the array of counts.
     */
    
    try {
        // 1. Allocate a buffer of size LLCSIZE
        const buffer = new ArrayBuffer(LLCSIZE);
        const view = new Uint8Array(buffer);
        
        // Calculate number of cache lines and time intervals
        const numCacheLines = LLCSIZE / LINESIZE;
        const K = TIME / P; // Number of time intervals
        
        // Array to store counts for each time interval
        const counts = new Array(K).fill(0);
        
        const startTime = performance.now();
        let intervalIndex = 0;
        
        // Run for TIME milliseconds, collecting data every P milliseconds
        while (intervalIndex < K) {
            const intervalStartTime = performance.now();
            let sweepCount = 0;
            
            // Count how many complete sweeps we can do in P milliseconds
            while (performance.now() - intervalStartTime < P) {
                // 2. Read each cache line (read the buffer in steps of LINESIZE)
                for (let i = 0; i < LLCSIZE; i += LINESIZE) {
                    // Force a read by accessing the byte
                    const dummy = view[i];
                }
                sweepCount++;
            }
            
            // 3 & 4. Store the count of complete sweeps in this interval
            counts[intervalIndex] = sweepCount;
            intervalIndex++;
            
            // Check if we've exceeded total time
            if (performance.now() - startTime >= TIME) {
                break;
            }
        }
        
        // 5. Return the array of counts
        return counts;
        
    } catch (error) {
        // Return null if allocation fails
        return null;
    }
}   

self.addEventListener('message', function(e) {
    /* Call the sweep function and return the result */
    if (e.data === 'start') {
        const result = sweep(P);
        self.postMessage(result);
    }
});