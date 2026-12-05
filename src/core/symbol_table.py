class OrderedArrayST:
    def __init__(self):
        self.keys_list = []
        self.vals_list = []

    def clean(self, key):
        return str(key).strip().lower()

    def is_empty(self):
        if len(self.keys_list) == 0:
            return True
        else:
            return False

    def size(self):
        return len(self.keys_list)

    def rank(self, key):
        target = self.clean(key)
        lo = 0
        hi = len(self.keys_list) - 1

        while lo <= hi:
            mid = (lo + hi) // 2
            mid_key = self.clean(self.keys_list[mid])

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
        if i < len(self.keys_list):
            if self.clean(self.keys_list[i]) == self.clean(key):
                return self.vals_list[i]

        return None

    def contains(self, key):
        if self.get(key) is not None:
            return True
        else:
            return False

    def put(self, key, val):
        if key is None:
            return
        
        if val is None:
            self.delete(key)
            return

        i = self.rank(key)

        if i < len(self.keys_list):
            if self.clean(self.keys_list[i]) == self.clean(key):
                self.keys_list[i] = key
                self.vals_list[i] = val
                return

        self.keys_list.insert(i, key)
        self.vals_list.insert(i, val)

    def delete(self, key):
        if self.is_empty():
            return False

        i = self.rank(key)
        if i < len(self.keys_list):
            if self.clean(self.keys_list[i]) == self.clean(key):
                self.keys_list.pop(i)
                self.vals_list.pop(i)
                return True

        return False

    def min(self):
        if self.is_empty():
            return None
        
        return self.keys_list[0]

    def max(self):
        if self.is_empty():
            return None
        
        last_index = len(self.keys_list) - 1
        return self.keys_list[last_index]

    def floor(self, key):
        if self.is_empty():
            return None

        i = self.rank(key)
        if i < len(self.keys_list):
            if self.clean(self.keys_list[i]) == self.clean(key):
                return self.keys_list[i]

        if i == 0:
            return None
        
        return self.keys_list[i - 1]

    def ceiling(self, key):
        if self.is_empty():
            return None

        i = self.rank(key)
        if i == len(self.keys_list):
            return None
        
        return self.keys_list[i]

    def keys(self):
        result = []
        for k in self.keys_list:
            result.append(k)

        return result

