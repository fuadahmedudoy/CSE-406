ellipticalKey=__import__("2005118_ecdh")


def table():
    keys = [128, 192, 256]
    print("  k   |   A (ms)   |   B (ms)   |   R (ms)  ")
    print("-------------------------------------------")

    for k in keys:
        A, B, R = ellipticalKey.timeCalc(k, 5)
        print(f"{k:^5} | {A:^10.2f} | {B:^10.2f} | {R:^10.2f}")
    
table()