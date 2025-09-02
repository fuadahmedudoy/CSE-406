import socket
import pickle
aes = __import__("2005118_aesencryption")
ellipticalKey=__import__("2005118_ecdh")

def aesDecrypt(params,keystr):
    key=list(str(keystr))
    unpad,decrypted=aes.cbcDecrypt(params,key)
    
    recovered_str = ''.join(chr(x) for x in decrypted)  # "3,7,5,23,15"
   
    return recovered_str

# Server code
server = socket.socket()
server.bind(('localhost', 9999))
server.listen(1)
print("BOB: Waiting for ALICE to connect...")
conn, addr = server.accept()
print("BOB: Connected with", addr)

# Step 1: Receive serialized data (pickle)
data = conn.recv(1024)  # Receive data
params = pickle.loads(data)  # Deserialize the data

a, b, G,  AG,P = params
print(f"BOB: Extracted values a, b, G, P, AG")


kb,BG=ellipticalKey.ownKey(G,a,P)
dataToSend=pickle.dumps(BG)
conn.send(dataToSend)
print("Bob send his private key")
key=ellipticalKey.pointMul(kb,AG,a,P)

s=conn.recv(1024)
msg=s.decode()
print(msg)
s="Bob is ready to receive data"
conn.send(s.encode())

datas = conn.recv(1024)  # Receive data
parameter = pickle.loads(datas)
# print(parameter)
param=aesDecrypt(parameter,key[0])

print(f"BOB: Received data: {param}")

conn.close()
