import json

class STNode:
    def __init__(self, key=None, value=None, next=None):
        self.key = key
        self.value = value
        self.next = next


class LocationSymbolTable:
    def __init__(self):
        self.first = None
        self.size = 0

    def _normalize_name(self, name):
        return str(name).strip().lower()

    def is_empty(self):
        return self.first is None

    def __len__(self):
        return self.size

    def put(self, name, location_data):
        norm_key = self._normalize_name(name)
        current = self.first

        while current is not None:
            if self._normalize_name(current.key) == norm_key:
                current.key = name
                current.value = location_data
                return
            current = current.next

        old_first = self.first
        self.first = STNode(name, location_data, old_first)
        self.size += 1

    def get(self, name):
        norm_key = self._normalize_name(name)
        current = self.first

        while current is not None:
            if self._normalize_name(current.key) == norm_key:
                return current.value
            current = current.next

        return None

    def contains(self, name):
        return self.get(name) is not None

    def delete(self, name):
        norm_key = self._normalize_name(name)
        prev = None
        current = self.first

        while current is not None:
            if self._normalize_name(current.key) == norm_key:
                if prev is None:
                    self.first = current.next
                else:
                    prev.next = current.next
                self.size -= 1
                return True
            prev = current
            current = current.next

        return False

    def keys(self):
        result = []
        current = self.first
        while current is not None:
            result.append(current.key)
            current = current.next
        return result

    def values(self):
        result = []
        current = self.first
        while current is not None:
            result.append(current.value)
            current = current.next
        return result

