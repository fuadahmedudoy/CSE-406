from flask import Flask, send_from_directory, request, jsonify
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for server
import matplotlib.pyplot as plt
import numpy as np
import io
import base64
import json
from datetime import datetime

# additional imports
import torch
import torch.nn as nn
import pickle
import os
from sklearn.preprocessing import StandardScaler, MinMaxScaler

app = Flask(__name__)

stored_traces = []
stored_heatmaps = []

# ML Model Classes (copied from train.py for consistency)
class FingerprintClassifier(nn.Module):
    """Basic neural network model for website fingerprinting classification."""
    
    def __init__(self, input_size, hidden_size, num_classes):
        super(FingerprintClassifier, self).__init__()
        
        # 1D Convolutional layers
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=32, kernel_size=5, stride=2, padding=2)
        self.pool1 = nn.MaxPool1d(kernel_size=2, stride=2)
        self.conv2 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=5, stride=1, padding=2)
        self.pool2 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        # Calculate the size after convolutions and pooling
        conv_output_size = input_size // 8  # After two 2x pooling operations
        self.fc_input_size = conv_output_size * 64
        
        # Fully connected layers
        self.fc1 = nn.Linear(self.fc_input_size, hidden_size)
        self.dropout = nn.Dropout(0.5)
        self.fc2 = nn.Linear(hidden_size, num_classes)
        
        # Activation functions
        self.relu = nn.ReLU()
        
    def forward(self, x):
        # Reshape for 1D convolution: (batch_size, 1, input_size)
        x = x.unsqueeze(1)  
        
        # Convolutional layers
        x = self.relu(self.conv1(x))
        x = self.pool1(x)
        x = self.relu(self.conv2(x))
        x = self.pool2(x)
        
        # Flatten for fully connected layers
        x = x.view(-1, self.fc_input_size)
        
        # Fully connected layers
        x = self.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)
        
        return x


class ComplexFingerprintClassifier(nn.Module):
    """A more complex neural network model for website fingerprinting classification."""
    
    def __init__(self, input_size, hidden_size, num_classes):
        super(ComplexFingerprintClassifier, self).__init__()
        
        # 1D Convolutional layers with batch normalization
        self.conv1 = nn.Conv1d(in_channels=1, out_channels=32, kernel_size=5, stride=1, padding=2)
        self.bn1 = nn.BatchNorm1d(32)
        self.pool1 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        self.conv2 = nn.Conv1d(in_channels=32, out_channels=64, kernel_size=3, stride=1, padding=1)
        self.bn2 = nn.BatchNorm1d(64)
        self.pool2 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        self.conv3 = nn.Conv1d(in_channels=64, out_channels=128, kernel_size=3, stride=1, padding=1)
        self.bn3 = nn.BatchNorm1d(128)
        self.pool3 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        # Calculate the size after convolutions and pooling
        conv_output_size = input_size // 8  # After three 2x pooling operations
        self.fc_input_size = conv_output_size * 128
        
        # Fully connected layers
        self.fc1 = nn.Linear(self.fc_input_size, hidden_size*2)
        self.bn4 = nn.BatchNorm1d(hidden_size*2)
        self.dropout1 = nn.Dropout(0.5)
        
        self.fc2 = nn.Linear(hidden_size*2, hidden_size)
        self.bn5 = nn.BatchNorm1d(hidden_size)
        self.dropout2 = nn.Dropout(0.3)
        
        self.fc3 = nn.Linear(hidden_size, num_classes)
        
        # Activation functions
        self.relu = nn.ReLU()
        
    def forward(self, x):
        # Reshape for 1D convolution: (batch_size, 1, input_size)
        x = x.unsqueeze(1)
        
        # Convolutional layers
        x = self.relu(self.bn1(self.conv1(x)))
        x = self.pool1(x)
        x = self.relu(self.bn2(self.conv2(x)))
        x = self.pool2(x)
        x = self.relu(self.bn3(self.conv3(x)))
        x = self.pool3(x)
        
        # Flatten for fully connected layers
        x = x.view(-1, self.fc_input_size)
        
        # Fully connected layers
        x = self.relu(self.bn4(self.fc1(x)))
        x = self.dropout1(x)
        x = self.relu(self.bn5(self.fc2(x)))
        x = self.dropout2(x)
        x = self.fc3(x)
        
        return x


