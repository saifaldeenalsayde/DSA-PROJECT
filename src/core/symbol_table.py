class OrderedArrayST:
    def __init__(self, case_insensitive=True):
        self.keys_list = []
        self.vals_list = []
        self.case_insensitive = case_insensitive

    def _norm(self, key):
        s = str(key).strip()
        return s.lower() if self.case_insensitive else s

    def is_empty(self):
        return len(self.keys_list) == 0

    def size(self):
        return len(self.keys_list)

    def rank(self, key):
        target = self._norm(key)
        lo = 0
        hi = len(self.keys_list) - 1

        while lo <= hi:
            mid = lo + (hi - lo) // 2
            mid_key = self._norm(self.keys_list[mid])

            if target < mid_key:
                hi = mid - 1
            elif target > mid_key:
                lo = mid + 1
            else:
                return mid

        return lo

    def get(self, key):
        if self.is_empty():
            return None

        i = self.rank(key)
        if i < len(self.keys_list) and self._norm(self.keys_list[i]) == self._norm(key):
            return self.vals_list[i]
        return None

    def contains(self, key):
        return self.get(key) is not None

    def put(self, key, val):
        if val is None:
            self.delete(key)
            return

        i = self.rank(key)

        if i < len(self.keys_list) and self._norm(self.keys_list[i]) == self._norm(key):
            self.keys_list[i] = key
            self.vals_list[i] = val
            return

        self.keys_list.insert(i, key)
        self.vals_list.insert(i, val)

    def delete(self, key):
        if self.is_empty():
            return False

        i = self.rank(key)
        if i < len(self.keys_list) and self._norm(self.keys_list[i]) == self._norm(key):
            self.keys_list.pop(i)
            self.vals_list.pop(i)
            return True
        return False

    def min(self):
        return None if self.is_empty() else self.keys_list[0]

    def max(self):
        return None if self.is_empty() else self.keys_list[-1]

    def floor(self, key):
        i = self.rank(key)
        if i < len(self.keys_list) and self._norm(self.keys_list[i]) == self._norm(key):
            return self.keys_list[i]
        return None if i == 0 else self.keys_list[i - 1]

    def ceiling(self, key):
        i = self.rank(key)
        return None if i == len(self.keys_list) else self.keys_list[i]

    def keys(self):
        return list(self.keys_list)

