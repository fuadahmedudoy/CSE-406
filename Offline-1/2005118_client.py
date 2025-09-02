import socket
import pickle
aes = __import__("2005118_aesencryption")
ellipticalKey=__import__("2005118_ecdh")

def aesEncrypt(param,keystr):
    plaintext=''.join(str(num) for num in param)
    # key="Thats my Kung Fu"
    key=list(str(keystr))

    encrypted=aes.cbcEncrypt(plaintext,key)    
    return encrypted

# Client code
client = socket.socket()
client.connect(('localhost', 9999))

# Step 1: Prepare data (a, b, G, P, AG)

final=ellipticalKey.ecdh(128)

# print(final)
a, b, G, ka,AG,P = final
param=a,b,G,AG,P
data_to_send = pickle.dumps(param)  # Serialize the list
client.send(data_to_send)
print("Alice send her keys")

data=client.recv(1024)
BG=pickle.loads(data)
print("Alice recieved bob key")
key=ellipticalKey.pointMul(ka,BG,a,P)
s="Alice is ready to send data"
client.send(s.encode())
s=client.recv(1024)
msg=s.decode()
print(msg)

params = input("Enter data to send: ")  # Example values

final=aesEncrypt(params,key[0])
data_to_send = pickle.dumps(final)  # Serialize the list

client.send(data_to_send)
print("Alice sent data")

# print(key)
client.close()
