import socket
import json
import numpy as np
import time
import threading

import matplotlib.pyplot as plt

class LDS02SimpleClient:
    def __init__(self, host='192.168.22.29', port=9999):
        self.host = host
        self.port = port
        self.running = False
        
        # Настройка матрицы
        self.matrix_size = 360
        self.max_distance = 4000
        self.distance_matrix = np.zeros((self.matrix_size, self.max_distance), dtype=np.float32)
        self.last_update = time.time()
    
    def connect_to_server(self):
        """Подключение к серверу"""
        try:
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.connect((self.host, self.port))
            print(f"Connected to server {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"Error connecting to server: {e}")
            return False
    
    def receive_data(self):
        """Получение и обработка данных"""
        buffer = ""
        while self.running:
            try:
                data = self.client_socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                buffer += data
                
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    if line.strip():
                        try:
                            json_data = json.loads(line)
                            self.update_matrix(json_data)
                        except json.JSONDecodeError:
                            continue
            
            except Exception as e:
                print(f"Error: {e}")
                break
    
    def update_matrix(self, data):
        """Обновление матрицы на основе полученных данных"""
        points = data.get('points', [])
        
        for point in points:
            angle = int(round(point.get('angle', 0)))
            distance = point.get('distance', 0)
            
            angle_idx = angle % self.matrix_size
            
            if 0 <= distance < self.max_distance:
                self.distance_matrix[angle_idx, distance] = distance
        
        # Периодический вывод информации
        current_time = time.time()
        if current_time - self.last_update > 1.0:  # Каждую секунду
            self.last_update = current_time
            non_zero_count = np.count_nonzero(self.distance_matrix)
            print(f"Matrix filled: {non_zero_count}/{self.matrix_size * self.max_distance} points")
    
    def get_matrix(self):
        """Получение текущей матрицы"""
        return self.distance_matrix.copy()
    
    def start(self):
        """Запуск клиента"""
        if not self.connect_to_server():
            print("conn err")
            return
        
        self.running = True
        
        receive_thread = threading.Thread(target=self.receive_data, daemon=True)
        receive_thread.start()
        
        print("Simple client started. Press Ctrl+C to stop.")
        
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
        finally:
            self.stop()
    
    def stop(self):
        """Остановка клиента"""
        self.running = False
        try:
            self.client_socket.close()
        except:
            pass
        print("Client stopped.")

# Пример использования
if __name__ == "__main__":
    client = LDS02SimpleClient()
    client.start()
    
    
    
    
    # После остановки можно получить финальную матрицу
    final_matrix = client.get_matrix()
    print(f"Final matrix shape: {final_matrix.shape}")
    plt.imshow(final_matrix, cmap='viridis') # 'viridis' is a colormap
    plt.show()
    print(f"Non-zero elements: {np.count_nonzero(final_matrix)}")