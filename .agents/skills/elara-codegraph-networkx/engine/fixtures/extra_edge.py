
def a(x):
    y = b(x)
    return c(y)

def b(x):
    return c(x)

def c(x):
    return x

def run():
    return a(1)
