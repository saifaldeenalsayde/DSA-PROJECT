CUTOFF = 7
def length(a):
    count = 0
    for _ in a:
        count += 1
    return count

def less(v, w):
    return v < w

def exch(a, i, j):
    swap = a[i]
    a[i] = a[j]
    a[j] = swap

def insertion_sort(a, lo=0, hi=None):
    if hi is None:
        hi = length(a) - 1
    for i in range(lo, hi + 1):
        for j in range(i, lo, -1):
            if less(a[j], a[j - 1]):
                exch(a, j, j - 1)
            else:
                break

def merge(a, aux, lo, mid, hi):
    for k in range(lo, hi + 1):
        aux[k] = a[k]
    i = lo
    j = mid + 1
    for k in range(lo, hi + 1):
        if i > mid:
            a[k] = aux[j]
            j += 1
        elif j > hi:
            a[k] = aux[i]
            i += 1
        elif less(aux[j], aux[i]):
            a[k] = aux[j]
            j += 1
        else:
            a[k] = aux[i]
            i += 1

def sort(a, aux, lo, hi):
    if hi <= lo + CUTOFF - 1:
        insertion_sort(a, lo, hi)
        return
    mid = lo + (hi - lo) // 2
    sort(a, aux, lo, mid)
    sort(a, aux, mid + 1, hi)
    if not less(a[mid + 1], a[mid]):
        return
    merge(a, aux, lo, mid, hi)

def merge_sort(a):
    N = length(a)
    aux = [None] * N
    sort(a, aux, 0, N - 1)