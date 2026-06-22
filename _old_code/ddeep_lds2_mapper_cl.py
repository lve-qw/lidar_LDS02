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
import cv2

class LDS02Client:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.running = False
        
        # Очередь для полученных данных
        self.received_data = deque(maxlen=100)
        self.latest_scan_data = None
        
        # Статистика
        self.scan_count = 0
        self.connection_status = "Disconnected"
        self.last_scan_time = 0
        
        # Callback для обработки данных
        self.data_callback = None
        self.client_socket = None

    def set_data_callback(self, callback):
        """Установка callback-функции для обработки полученных данных"""
        self.data_callback = callback

    def receive_data(self):
        """Получение данных от сервера"""
        reconnect_delay = 1.0  # Increased from 0.1 to 1.0 seconds to reduce connection attempts
        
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
                            
                        # Handle partial JSON data
                        buffer += data
                        while '\n' in buffer:
                            line, buffer = buffer.split('\n', 1)
                            if line.strip():
                                try:
                                    scan_data = json.loads(line)
                                    self.received_data.append(scan_data)
                                    self.latest_scan_data = scan_data
                                    self.scan_count += 1
                                    self.last_scan_time = time.time()
                                    
                                    # Вызываем callback если установлен
                                    if self.data_callback:
                                        self.data_callback(scan_data)
                                        
                                except json.JSONDecodeError as e:
                                    print(f"JSON decode error: {e}")
                                    continue
                                    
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
            if self.client_socket:
                try: 
                    self.client_socket.close()
                    self.client_socket = None
                except: 
                    pass
            
            if self.running: 
                time.sleep(reconnect_delay)

    def start(self):
        """Запуск клиента"""
        self.running = True
        receive_thread = threading.Thread(target=self.receive_data, daemon=True)
        receive_thread.start()
        print("LDS-02 Client started.")

    def stop(self):
        """Остановка клиента"""
        self.running = False
        if self.client_socket:
            try: 
                self.client_socket.close()
                self.client_socket = None
            except: 
                pass
        print("LDS-02 Client stopped.")

