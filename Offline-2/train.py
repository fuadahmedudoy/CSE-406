import os
import json
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader, Subset
from sklearn.metrics import classification_report
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import sqlite3
import pickle

# Configuration
DATASET_PATH = "dataset.json"
DATABASE_PATH = "webfingerprint.db"  # Add database path option
MODELS_DIR = "saved_models"
BATCH_SIZE = 64
EPOCHS = 50  
LEARNING_RATE = 1e-4
TRAIN_SPLIT = 0.8 
INPUT_SIZE = 1000  
HIDDEN_SIZE = 128
NORMALIZATION = "standard"  # Options: "standard", "minmax", "none"

# Ensure models directory exists
os.makedirs(MODELS_DIR, exist_ok=True)


class WebsiteDataset(Dataset):
    """Custom Dataset class for loading website fingerprinting data."""
    
    def __init__(self, json_path=None, db_path=None, input_size=INPUT_SIZE, normalization="standard"):
        """
        Args:
            json_path: Path to the JSON file containing the dataset
            db_path: Path to the SQLite database containing the dataset
            input_size: Fixed size for input traces (will pad or truncate)
            normalization: Type of normalization to apply ("standard", "minmax", "none")
        """
        if json_path and os.path.exists(json_path):
            self._load_from_json(json_path)
        elif db_path and os.path.exists(db_path):
            self._load_from_database(db_path)
        else:
            raise ValueError("Either json_path or db_path must be provided and exist")
        
        self.input_size = input_size
        self.normalization = normalization
        
        # Extract traces and labels
        self.traces = []
        self.labels = []
        self.websites = []
        
        for item in self.data:
            trace_data = item['trace_data']
            website_index = item['website_index']
            website = item['website']
            
            # Pad or truncate to fixed size
            if len(trace_data) < input_size:
                # Pad with zeros
                padded_trace = trace_data + [0] * (input_size - len(trace_data))
            else:
                # Truncate to input_size
                padded_trace = trace_data[:input_size]
            
            self.traces.append(padded_trace)
            self.labels.append(website_index)
            self.websites.append(website)
        
        # Convert to numpy arrays
        self.traces = np.array(self.traces, dtype=np.float32)
        self.labels = np.array(self.labels, dtype=np.int64)
        
        # Apply normalization
        self._apply_normalization()
        
        # Get unique websites for classification report
        unique_websites = {}
        for i, website in enumerate(self.websites):
            if self.labels[i] not in unique_websites:
                unique_websites[self.labels[i]] = website
        
        self.website_names = [unique_websites[i] for i in sorted(unique_websites.keys())]
        self.num_classes = len(self.website_names)
        
        print(f"Loaded {len(self.traces)} traces")
        print(f"Input size: {self.input_size}")
        print(f"Normalization: {self.normalization}")
        print(f"Number of classes: {self.num_classes}")
        print(f"Websites: {self.website_names}")
        
        # Print class distribution
        unique, counts = np.unique(self.labels, return_counts=True)
        for i, (label, count) in enumerate(zip(unique, counts)):
            print(f"  {self.website_names[label]}: {count} traces")
    
    def _load_from_json(self, json_path):
        """Load data from JSON file."""
        with open(json_path, 'r') as f:
            self.data = json.load(f)
        print(f"Loaded data from JSON: {json_path}")
    
    def _load_from_database(self, db_path):
        """Load data from SQLite database."""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Assuming a table structure like: traces(id, website, website_index, trace_data)
        cursor.execute("SELECT website, website_index, trace_data FROM traces")
        rows = cursor.fetchall()
        
        self.data = []
        for website, website_index, trace_data_str in rows:
            # Assuming trace_data is stored as comma-separated values
            trace_data = [float(x) for x in trace_data_str.split(',')]
            self.data.append({
                'website': website,
                'website_index': website_index,
                'trace_data': trace_data
            })
        
        conn.close()
        print(f"Loaded data from database: {db_path}")
    
    def _apply_normalization(self):
        """Apply normalization to the traces."""
        if self.normalization == "standard":
            scaler = StandardScaler()
            self.traces = scaler.fit_transform(self.traces)
            self.scaler = scaler
            print("Applied standard normalization (StandardScaler)")
        elif self.normalization == "minmax":
            scaler = MinMaxScaler()
            self.traces = scaler.fit_transform(self.traces)
            self.scaler = scaler
            print("Applied min-max normalization (MinMaxScaler)")
        elif self.normalization == "none":
            self.scaler = None
            print("No normalization applied")
        else:
            raise ValueError(f"Unknown normalization type: {self.normalization}")
        
        # Convert back to float32 for PyTorch
        self.traces = self.traces.astype(np.float32)
    
    def __len__(self):
        return len(self.traces)
    
    def __getitem__(self, idx):
        return torch.tensor(self.traces[idx], dtype=torch.float32), torch.tensor(self.labels[idx], dtype=torch.long)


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

