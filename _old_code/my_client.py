#!/usr/bin/env python3
import socket
from collections import deque
import time
import json
import threading
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

class Mapper:
    def __init__(self) -> None:
        map_size = 10.0  # метры
        map_resolution = 0.05  # 5 см на пиксель
        self.pixels_size = int(map_size / map_resolution)
        self.grid = np.zeros((self.pixels_size, self.pixels_size), dtype=np.float32)
        
        # Инициализация графика
        plt.ion()  # Включаем интерактивный режим
        self.fig, self.ax = plt.subplots(figsize=(10, 10))
        self.img = self.ax.imshow(self.grid, 
                                cmap='viridis', 
                                origin='lower',
                                vmin=0, 
                                vmax=1,
                                interpolation='nearest')
        plt.colorbar(self.img, ax=self.ax)
        plt.tight_layout()
        
        self.lock = threading.Lock()
    
    def clear_old_data(self):
        """Постепенное затухание старых данных"""
        self.grid[self.grid > 0] *= 0.95
        self.grid[self.grid < 0.1] = 0
    
    def update_plot(self):
        """Визуализация карты с использованием matplotlib"""
        try:
            with self.lock:
                self.img.set_data(self.grid)
            self.fig.canvas.draw()
            plt.pause(0.01)  # Короткая пауза для обновления
        except Exception as e:
            print(f"Error updating plot: {e}")
        
    
    def update_matrix(self, points):
        for point in points:
            distance = point['distance']
            if 150 <= distance <= 8000:
                angle = np.deg2rad(point["angle"])
                x = int(np.cos(angle)*distance/1000)
                y = int(np.sin(angle)*distance/1000)
                self.grid[x][y] = point["confidence"]/100
        self.update_plot()
        
    
class Client:
    def __init__(self, host, port=9999):
        self.host = host
        self.port = port
        self.running = False
        self.connection_status = "Disconnected"
        self.received_data = deque(maxlen=100)
        self.latest_scan_data = None
        self.mapper = Mapper()
        
    def receive_data(self):
        """Получение данных от сервера"""
        reconnect_delay = 1.0  # seconds
        
        while self.running:
            
            try:
                # Создаем новый сокет для каждого подключения
                print(f"Attempting to connect to {self.host}:{self.port}...")
                self.connection_status = "Connecting"
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.settimeout(5.0)
                client_socket.connect((self.host, self.port))
                self.connection_status = "Connected"

                while self.running:
                    data = client_socket.recv(4096).decode('utf-8')
                    if not data:
                        break
                    print(data)
                    scan_data = json.loads(data)
                    self.latest_scan_data = scan_data
                    # self.mapper.update_matrix(scan_data["points"])
                    print(scan_data)
                    
            except ConnectionRefusedError:
                print(f"Connection refused. Retrying in {reconnect_delay} seconds...")
                self.connection_status = "Connection refused"
            except socket.timeout:
                print(f"Connection timeout. Retrying in {reconnect_delay} seconds...")
                self.connection_status = "Timeout"
            except Exception as e:
                print(f"Connection error: {e}")
                self.connection_status = f"Error: {str(e)}"
            finally:
                # Всегда закрываем сокет при выходе
                try:
                    client_socket.close()
                except:
                    pass
            
            if self.running:
                time.sleep(reconnect_delay)
    
    def start(self):
        """Запуск клиента"""
        self.running = True
        receive_thread = threading.Thread(target=self.receive_data, daemon=True)
        receive_thread.start()

    
    def stop(self):
        """Остановка клиента"""
        self.running = False


# def main():
#     client = Client(host='192.168.20.140', port=9999)
    
#     try:
#         client.start()
#     except KeyboardInterrupt:
#         print("\nStopping client...")
#     finally:
#         client.stop()

# Добавьте в конец __main__
def main():
    # Тестовые данные для проверки
    test_points = [
        {"distance": 1000, "angle": 0, "confidence": 80},
        {"distance": 1500, "angle": 45, "confidence": 90},
        {"distance": 2000, "angle": 90, "confidence": 70}
    ]
    
    client = Client(host='192.168.20.140', port=9999)
    client.mapper.update_matrix(test_points)
    client.mapper.update_plot()
    
    print("Test completed. Close the plot window to exit.")
    plt.show()

if __name__ == "__main__":
    main()