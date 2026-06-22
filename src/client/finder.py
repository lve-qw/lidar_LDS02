import numpy as np
from collections import deque

class Finder():
    def __init__(self, size):
        self.maxlen = 20
        self.grid_deque = deque(maxlen=self.maxlen)
        self.const_grid = np.zeros((size, size))
        
    def set_cur_grid_matrix(self, cur_grid_matrix):
        self.cur_grid_matrix = cur_grid_matrix
        self.grid_deque.append(cur_grid_matrix)
        if len(self.grid_deque) != self.maxlen:
            self.const_grid+=cur_grid_matrix
            self.const_grid[self.const_grid > 2] = 2.0
        else: 
            self.updade_const_grid()
            
    def updade_const_grid(self):
        self.const_grid += sum(self.grid_deque)
        self.const_grid[self.const_grid > 2] = 2.0