# Global variables for the loaded model
loaded_model = None
dataset_info = None
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def load_model():
    """Load the trained model and dataset info."""
    global loaded_model, dataset_info
    
    try:
        # Load dataset info
        with open('saved_models/dataset_info.pkl', 'rb') as f:
            dataset_info = pickle.load(f)
        
        print(f"Loaded dataset info: {dataset_info['num_classes']} classes")
        print(f"Website names: {dataset_info['website_names']}")
        print(f"Best model: {dataset_info['best_model']}")
        print(f"Input size: {dataset_info['input_size']}")
        
        # Create model instance
        if dataset_info['best_model'] == 'FingerprintClassifier':
            model = FingerprintClassifier(
                dataset_info['input_size'], 
                128,  # hidden_size
                dataset_info['num_classes']
            )
            model_path = 'saved_models/best_model.pth.pth'
        else:
            model = ComplexFingerprintClassifier(
                dataset_info['input_size'], 
                128,  # hidden_size
                dataset_info['num_classes']
            )
            model_path = 'saved_models/ComplexFingerprintClassifier_best.pth'
        
        # Load trained weights
        model.load_state_dict(torch.load(model_path, map_location=device))
        model.to(device)
        model.eval()
        
        loaded_model = model
        print(f"Successfully loaded model: {dataset_info['best_model']}")
        print(f"Model accuracy: {dataset_info['best_accuracy']:.4f}")
        
        return True
        
    except Exception as e:
        print(f"Error loading model: {e}")
        return False

def preprocess_trace_data(trace_data):
    """Preprocess trace data for model prediction."""
    global dataset_info
    
    if dataset_info is None:
        raise ValueError("Dataset info not loaded")
    
    # Convert to numpy array
    trace_array = np.array(trace_data, dtype=np.float32)
    
    # Pad or truncate to input size
    input_size = dataset_info['input_size']
    if len(trace_array) < input_size:
        # Pad with zeros
        padded_trace = np.pad(trace_array, (0, input_size - len(trace_array)), mode='constant')
    else:
        # Truncate to input_size
        padded_trace = trace_array[:input_size]
    
    # Apply same normalization as training
    if dataset_info['scaler'] is not None:
        # Reshape for scaler (expects 2D array)
        padded_trace = padded_trace.reshape(1, -1)
        padded_trace = dataset_info['scaler'].transform(padded_trace)
        padded_trace = padded_trace.flatten()
    
    return padded_trace.astype(np.float32)

def predict_website(trace_data):
    """Predict website from trace data."""
    global loaded_model, dataset_info
    
    if loaded_model is None or dataset_info is None:
        raise ValueError("Model not loaded")
    
    try:
        # Preprocess the data
        processed_trace = preprocess_trace_data(trace_data)
        
        # Convert to tensor and add batch dimension
        trace_tensor = torch.tensor(processed_trace, dtype=torch.float32).unsqueeze(0).to(device)
        
        # Make prediction
        with torch.no_grad():
            outputs = loaded_model(trace_tensor)
            probabilities = torch.nn.functional.softmax(outputs, dim=1)
            predicted_class = torch.argmax(outputs, dim=1).item()
            confidence = probabilities[0][predicted_class].item()
        
        # Get website name
        predicted_website = dataset_info['website_names'][predicted_class]
        
        # Get top 3 predictions
        top_probs, top_indices = torch.topk(probabilities[0], min(3, len(dataset_info['website_names'])))
        top_predictions = [
            {
                'website': dataset_info['website_names'][idx.item()],
                'confidence': prob.item(),
                'percentage': prob.item() * 100
            }
            for prob, idx in zip(top_probs, top_indices)
        ]
        
        return {
            'predicted_website': predicted_website,
            'confidence': confidence,
            'confidence_percentage': confidence * 100,
            'top_predictions': top_predictions,
            'all_websites': dataset_info['website_names']
        }
        
    except Exception as e:
        raise ValueError(f"Prediction error: {str(e)}")

# Load model on startup
print("Loading ML model for real-time prediction...")
if load_model():
    print("✓ Model loaded successfully - Real-time prediction enabled!")
else:
    print("✗ Failed to load model - Real-time prediction disabled")

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('static', path)

