# bob_server.py
import socket
import pickle
import base64
aes = __import__("2005118_aesencryption")
ellipticalKey = __import__("2005118_ecdh")

def aesDecryptToBytes(encrypted_list, keystr):
    key = list(str(keystr))
    _, decrypted_chars = aes.cbcDecrypt(encrypted_list, key)
    decrypted_str = ''.join(chr(x) for x in decrypted_chars)
    byte_data = base64.b64decode(decrypted_str.encode('utf-8'))
    return byte_data

# Output file path
output_file = "output.jpg"

server = socket.socket()
server.bind(('localhost', 9999))
server.listen(1)
print("BOB: Waiting for ALICE to connect...")

conn, addr = server.accept()
print("BOB: Connected with", addr)

# Step 1: Receive public parameters from ALICE
data = conn.recv(4096)
a, b, G, AG, P = pickle.loads(data)
print("BOB: Received ALICE's public key")

# Step 2: Generate own keys and send public part
kb, BG = ellipticalKey.ownKey(G, a, P)
conn.send(pickle.dumps(BG))
print("BOB: Sent public key to ALICE")

# Step 3: Compute shared key
shared_key_point = ellipticalKey.pointMul(kb, AG, a, P)
shared_key = shared_key_point[0]

# Step 4: Wait for readiness
_ = conn.recv(1024)
conn.send(b"BOB is ready to receive file")

# Step 5: Receive encrypted file
data = conn.recv(10_000_000)  # Handle large file
encrypted_list = pickle.loads(data)

# Step 6: Decrypt and write to file
file_bytes = aesDecryptToBytes(encrypted_list, shared_key)
with open(output_file, 'wb') as f:
    f.write(file_bytes)
print(f"BOB: File saved to {output_file}")

conn.close()