class Mapper:
    def __init__(self, map_size=10.0, map_resolution=0.05):
        self.running = False
        
        # Настройки карты
        self.map_size = map_size  # метры
        self.map_resolution = map_resolution  # 5 см на пиксель
        self.map_size_pixels = int(self.map_size / self.map_resolution)
        
        # Инициализация карты
        self.zero_grid = np.zeros((self.map_size_pixels, self.map_size_pixels), dtype=np.float32)
        self.occupancy_grid = self.zero_grid.copy()
        
        # Позиция робота (фиксированная в центре)
        self.robot_x = 0.0
        self.robot_y = 0.0
        self.robot_theta = 0.0
        
        # Данные для визуализации
        self.obstacle_points = []
        
        # Настройка графики
        self.fig, (self.ax1, self.ax2) = plt.subplots(1, 2, figsize=(12, 6))
        
        # Initialize images with proper extent
        extent = [-self.map_size/2, self.map_size/2, -self.map_size/2, self.map_size/2]
        self.map_image = self.ax1.imshow(self.occupancy_grid, 
                                       cmap='binary', 
                                       origin='lower',
                                       vmin=0, vmax=2,
                                       extent=extent)
        self.grid2 = self.ax2.imshow(self.occupancy_grid, 
                                     cmap='gray', 
                                     interpolation='nearest', 
                                     origin='lower', 
                                     vmin=0, vmax=2,
                                     extent=extent)

        
        # Точки для визуализации
        self.scatter_points = None
        
        self.ax1.set_xlabel('X (meters)')
        self.ax1.set_ylabel('Y (meters)')
        self.ax1.set_title('Obstacle Points')
        self.ax1.grid(True, alpha=0.3)
        
        self.ax2.set_xlabel('X (meters)')
        self.ax2.set_ylabel('Y (meters)')
        self.ax2.set_title('Occupancy Grid with Lines')
        self.ax2.grid(True, alpha=0.3)
        
        # Статистика
        self.last_update_time = time.time()
        self.legend_added = False
        
        # Thread safety
        self.lock = threading.Lock()
    
    def preprocess_matrix(self, matrix):
        """
        Предобработка матрицы для улучшения детектирования линий
        """
        # Normalize matrix to 0-255 range
        if matrix.max() > 0:
            img = (matrix / matrix.max() * 255).astype(np.uint8)
        else:
            img = np.zeros_like(matrix, dtype=np.uint8)
        
        # Морфологические операции для улучшения линий
        kernel = np.ones((3,3), np.uint8)
        img_processed = cv2.morphologyEx(img, cv2.MORPH_CLOSE, kernel)
        
        return img_processed
    
    def find_lines_in_matrix(self, matrix):
        """
        Находит линии в бинарной матрице с помощью преобразования Хафа
        
        Args:
            matrix: бинарная матрица (numpy array)
        
        Returns:
            list: список найденных линий в формате [x1, y1, x2, y2]
        """
        img = self.preprocess_matrix(matrix)
        
        # Skip if image is mostly empty
        if img.max() < 50:
            return []
            
        edges = cv2.Canny(img, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 
                            rho=1, 
                            theta=np.pi/180, 
                            threshold=25,  # Reduced threshold for better detection
                            minLineLength=10,  # Increased minimum length
                            maxLineGap=5)     # Increased gap

        detected_lines = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0] # type: ignore
                detected_lines.append([x1, y1, x2, y2])
        
        return detected_lines

    def world_to_map(self, x, y):
        """Преобразование мировых координат в координаты карты"""
        map_x = int((x + self.map_size/2) / self.map_resolution)
        map_y = int((y + self.map_size/2) / self.map_resolution)
        return np.clip(map_x, 0, self.map_size_pixels-1), np.clip(map_y, 0, self.map_size_pixels-1)

    def process_scan_data(self, scan_data):
        """Обработка данных сканирования и обновление карты"""
        points = scan_data.get('points', [])
        if not points:
            return
        
        # Thread-safe update
        with self.lock:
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
        # Уменьшаем значения в occupancy grid для эффекта затухания
        self.occupancy_grid[self.occupancy_grid > 0] *= 0.95
        # Удаляем очень старые данные
        self.occupancy_grid[self.occupancy_grid < 0.1] = 0
        
    def create_line_visualization(self, matrix, lines):
        """
        Создает визуализацию с обнаруженными линиями
        """
        # Создаем копию матрицы для визуализации
        vis_matrix = matrix.copy()
        
        # Создаем цветное изображение для линий
        line_vis = np.zeros((self.map_size_pixels, self.map_size_pixels, 3))
        
        # Normalize matrix for display
        if vis_matrix.max() > 0:
            normalized_matrix = vis_matrix / vis_matrix.max()
        else:
            normalized_matrix = vis_matrix
            
        line_vis[:,:,0] = normalized_matrix  # Красный канал - исходные точки
        line_vis[:,:,1] = normalized_matrix  # Зеленый канал - исходные точки
        line_vis[:,:,2] = normalized_matrix  # Синий канал - исходные точки
        
        # Рисуем линии поверх
        for line in lines:
            x1, y1, x2, y2 = line
            # Используем алгоритм Брезенхема для рисования линии
            rr, cc = self.draw_line(y1, x1, y2, x2)
            # Ограничиваем координаты размерами матрицы
            valid = (rr >= 0) & (rr < self.map_size_pixels) & (cc >= 0) & (cc < self.map_size_pixels)
            rr, cc = rr[valid], cc[valid]
            # Рисуем зеленые линии
            if len(rr) > 0:
                line_vis[rr, cc, 0] = 0  # Красный = 0
                line_vis[rr, cc, 1] = 1  # Зеленый = 1
                line_vis[rr, cc, 2] = 0  # Синий = 0
                
        return line_vis

    def draw_line(self, y0, x0, y1, x1):
        """
        Алгоритм Брезенхема для рисования линии
        """
        points = []
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        x, y = x0, y0
        sx = -1 if x0 > x1 else 1
        sy = -1 if y0 > y1 else 1
        
        if dx > dy:
            err = dx / 2.0
            while x != x1:
                points.append((int(y), int(x)))
                err -= dy
                if err < 0:
                    y += sy
                    err += dx
                x += sx
        else:
            err = dy / 2.0
            while y != y1:
                points.append((int(y), int(x)))
                err -= dx
                if err < 0:
                    x += sx
                    err += dy
                y += sy
        points.append((int(y), int(x)))
        
        if points:
            rows, cols = zip(*points)
            return np.array(rows), np.array(cols)
        return np.array([]), np.array([])
    
    def update_plot(self, frame):
        """Обновление графика"""
        # Thread-safe access to data
        with self.lock:
            # Очищаем старые данные
            self.clear_old_data()
            
            # Обновление карты
            current_lines = self.find_lines_in_matrix(self.occupancy_grid)
            
            # Update left plot (obstacle points)
            self.map_image.set_array(self.occupancy_grid)
            
            # Update right plot (line visualization)
            if current_lines:
                line_visualization = self.create_line_visualization(self.occupancy_grid, current_lines)
                self.grid2.set_array(line_visualization)
            else:
                # Если линии не найдены, показываем исходную матрицу
                if self.occupancy_grid.max() > 0:
                    normalized_grid = self.occupancy_grid / self.occupancy_grid.max()
                else:
                    normalized_grid = self.occupancy_grid
                self.grid2.set_array(normalized_grid)
                
            # Очищаем предыдущие точки
            if self.scatter_points:
                self.scatter_points.remove()
                self.scatter_points = None
            
            # Отрисовка точек препятствий
            if self.obstacle_points:
                obstacle_x = [p[0] for p in self.obstacle_points]
                obstacle_y = [p[1] for p in self.obstacle_points]
                
                self.scatter_points = self.ax1.scatter(obstacle_x, obstacle_y, 
                                                    s=20, c='red', alpha=0.7, 
                                                    label='Obstacles')
            
            # Обновление легенды
            if not self.legend_added and self.scatter_points:
                self.ax1.legend()
                self.legend_added = True
        
        return self.map_image, self.grid2

    def run(self):
        """Запуск маппера"""
        self.running = True
        
        # Запуск анимации
        ani = FuncAnimation(self.fig, self.update_plot, interval=100, blit=False, cache_frame_data=False)
        
        plt.tight_layout()
        plt.show()
        
        self.running = False
        print("Mapper stopped.")

class LDS02ClientMapper:
    def __init__(self, host, port):
        self.client = LDS02Client(host, port)
        self.mapper = Mapper()
        
        # Связываем клиент и маппер
        self.client.set_data_callback(self.mapper.process_scan_data)

    def run(self):
        """Запуск клиента и маппера"""
        try:
            self.client.start()
            self.mapper.run()
        except KeyboardInterrupt:
            print("Interrupted by user")
        finally:
            self.client.stop()

def main():
    try:
        client_mapper = LDS02ClientMapper(
            host='192.168.0.31',  # IP Raspberry Pi
            port=9999               # Порт сервера
        )
        client_mapper.run()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()