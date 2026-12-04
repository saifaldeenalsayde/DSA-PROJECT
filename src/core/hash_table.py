class HashTable:
    def __init__(self, size=8):
        self.size = size
        self.count = 0
        self.buckets = []
        for i in range(self.size):
            self.buckets.append([])

    def _hash(self, key):
        k = str(key).strip().lower()
        h = hash(k)
        if h < 0:
            h = h * -1
        return h % self.size

    def resize(self, new_size):
        old_buckets = self.buckets
        self.size = new_size
        self.count = 0
        self.buckets = []
        for i in range(self.size):
            self.buckets.append([])

        for bucket in old_buckets:
            for k, v in bucket:
                self.put(k, v)

    def put(self, key, val):
        if key is None:
            return
        if val is None:
            self.delete(key)
            return

        if self.count >= 8 * self.size:
            self._resize(self.size * 2)

        idx = self._hash(key)
        clean_key = str(key).strip().lower()

        for i in range(len(self.buckets[idx])):
            k, v = self.buckets[idx][i]
            if str(k).strip().lower() == clean_key:
                self.buckets[idx][i] = (key, val)
                return

        self.buckets[idx].append((key, val))
        self.count = self.count + 1

    def get(self, key):
        if key is None:
            return None

        idx = self._hash(key)
        clean_key = str(key).strip().lower()

        for k, v in self.buckets[idx]:
            if str(k).strip().lower() == clean_key:
                return v
        return None

    def contains(self, key):
        if self.get(key) is not None:
            return True
        else:
            return False

    def delete(self, key):
        if key is None:
            return False

        idx = self._hash(key)
        clean_key = str(key).strip().lower()

        for i in range(len(self.buckets[idx])):
            k, v = self.buckets[idx][i]
            if str(k).strip().lower() == clean_key:
                self.buckets[idx].pop(i)
                self.count = self.count - 1
                if self.size > 8 and self.count <= 2 * self.size:
                    self._resize(self.size // 2)
                return True
        return False

    def size_of_table(self):
        return self.count

    def is_empty(self):
        if self.count == 0:
            return True
        else:
            return False

    def keys(self):
        all_keys = []
        for bucket in self.buckets:
            for k, v in bucket:
                all_keys.append(k)
        return all_keys