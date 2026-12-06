
def a(x):
    return b(x)

def b(x):
    return a(x)

def run():
    return a(1)