@app.route('/collect_trace', methods=['POST'])
def collect_trace():
    try:
        # 1. Receive trace data from the frontend as JSON
        data = request.get_json()
        if not data or 'trace_data' not in data:
            return jsonify({'error': 'No trace data provided'}), 400
        
        trace_data = data['trace_data']
        timestamp = data.get('timestamp', datetime.now().isoformat())
        
        if not trace_data or len(trace_data) == 0:
            return jsonify({'error': 'Empty trace data'}), 400
        
        # 1.5. Make website prediction if model is loaded
        prediction_result = None
        prediction_error = None
        
        try:
            if loaded_model is not None and dataset_info is not None:
                prediction_result = predict_website(trace_data)
                print(f"Prediction: {prediction_result['predicted_website']} ({prediction_result['confidence_percentage']:.2f}%)")
            else:
                prediction_error = "Model not loaded"
        except Exception as e:
            prediction_error = str(e)
            print(f"Prediction error: {e}")
        
        # 2. Generate a horizontal bar-style heatmap like in your image
        plt.figure(figsize=(15, 2), facecolor='#2a2a2a')
        
        # Convert trace data to numpy array for visualization
        trace_array = np.array(trace_data)
        
        # Create a horizontal heatmap similar to your image
        # Reshape data into a single row for horizontal display
        heatmap_data = trace_array.reshape(1, -1)
        
        # Create the heatmap with colors similar to your image
        plt.imshow(heatmap_data, cmap='plasma', aspect='auto', interpolation='nearest')
        
        # Remove axes for clean look like your image
        plt.axis('off')
        
        # Set background color
        plt.gca().set_facecolor('#2a2a2a')
        
        plt.tight_layout()
        plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
        
        # Convert plot to base64 string
        img_buffer = io.BytesIO()
        plt.savefig(img_buffer, format='png', dpi=100, bbox_inches='tight', 
                   facecolor='#2a2a2a', edgecolor='none')
        img_buffer.seek(0)
        
        # Encode as base64
        img_str = base64.b64encode(img_buffer.getvalue()).decode()
        heatmap_url = f"data:image/png;base64,{img_str}"
        
        plt.close()  # Important: close the figure to free memory
        
        # 3. Store the heatmap and trace data in the backend temporarily
        trace_record = {
            'trace_data': trace_data,
            'heatmap_url': heatmap_url,
            'timestamp': timestamp,
            'prediction': prediction_result,
            'prediction_error': prediction_error,
            'stats': {
                'length': len(trace_data),
                'mean': float(np.mean(trace_array)),
                'std': float(np.std(trace_array)),
                'min': float(np.min(trace_array)),
                'max': float(np.max(trace_array))
            }
        }
        
        stored_traces.append(trace_record)
        stored_heatmaps.append(heatmap_url)
        
        # 4. Return the heatmap image, statistics, and prediction to the frontend
        response_data = {
            'success': True,
            'heatmap_url': heatmap_url,
            'stats': trace_record['stats'],
            'message': f'Trace collected with {len(trace_data)} data points'
        }
        
        # Add prediction data if available
        if prediction_result:
            response_data['prediction'] = prediction_result
            response_data['message'] += f' - Predicted: {prediction_result["predicted_website"]} ({prediction_result["confidence_percentage"]:.1f}%)'
        elif prediction_error:
            response_data['prediction_error'] = prediction_error
            response_data['message'] += f' - Prediction unavailable: {prediction_error}'
        
        return jsonify(response_data)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/clear_results', methods=['POST'])
def clear_results():
    """ 
    Implment a clear results endpoint to reset stored data.
    1. Clear stored traces and heatmaps
    2. Return success/error message
    """
    try:
        # 1. Clear stored traces and heatmaps
        global stored_traces, stored_heatmaps
        traces_count = len(stored_traces)
        heatmaps_count = len(stored_heatmaps)
        
        stored_traces.clear()
        stored_heatmaps.clear()
        
        # 2. Return success message
        return jsonify({
            'success': True,
            'message': f'Cleared {traces_count} traces and {heatmaps_count} heatmaps',
            'traces_cleared': traces_count,
            'heatmaps_cleared': heatmaps_count
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/get_results', methods=['GET'])
def get_results():
    """Get all stored traces and heatmaps"""
    try:
        return jsonify({
            'success': True,
            'traces': [{'trace_data': t['trace_data'], 'timestamp': t['timestamp']} for t in stored_traces],
            'heatmaps': stored_heatmaps,
            'count': len(stored_traces)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/predict', methods=['POST'])
def predict_website_endpoint():
    """
    Dedicated endpoint for website prediction from trace data.
    Accepts trace data and returns prediction results without generating heatmap.
    """
    try:
        # Get trace data from request
        data = request.get_json()
        if not data or 'trace_data' not in data:
            return jsonify({'error': 'No trace data provided'}), 400
        
        trace_data = data['trace_data']
        
        if not trace_data or len(trace_data) == 0:
            return jsonify({'error': 'Empty trace data'}), 400
        
        # Check if model is loaded
        if loaded_model is None or dataset_info is None:
            return jsonify({
                'error': 'ML model not loaded',
                'details': 'The trained model is not available for predictions'
            }), 503
        
        # Make prediction
        prediction_result = predict_website(trace_data)
        
        # Return prediction results
        return jsonify({
            'success': True,
            'prediction': prediction_result,
            'trace_length': len(trace_data),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Additional endpoints can be implemented here as needed.

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)