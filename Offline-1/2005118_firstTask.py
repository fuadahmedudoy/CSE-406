import importlib

aes = importlib.import_module("2005118_aesencryption")

import time
def main():
    key = aes.get_key()
    # hex_key = [ord(c) for c in key]
    
    startTime=time.time() *1000
    aes.keySchedule(key)
    endTime=time.time()*1000
    keySchedulingTime=endTime-startTime

    plaintext = aes.get_plaintext()
    padded_plaintext = aes.pad_plaintext(plaintext)
    # hex_plaintext = [ord(c) for c in padded_plaintext]

    startTime=time.time() *1000
    encrypted = aes.cbcEncrypt(plaintext, key)
    endTime=time.time() *1000
    encryptionTime=endTime-startTime

    print()
    print("Ciphered Text:")
    print("In HEX:", " ".join(hex(b)[2:] for b in encrypted))
    print("In ASCII:","".join(chr(b) for b in encrypted))
    
    startTime=time.time() *1000
    text,decrypted = aes.cbcDecrypt(encrypted, key)
    endTime=time.time() *1000
    decryptionTime=endTime-startTime

    print()
    print("Deciphered Text:")
    print("Before Unpadding:")
    print("In HEX:", " ".join(hex(b)[2:] for b in text))
    print("In ASCII:","".join(chr(b) for b in text))
    print("After Unpadding:")
    print("In HEX:", " ".join(hex(b)[2:] for b in decrypted))
    print("In ASCII:", ''.join(chr(b) for b in decrypted))

    print()
    
    print("Execution Time Details:")
    print("Key Schedule Time: ",keySchedulingTime," ms")
    print("Encryption time: ",encryptionTime," ms")
    print("Decryption time: ",decryptionTime," ms")
main()