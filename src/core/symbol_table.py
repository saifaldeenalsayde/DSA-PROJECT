class BinarySearchST:
    def __init__(self, capacity=2):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.keys_list = []
        self.vals_list = []
        self.capacity = capacity

    def _resize(self, new_capacity):
        self.capacity = new_capacity

    def size(self):
        return len(self.keys_list)

    def is_empty(self):
        if len(self.keys_list) == 0:
            return True
        else:
            return False

    def contains(self, key):
        if key is None:
            raise ValueError("argument to contains() is None")
        value = self.get(key)
        if value is not None:
            return True
        else:
            return False

    def get(self, key):
        if key is None:
            raise ValueError("argument to get() is None")
        if self.is_empty():
            return None

        i = self.rank(key)
        if i < len(self.keys_list):
            if self.keys_list[i] == key:
                return self.vals_list[i]
        return None

    def rank(self, key):
        if key is None:
            raise ValueError("argument to rank() is None")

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

    def put(self, key, val):
        if key is None:
            raise ValueError("first argument to put() is None")

        if val is None:
            self.delete(key)
            return

        i = self.rank(key)

        if i < len(self.keys_list):
            if self.keys_list[i] == key:
                self.vals_list[i] = val
                return

        if len(self.keys_list) == self.capacity:
            self._resize(self.capacity * 2)

        self.keys_list.insert(i, key)
        self.vals_list.insert(i, val)

    def delete(self, key):
        if key is None:
            raise ValueError("argument to delete() is None")
        if self.is_empty():
            return

        i = self.rank(key)

        if i == len(self.keys_list):
            return
        if self.keys_list[i] != key:
            return

        self.keys_list.pop(i)
        self.vals_list.pop(i)

        current_len = len(self.keys_list)
        quarter_cap = self.capacity // 4
        half_cap = self.capacity // 2

        if current_len > 0:
            if current_len == quarter_cap:
                if half_cap >= 2:
                    self._resize(half_cap)

    def delete_min(self):
        if self.is_empty():
            raise IndexError("Symbol table underflow error")
        smallest = self.min()
        self.delete(smallest)

    def delete_max(self):
        if self.is_empty():
            raise IndexError("Symbol table underflow error")
        largest = self.max()
        self.delete(largest)

    def min(self):
        if self.is_empty():
            raise IndexError("called min() with empty symbol table")
        
        return self.keys_list[0]

    def max(self):
        if self.is_empty():
            raise IndexError("called max() with empty symbol table")
        
        last_index = len(self.keys_list) - 1
        return self.keys_list[last_index]

    def select(self, k):
        if k < 0 or k >= self.size():
            raise ValueError("called select() with invalid argument: " + str(k))
        
        return self.keys_list[k]

    def floor(self, key):
        if key is None:
            raise ValueError("argument to floor() is None")
        if self.is_empty():
            raise IndexError("argument to floor() is too small")

        i = self.rank(key)
        if i < len(self.keys_list):
            if self.keys_list[i] == key:
                return self.keys_list[i]
        if i == 0:
            raise IndexError("argument to floor() is too small")
        
        return self.keys_list[i - 1]

    def ceiling(self, key):
        if key is None:
            raise ValueError("argument to ceiling() is None")
        if self.is_empty():
            raise IndexError("argument to ceiling() is too large")

        i = self.rank(key)
        if i == len(self.keys_list):
            raise IndexError("argument to ceiling() is too large")
        
        return self.keys_list[i]

    def size_range(self, lo, hi):
        if lo is None:
            raise ValueError("first argument to size_range() is None")
        if hi is None:
            raise ValueError("second argument to size_range() is None")

        if lo > hi:
            return 0

        count_in_range = self.rank(hi) - self.rank(lo)
        if self.contains(hi):
            count_in_range = count_in_range + 1
        return count_in_range

    def keys(self, lo=None, hi=None):
        if self.is_empty():
            return []

        if lo is None and hi is None:
            lo = self.min()
            hi = self.max()
        elif lo is None or hi is None:
            raise ValueError("both lo and hi must be provided or neither")

        if lo > hi:
            return []

        result = []
        start_idx = self.rank(lo)
        end_idx = self.rank(hi)

        i = start_idx
        while i < end_idx:
            result.append(self.keys_list[i])
            i = i + 1

        if self.contains(hi):
            hi_idx = self.rank(hi)
            result.append(self.keys_list[hi_idx])

        return result

