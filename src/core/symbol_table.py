class BinarySearchST:
    def __init__(self):
        self.keys_list = []
        self.vals_list = []

    def size(self):
        return len(self.keys_list)

    def is_empty(self):
        return len(self.keys_list) == 0

    def rank(self, key):
        lo = 0
        hi = len(self.keys_list) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if key < self.keys_list[mid]:
                hi = mid - 1
            elif key > self.keys_list[mid]:
                lo = mid + 1
            else:
                return mid
        return lo

    def get(self, key):
        if key is None or self.is_empty():
            return None
        i = self.rank(key)
        if i < len(self.keys_list) and self.keys_list[i] == key:
            return self.vals_list[i]
        return None

    def contains(self, key):
        return self.get(key) is not None
    
    def put(self, key, val):
        if key is None:
            raise ValueError("key cannot be None")
        if val is None:
            self.delete(key)
            return
        i = self.rank(key)
        if i < len(self.keys_list) and self.keys_list[i] == key:
            self.vals_list[i] = val
            return
        self.keys_list.insert(i, key)
        self.vals_list.insert(i, val)

    def delete(self, key):
        if key is None or self.is_empty():
            return
        i = self.rank(key)
        if i < len(self.keys_list) and self.keys_list[i] == key:
            self.keys_list.pop(i)
            self.vals_list.pop(i)

    def keys(self, lo=None, hi=None):
        if self.is_empty():
            return []
        if lo is None and hi is None:
            return list(self.keys_list)
        if lo > hi:
            return []
        start = self.rank(lo)
        end = self.rank(hi)
        result = self.keys_list[start:end]
        if end < len(self.keys_list) and self.keys_list[end] == hi:
            result.append(self.keys_list[end])
        return result