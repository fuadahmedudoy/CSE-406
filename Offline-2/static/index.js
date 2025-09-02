function app() {
  return {
    latencyResults: null,
    traceData: [],
    heatmaps: [],
    status: "",
    isCollecting: false,
    statusIsError: false,
    showingTraces: false,
    traceMessage: "",

    // Collect latency data using warmup.js worker
    async collectLatencyData() {
      this.isCollecting = true;
      this.status = "Collecting latency data...";
      this.latencyResults = null;
      this.statusIsError = false;
      this.showingTraces = false;

      try {
        let worker = new Worker("warmup.js");

        const results = await new Promise((resolve) => {
          worker.onmessage = (e) => resolve(e.data);
          worker.postMessage("start");
        });

        this.latencyResults = results;
        this.status = "Latency data collection complete!";
        worker.terminate();
      } catch (error) {
        console.error("Error collecting latency data:", error);
        this.status = `Error: ${error.message}`;
        this.statusIsError = true;
      } finally {
        this.isCollecting = false;
      }
    },

    // Collect trace data using worker.js and send to backend
    async collectTraceData() {
      this.isCollecting = true;
      this.status = "Collecting cache trace data (10 seconds)...";
      this.statusIsError = false;
      this.showingTraces = true;

      try {
        let worker = new Worker("worker.js");

        const traceData = await new Promise((resolve, reject) => {
          worker.onmessage = (e) => resolve(e.data);
          worker.onerror = (error) => reject(error);
          worker.postMessage("start");
        });

        if (!traceData || traceData.length === 0) {
          throw new Error("No trace data collected");
        }

        const response = await fetch('/collect_trace', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            trace_data: traceData,
            timestamp: new Date().toISOString()
          })
        });

        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const result = await response.json();

        // Format stats text to match your image
        const stats = result.stats;
        const statsText = `Min: ${Math.floor(stats.min)}, Max: ${Math.floor(stats.max)}, Range: ${Math.floor(stats.max - stats.min)}, Samples: ${stats.length}`;

        this.heatmaps.push({
          image: result.heatmap_url,
          timestamp: new Date().toISOString(),
          dataPoints: traceData.length,
          statsText: statsText
        });

        this.traceData.push(traceData);
        this.traceMessage = "Trace data collected and visualized using matplotlib.";
        this.status = `Trace collection complete! Generated heatmap with ${traceData.length} data points.`;

        worker.terminate();

      } catch (error) {
        console.error("Error collecting trace data:", error);
        this.status = `Error: ${error.message}`;
        this.statusIsError = true;
      } finally {
        this.isCollecting = false;
      }
    },

    // Refresh results from backend
    async refreshResults() {
      try {
        this.status = "Refreshing results...";
        
        const response = await fetch('/api/get_results');
        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();
        
        // Clear current heatmaps and reload from server
        this.heatmaps = [];
        
        if (data.traces && data.traces.length > 0) {
          // Regenerate heatmaps for all stored traces
          for (let i = 0; i < data.traces.length; i++) {
            const trace = data.traces[i];
            
            // Send each trace back through the visualization endpoint
            const vizResponse = await fetch('/collect_trace', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
              },
              body: JSON.stringify({
                trace_data: trace.trace_data,
                timestamp: trace.timestamp
              })
            });

            if (vizResponse.ok) {
              const result = await vizResponse.json();
              const stats = result.stats;
              const statsText = `Min: ${Math.floor(stats.min)}, Max: ${Math.floor(stats.max)}, Range: ${Math.floor(stats.max - stats.min)}, Samples: ${stats.length}`;

              this.heatmaps.push({
                image: result.heatmap_url,
                timestamp: trace.timestamp,
                dataPoints: trace.trace_data.length,
                statsText: statsText
              });
            }
          }
          
          this.showingTraces = true;
          this.traceMessage = "Trace data collected and visualized using matplotlib.";
          this.status = `Refreshed ${data.traces.length} traces successfully!`;
        } else {
          this.status = "No traces found to refresh.";
        }

      } catch (error) {
        console.error("Error refreshing results:", error);
        this.status = `Refresh error: ${error.message}`;
        this.statusIsError = true;
      }
    },

    // Download the trace data as JSON
    async downloadTraces() {
      try {
        this.status = "Preparing download...";

        const response = await fetch('/api/get_results');
        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();
        
        if (!data.traces || data.traces.length === 0) {
          throw new Error("No trace data available for download");
        }

        const downloadData = {
          metadata: {
            timestamp: new Date().toISOString(),
            total_traces: data.traces.length,
            description: "Cache access trace data for website fingerprinting"
          },
          traces: data.traces
        };

        const blob = new Blob([JSON.stringify(downloadData, null, 2)], { 
          type: 'application/json' 
        });
        
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `cache_traces_${new Date().getTime()}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        this.status = `Downloaded ${data.traces.length} traces successfully!`;

      } catch (error) {
        console.error("Error downloading traces:", error);
        this.status = `Download error: ${error.message}`;
        this.statusIsError = true;
      }
    },

    // Predict website from latest trace
    async predictWebsite() {
      this.isCollecting = true;
      this.status = "Collecting data for website prediction...";
      this.statusIsError = false;
      this.latestPrediction = null;
      this.predictionError = null;

      try {
        let worker = new Worker("worker.js");

        const traceData = await new Promise((resolve, reject) => {
          worker.onmessage = (e) => resolve(e.data);
          worker.onerror = (error) => reject(error);
          worker.postMessage("start");
        });

        if (!traceData || traceData.length === 0) {
          throw new Error("No trace data collected");
        }

        const response = await fetch('/predict', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            trace_data: traceData
          })
        });

        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const result = await response.json();

        if (result.success && result.prediction && result.prediction.predicted_website) {
          this.latestPrediction = result.prediction.predicted_website;
          this.predictionError = null;
          this.status = `Website detected: ${result.prediction.predicted_website}`;
          console.log("Prediction received:", result);
        } else {
          throw new Error(result.error || "No prediction received from server");
        }

        worker.terminate();

      } catch (error) {
        console.error("Error in website prediction:", error);
        this.status = `Prediction error: ${error.message}`;
        this.statusIsError = true;
        this.latestPrediction = null;
        this.predictionError = error.message;
      } finally {
        this.isCollecting = false;
      }
    },

    // Clear all results from the server
    async clearResults() {
      try {
        this.status = "Clearing all results...";

        const response = await fetch('/api/clear_results', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          }
        });

        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const result = await response.json();

        this.heatmaps = [];
        this.traceData = [];
        this.latencyResults = null;
        this.showingTraces = false;
        this.traceMessage = "";

        this.status = result.message || "All results cleared successfully!";

      } catch (error) {
        console.error("Error clearing results:", error);
        this.status = `Clear error: ${error.message}`;
        this.statusIsError = true;
      }
    },
  };
}