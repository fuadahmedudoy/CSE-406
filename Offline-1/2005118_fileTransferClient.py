# alice_client.py
import socket
import pickle
import base64
aes = __import__("2005118_aesencryption")
ellipticalKey = __import__("2005118_ecdh")

def aesEncryptFileBytes(byte_data, keystr):
    key = list(str(keystr))
    # Convert to base64 string
    b64_str = base64.b64encode(byte_data).decode('utf-8')
    # Encrypt the base64 string using AES CBC
    encrypted = aes.cbcEncrypt(b64_str, key)
    return encrypted

# File to send
input_file = "input.jpg"

# Establish connection to server
client = socket.socket()
client.connect(('localhost', 9999))

# Step 1: Perform ECDH key exchange
a, b, G, ka, AG, P = ellipticalKey.ecdh(128)
params = (a, b, G, AG, P)
client.send(pickle.dumps(params))
print("ALICE: Sent public keys to BOB")

# Step 2: Receive BOB's public key
data = client.recv(4096)
BG = pickle.loads(data)
print("ALICE: Received BOB's public key")

# Step 3: Compute shared key
shared_key_point = ellipticalKey.pointMul(ka, BG, a, P)
shared_key = shared_key_point[0]  # Use x-coordinate as AES key

# Step 4: Confirm readiness
client.send(b"ALICE is ready to send file")
_ = client.recv(1024)  # Wait for BOB's response

# Step 5: Read file and encrypt
with open(input_file, 'rb') as f:
    file_bytes = f.read()

encrypted_list = aesEncryptFileBytes(file_bytes, shared_key)

# Step 6: Send encrypted file
client.send(pickle.dumps(encrypted_list))
print("ALICE: Sent encrypted file")

client.close()
