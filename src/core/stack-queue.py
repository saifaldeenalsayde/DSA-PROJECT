class Node:
    def __init__(self, item=None, next=None):
        self.item = item
        self.next = next


class Stack:
    def __init__(self):
        self.first = None

    def is_empty(self):
        return self.first is None

    def push(self, item):
        oldfirst = self.first
        self.first = Node()
        self.first.item = item
        self.first.next = oldfirst

    def pop(self):
        if self.is_empty():
            raise IndexError("Stack is empty")
        item = self.first.item
        self.first = self.first.next
        return item


class Queue:
    def __init__(self):
        self.first = None
        self.last = None

    def is_empty(self):
        return self.first is None

    def enqueue(self, item):
        oldlast = self.last
        self.last = Node()
        self.last.item = item
        self.last.next = None
        if self.is_empty():
            self.first = self.last
        else:
            oldlast.next = self.last

    def dequeue(self):
        if self.is_empty():
            raise IndexError("Queue is empty")
        item = self.first.item
        self.first = self.first.next
        if self.is_empty():
            self.last = None
        return item