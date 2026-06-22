#!/usr/bin/env python3
import socket
import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import threading
import math
import time
from collections import deque

class LDS02ClientMapper:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.running = False
        
        # Настройки карты
        self.map_size = 10.0  # метры
        self.map_resolution = 0.05  # 5 см на пиксель
        self.map_size_pixels = int(self.map_size / self.map_resolution)
        
        # Инициализация карты
        self.zero_grid = np.zeros((self.map_size_pixels, self.map_size_pixels), dtype=np.float32)
        self.occupancy_grid = self.zero_grid
        
        # Позиция робота (фиксированная в центре)
        self.robot_x = 0.0
        self.robot_y = 0.0
        self.robot_theta = 0.0
        
        # Очередь для полученных данных
        self.received_data = deque(maxlen=100)
        self.latest_scan_data = None
        
        # Настройка графики
        self.fig, self.ax = plt.subplots(figsize=(10, 10))
        self.map_image = self.ax.imshow(self.occupancy_grid, 
                                       cmap='binary', 
                                       origin='lower',
                                       vmin=0, vmax=2)
        
        # Точки для визуализации
        self.scatter_points = None
        self.obstacle_points = []
        
        self.ax.set_xlabel('X (meters)')
        self.ax.set_ylabel('Y (meters)')
        self.ax.grid(True, alpha=0.3)
        
        # Статистика
        self.scan_count = 0
        self.last_update_time = time.time()
        self.connection_status = "Disconnected"
        self.last_scan_time = 0
    
    def world_to_map(self, x, y):
        """Преобразование мировых координат в координаты карты"""
        map_x = int((x + self.map_size/2) / self.map_resolution)
        map_y = int((y + self.map_size/2) / self.map_resolution)
        return np.clip(map_x, 0, self.map_size_pixels-1), np.clip(map_y, 0, self.map_size_pixels-1)
    
    def update_occupancy_grid(self, points):
        """Обновление карты на основе полученных данных"""
        if not points:
            return
        
        # Очищаем предыдущие точки препятствий
        self.obstacle_points = []
        
        for point in points:
            if 160 <= point['distance'] <= 8000:  # Валидное расстояние
                # Преобразуем в декартовы координаты
                angle_rad = math.radians(point['angle'])
                distance_m = point['distance'] / 1000.0
                
                obstacle_x = distance_m * math.cos(angle_rad)
                obstacle_y = distance_m * math.sin(angle_rad)
                
                # Сохраняем точки для визуализации
                self.obstacle_points.append((obstacle_x, obstacle_y))
                
                # Обновляем клетку препятствия
                obs_map_x, obs_map_y = self.world_to_map(obstacle_x, obstacle_y)
                if 0 <= obs_map_x < self.map_size_pixels and 0 <= obs_map_y < self.map_size_pixels:
                    self.occupancy_grid[obs_map_y, obs_map_x] = 2.0
    
    def clear_old_data(self):
        """Постепенное затухание старых данных"""
        # # Уменьшаем значения в occupancy grid для эффекта затухания
        self.occupancy_grid[self.occupancy_grid > 0] *= 0.95
        # Удаляем очень старые данные
        self.occupancy_grid[self.occupancy_grid < 0.1] = 0
        
        self.occupancy_grid = self.zero_grid
    def receive_data(self):
        """Получение данных от сервера"""
        reconnect_delay = 0.1  # seconds
        
        while self.running:
            try:
                print(f"Attempting to connect to {self.host}:{self.port}...")
                self.connection_status = "Connecting"
                
                self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.client_socket.settimeout(5.0)
                self.client_socket.connect((self.host, self.port))
                
                self.connection_status = "Connected"
                print(f"Connected to server {self.host}:{self.port}")
                
                buffer = ""
                while self.running:
                    try:
                        data = self.client_socket.recv(4096).decode('utf-8')
                        if not data:
                            print("Connection closed by server")
                            break
                        scan_data = json.loads(data)
                        self.received_data.append(scan_data)
                        self.latest_scan_data = scan_data
                        self.scan_count += 1
                        self.last_scan_time = time.time()
                        self.update_occupancy_grid(scan_data['points'])
                        
                    except socket.timeout:
                        continue
                    except (ConnectionResetError, BrokenPipeError):
                        print("Connection lost")
                        break
                    except Exception as e:
                        print(f"Receive error: {e}")
                        break
                        
            except ConnectionRefusedError:
                print(f"Connection refused. Retrying in {reconnect_delay} seconds...")
                self.connection_status = "Connection refused"
            except socket.timeout:
                print(f"Connection timeout. Retrying in {reconnect_delay} seconds...")
                self.connection_status = "Timeout"
            except Exception as e:
                print(f"Connection error: {e}")
                self.connection_status = f"Error: {str(e)}"
            
            # Закрываем сокет и ждем перед повторным подключением
            if hasattr(self, 'client_socket'):
                try: self.client_socket.close()
                except: pass
            
            if self.running: time.sleep(reconnect_delay)
    
    def update_plot(self, frame):
        """Обновление графика"""
        # Очищаем старые данные
        self.clear_old_data()
        
        # Обновление карты
        self.map_image.set_array(self.occupancy_grid)
        
        # Отрисовка точек препятствий
        if self.obstacle_points:
            obstacle_x = [p[0] for p in self.obstacle_points]
            obstacle_y = [p[1] for p in self.obstacle_points]
            
            # if hasattr(self, 'scatter_points'):
            #     self.scatter_points.
            
            self.scatter_points = self.ax.scatter(obstacle_x, obstacle_y, 
                                                s=20, c='red', alpha=0.7, 
                                                label='Obstacles')
        
        
        # Обновление легенды
        if not hasattr(self, 'legend_added'):
            self.ax.legend()
            self.legend_added = True
        
        return self.map_image,
    
    def run(self):
        """Запуск клиента"""
        self.running = True
        
        # Запуск потока получения данных
        receive_thread = threading.Thread(target=self.receive_data, daemon=True)
        receive_thread.start()
        
        print("LDS-02 Client Mapper started. Press Ctrl+C to stop.")
        print("Controls:")
        print("  I - Show scan info")
        print("  M - Save map")
        print("  Esc - Exit")
        
        # Запуск анимации
        ani = FuncAnimation(self.fig, self.update_plot, interval=100, blit=True, cache_frame_data=False)
        
        plt.show()
        
        self.running = False
        print("Client stopped.")

def main():
    try:
        mapper = LDS02ClientMapper(
            host='192.168.22.172',  # IP Raspberry Pi
            port=9999               # Порт сервера
        )
        mapper.run()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()