import threading
from collections import deque
import socket
import json
import time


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