# ...existing code...

def train(model, train_loader, test_loader, criterion, optimizer, epochs, model_save_path):
    """Train a PyTorch model and evaluate on the test set with early stopping."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(torch.cuda.is_available())
    print("my test")
    model.to(device)
    
    train_losses = []
    test_losses = []
    train_accuracies = []
    test_accuracies = []
    
    best_accuracy = 0.0
    patience = 5  # Early stopping patience
    no_improvement_epochs = 0
    
    for epoch in range(epochs):
        # Training
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0
        
        for traces, labels in train_loader:
            traces, labels = traces.to(device), labels.to(device)
            
            optimizer.zero_grad()
            outputs = model(traces)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            
            running_loss += loss.item() * traces.size(0)
            _, predicted = torch.max(outputs.data, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()
        
        epoch_loss = running_loss / len(train_loader.dataset)
        epoch_accuracy = correct / total
        train_losses.append(epoch_loss)
        train_accuracies.append(epoch_accuracy)
        
        # Evaluation
        model.eval()
        running_loss = 0.0
        correct = 0
        total = 0
        
        with torch.no_grad():
            for traces, labels in test_loader:
                traces, labels = traces.to(device), labels.to(device)
                outputs = model(traces)
                loss = criterion(outputs, labels)
                
                running_loss += loss.item() * traces.size(0)
                _, predicted = torch.max(outputs.data, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()
        
        epoch_loss = running_loss / len(test_loader.dataset)
        epoch_accuracy = correct / total
        test_losses.append(epoch_loss)
        test_accuracies.append(epoch_accuracy)
        
        print(f'Epoch {epoch+1}/{epochs}, '
              f'Train Loss: {train_losses[-1]:.4f}, Train Acc: {train_accuracies[-1]:.4f}, '
              f'Test Loss: {test_losses[-1]:.4f}, Test Acc: {test_accuracies[-1]:.4f}')
        
        # Early stopping
        if epoch_accuracy > best_accuracy:
            best_accuracy = epoch_accuracy
            torch.save(model.state_dict(), model_save_path)
            print(f'Model saved with accuracy: {best_accuracy:.4f}')
            no_improvement_epochs = 0
        else:
            no_improvement_epochs += 1
            if no_improvement_epochs >= patience:
                print("Early stopping triggered.")
                break
    
    return best_accuracy

# ...existing code...


def evaluate(model, test_loader, website_names):
    """Evaluate a PyTorch model on the test set and show classification report with website names.
    Args:
        model: PyTorch model to evaluate
        test_loader: DataLoader for testing data
        website_names: List of website names for classification report
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.eval()
    
    all_preds = []
    all_labels = []
    
    with torch.no_grad():
        for traces, labels in test_loader:
            traces, labels = traces.to(device), labels.to(device)
            outputs = model(traces)
            _, predicted = torch.max(outputs.data, 1)
            
            all_preds.extend(predicted.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
    
    # Print classification report with website names instead of indices
    print("\nClassification Report:")
    print(classification_report(
        all_labels, 
        all_preds, 
        target_names=website_names,
        zero_division=1
    ))
    
    return all_preds, all_labels


def main():
    """ Implement the main function to train and evaluate the models.
    1. Load the dataset from the JSON file, probably using a custom Dataset class
    2. Split the dataset into training and testing sets
    3. Create data loader for training and testing
    4. Define the models to train
    5. Train and evaluate each model
    6. Print comparison of results
    """
    
    print("=== Website Fingerprinting ML Training ===")
    
    # 1. Load the dataset from the JSON file or database
    print("Loading dataset...")
    # Try to load from JSON first, then database
    try:
        dataset = WebsiteDataset(json_path=DATASET_PATH, input_size=INPUT_SIZE, normalization=NORMALIZATION)
    except (FileNotFoundError, ValueError):
        try:
            dataset = WebsiteDataset(db_path=DATABASE_PATH, input_size=INPUT_SIZE, normalization=NORMALIZATION)
        except (FileNotFoundError, ValueError):
            raise FileNotFoundError(f"Neither {DATASET_PATH} nor {DATABASE_PATH} found or accessible")
    
    # Check if we have at least 3 websites as required
    if dataset.num_classes < 3:
        raise ValueError(f"Need at least 3 websites for classification, found {dataset.num_classes}")
    
    # 2. Split the dataset into training and testing sets
    print("Splitting dataset...")
    sss = StratifiedShuffleSplit(n_splits=1, test_size=1-TRAIN_SPLIT, random_state=42)
    train_idx, test_idx = next(sss.split(dataset.traces, dataset.labels))
    
    # Create subset datasets
    train_dataset = Subset(dataset, train_idx)
    test_dataset = Subset(dataset, test_idx)
    
    # Verify that training and testing sets do not overlap
    train_indices_set = set(train_idx)
    test_indices_set = set(test_idx)

    overlap = train_indices_set.intersection(test_indices_set)
    if len(overlap) > 0:
        print(f"Data leakage detected! {len(overlap)} samples overlap between training and testing sets.")
    else:
        print("No data leakage detected.")
    
    print(f"Training samples: {len(train_dataset)}")
    print(f"Testing samples: {len(test_dataset)}")
    
    # 3. Create data loaders for training and testing
    train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE, shuffle=False)
    
    # 4. Define the models to train
    models = {
        'FingerprintClassifier': FingerprintClassifier(INPUT_SIZE, HIDDEN_SIZE, dataset.num_classes),
        'ComplexFingerprintClassifier': ComplexFingerprintClassifier(INPUT_SIZE, HIDDEN_SIZE, dataset.num_classes)
    }
    
    # 5. Train and evaluate each model
    results = {}
    
    for model_name, model in models.items():
        print(f"\n{'='*60}")
        print(f"Training {model_name}")
        print(f"{'='*60}")
        
        # Define loss function and optimizer
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)
        
        # Train the model
        model_save_path = os.path.join(MODELS_DIR, f"{model_name}_best.pth")
        best_accuracy = train(model, train_loader, test_loader, criterion, optimizer, EPOCHS, model_save_path)
        
        # Load best model for evaluation
        model.load_state_dict(torch.load(model_save_path))
        
        # Evaluate the model
        print(f"\nEvaluating {model_name}...")
        predictions, true_labels = evaluate(model, test_loader, dataset.website_names)
        
        results[model_name] = {
            'accuracy': best_accuracy,
            'predictions': predictions,
            'true_labels': true_labels
        }
        
        print(f"Best accuracy for {model_name}: {best_accuracy:.4f}")
    
    # 6. Print comparison of results
    print(f"\n{'='*60}")
    print("MODEL COMPARISON")
    print(f"{'='*60}")
    
    for model_name, result in results.items():
        accuracy_percent = result['accuracy'] * 100
        status = "✓ MEETS REQUIREMENT" if result['accuracy'] >= 0.6 else "✗ BELOW REQUIREMENT"
        print(f"{model_name}: {result['accuracy']:.4f} ({accuracy_percent:.2f}%) {status}")
    
    # Find best model
    best_model_name = max(results.keys(), key=lambda k: results[k]['accuracy'])
    best_accuracy = results[best_model_name]['accuracy']
    
    print(f"\nBest performing model: {best_model_name}")
    print(f"Best accuracy: {best_accuracy:.4f} ({best_accuracy*100:.2f}%)")
    
    # Check if requirement is met
    if best_accuracy >= 0.6:
        print("✓ REQUIREMENT MET: Achieved >60% accuracy")
    else:
        print("✗ REQUIREMENT NOT MET: Need >60% accuracy")
    
    # Additional analysis
    print(f"\n{'='*60}")
    print("DETAILED ANALYSIS")
    print(f"{'='*60}")
    
    print(f"Dataset statistics:")
    print(f"  - Total samples: {len(dataset)}")
    print(f"  - Number of websites: {dataset.num_classes}")
    print(f"  - Input size: {INPUT_SIZE}")
    print(f"  - Normalization: {NORMALIZATION}")
    print(f"  - Training samples: {len(train_dataset)}")
    print(f"  - Testing samples: {len(test_dataset)}")
    
    print(f"\nWebsite distribution:")
    for i, website in enumerate(dataset.website_names):
        count = sum(1 for label in dataset.labels if label == i)
        print(f"  - {website}: {count} traces")
    
    # Analysis of which websites are easiest/hardest to classify
    print(f"\n{'='*60}")
    print("CLASSIFICATION DIFFICULTY ANALYSIS")
    print(f"{'='*60}")
    
    best_model_results = results[best_model_name]
    predictions = np.array(best_model_results['predictions'])
    true_labels = np.array(best_model_results['true_labels'])
    
    # Calculate per-class accuracy
    per_class_accuracy = {}
    for i, website in enumerate(dataset.website_names):
        class_mask = (true_labels == i)
        if np.sum(class_mask) > 0:
            class_predictions = predictions[class_mask]
            class_true = true_labels[class_mask]
            accuracy = np.mean(class_predictions == class_true)
            per_class_accuracy[website] = accuracy
    
    # Sort by accuracy
    sorted_accuracy = sorted(per_class_accuracy.items(), key=lambda x: x[1], reverse=True)
    
    print("Per-website classification accuracy:")
    for website, accuracy in sorted_accuracy:
        print(f"  - {website}: {accuracy:.4f} ({accuracy*100:.2f}%)")
    
    if len(sorted_accuracy) > 0:
        easiest = sorted_accuracy[0]
        hardest = sorted_accuracy[-1]
        print(f"\nEasiest to classify: {easiest[0]} ({easiest[1]*100:.2f}%)")
        print(f"Hardest to classify: {hardest[0]} ({hardest[1]*100:.2f}%)")
    
    # Save dataset info for potential use in bonus task
    dataset_info = {
        'website_names': dataset.website_names,
        'num_classes': dataset.num_classes,
        'input_size': INPUT_SIZE,
        'normalization': NORMALIZATION,
        'scaler': dataset.scaler,
        'best_model': best_model_name,
        'best_accuracy': best_accuracy
    }
    
    with open(os.path.join(MODELS_DIR, 'dataset_info.pkl'), 'wb') as f:
        pickle.dump(dataset_info, f)
    print(f"\nDataset info saved to {os.path.join(MODELS_DIR, 'dataset_info.pkl')}")
    
    print(f"\n{'='*60}")
    print("TRAINING COMPLETE")
    print(f"{'='*60}")
    print(f"Models saved in: {MODELS_DIR}")
    print(f"Best model: {best_model_name} with {best_accuracy*100:.2f}% accuracy")


if __name__ == "__main__":
    main()