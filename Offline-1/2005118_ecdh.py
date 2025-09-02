import random
import secrets
import time
from sympy import nextprime



def genLargePrime(bits):
    while True:
        p = secrets.randbits(bits)
        prime=nextprime(p)
        return prime

def singular(a,b,p):
    return (4*pow(a,3,p)+27*pow(b,2,p))%p==0

# from wikipedia
def pointOnCurve(a,b,p):
    while True:
        x=random.randint(1, p-1)
        ySq=(x **3 + a*x + b) % p
        if euler(ySq, p) == 1:
            y=tonelliShanks(ySq, p)
            if y!=-1:
                return (x,y)
def euler(a,p):
    if(a%p==0):
        return 0
    return pow(a, (p - 1) >> 1, p)

def tonelliShanks(n, p):
    temp=euler(n, p) #"a is not a quadratic residue mod p"
    if(temp==0):
        return 0
    elif(temp==p-1):
        return -1
    if p % 4 == 3:
        return pow(n, (p + 1) >> 2, p)
    s = 0
    q = p - 1
    while q % 2 == 0:
        s += 1
        q >>= 1
    z=p
    for i in range(2,p):
        if(euler(i,p)==p-1):
            z=i
            break
    m = s
    c=pow(z, q, p)
    x=pow(n, (q + 1) >> 1, p)
    t=pow(n, q, p)
    while True:
        if(t==0):
            return 0
        elif(t==1):
            return x
        else:
            i=m
            tt=t
            for j in range(1,m):
                tt=(tt*tt)%p
                if(tt==1):
                    i=j
                    break
            if(i==m):
                return -1
            b=pow(c,1<<(m-i-1),p)
            m=i
            c=(b**2)%p
            t=(t*c)%p
            x=(x*b)%p

def pointAdd(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    x1,y1=P
    x2,y2=Q
    if P==Q:
        m=(3*x1*x1+a)*pow(2*y1,-1,p)%p
    else:
        m=(y2-y1)*pow(x2-x1,-1,p)%p
    x3=(m*m-x1-x2)%p
    y3=(m*(x1-x3)-y1)%p
    return (x3,y3)
    
def pointMul(k, P, a, p):
    result=None
    addend=P
    while k:
        if k & 1:
            result=pointAdd(result, addend, a, p)
        addend=pointAdd(addend, addend, a, p)
        k>>=1
    return result
def ownKey(G,a,P):
    kb=secrets.randbelow(P)
    return kb,pointMul(kb,G,a,P)

def ecdh(bitsize):
    # random.seed(125)
    
    for i in range(1):
        P=genLargePrime(bitsize)
        a=random.randint(0, P-1)
        b=random.randint(0, P-1)
        while singular(a,b,P):
            a=random.randint(0, P)
            b=random.randint(0, P)
        while True:
            G=pointOnCurve(a,b,P)
            if pointAdd(G,G,a,P) is not None:
                break

        ka=secrets.randbelow(P)
        # kb=secrets.randbelow(P)

        A=pointMul(ka, G, a, P)

        # print(secB)
    return a,b,G,ka,A,P

# ecdh()
def timeCalc(len,iterations):
    random.seed(1234)
    P=genLargePrime(len)
    a=random.randint(0, P-1)
    b=random.randint(0, P-1)
    while singular(a,b,P):
        a=random.randint(0, P)
        b=random.randint(0, P)
    while True:
        G=pointOnCurve(a,b,P)
        if pointAdd(G,G,a,P) is not None:
            break
    ka=secrets.randbelow(P)
    kb=secrets.randbelow(P)

    tA,tB,tR=0,0,0

    for i in range(iterations):
        start=time.time_ns()
        A=pointMul(ka,G,a,P)
        end=time.time_ns()
        tA+=(end-start)

        start1=time.time_ns()
        B=pointMul(kb,G,a,P)
        end1=time.time_ns()
        tB+=(end1-start1)

        start2=time.time_ns()
        RA=pointMul(ka,B,a,P)
        end2=time.time_ns()
        tRa=(end2-start2)

        start3=time.time_ns()
        RB=pointMul(kb,A,a,P)
        end3=time.time_ns()
        tRb=(end3-start3)

        tR+=(tRa+tRb)/2

    tA/=(iterations* 10 ** 6)
    tB/=(iterations* 10 ** 6)
    tR/=(iterations* 10 ** 6)    

    return tA,tB,tR

