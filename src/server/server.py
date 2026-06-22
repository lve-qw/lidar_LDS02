#!/usr/bin/env python3
import serial
import struct
import socket
import json
import time
import threading

running = False

def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
    s.close()
    return ip

class LDS02:
    def __init__(self, serial_port):
        self.serial_port = serial_port
        
        # Настройка последовательного порта
        try:
            self.ser = serial.Serial(serial_port, 115200, timeout=1)
            print(f"Connected to LDS-02 on {serial_port}")
        except Exception as e:
            print(f"Error opening serial port {serial_port}: {e}")
            raise
        print("LDS02 connected")
        
    def read_lds_data(self):
        """Чтение данных с LDS-02"""
        global running
        packet_size = 47
        points_per_packet = 12
        if running: print("[LDS02] - start reader")
        while running:
            try:
                # Поиск начала пакета
                if self.ser.read(1) == b'\x54' and self.ser.read(1) == b'\x2C':
                    packet = self.ser.read(45)
                    if len(packet) == 45:
                        full_packet = b'\x54\x2C' + packet
                        
                        # Парсинг пакета
                        start_angle = struct.unpack('<H', full_packet[4:6])[0] / 100.0
                        end_angle = struct.unpack('<H', full_packet[42:44])[0] / 100.0
                        timestamp = struct.unpack('<H', full_packet[44:46])[0]
                        
                        points = []
                        data_offset = 6
                        
                        for i in range(points_per_packet):
                            distance = struct.unpack('<H', full_packet[data_offset:data_offset+2])[0]
                            confidence = full_packet[data_offset+2]
                            data_offset += 3
                            
                            current_angle = start_angle + (i * (end_angle - start_angle) / (points_per_packet - 1))
                            current_angle %= 360.0
                            
                            points.append({
                                "angle": round(current_angle, 2),
                                "distance": distance,
                                "confidence": confidence
                            })
                        
                        # Сохраняем данные для отправки клиентам
                        self.latest_data = {
                            "timestamp": timestamp,
                            "start_angle": round(start_angle, 2),
                            "end_angle": round(end_angle, 2),
                            "points": points,
                            "scan_time": time.time()
                        }
                        
            except Exception as e:
                print(f"Error reading LDS data: {e}")
                time.sleep(0.1)


class Server:
    def __init__(self, host, port):
        self.host = host
        self.port = port

        self.lds02 = LDS02("/dev/ttyUSB0")
        # Настройка socket сервера
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((host, port))
        self.server_socket.listen(5)
        print(f"Server listening on {host}:{port}")
        
        self.clients = []
    
    def handle_client(self, client_socket, address):
        """Обработка подключенного клиента"""
        print(f"Client connected: {address}")
        try:
            while running:
                # Отправка данных клиенту
                try:
                    # Отправляем данные в формате JSON
                    data_json = json.dumps(self.lds02.latest_data, indent=4)
                    print(data_json)
                    client_socket.sendall((data_json + '\n').encode('utf-8'))
                except (BrokenPipeError, ConnectionResetError):
                    break
                time.sleep(0.01)
        except Exception as e:
            print(f"Error with client {address}: {e}")
        finally:
            client_socket.close()
            print(f"Client disconnected: {address}")
    

    def accept_clients(self):
        """Принятие подключений клиентов"""
        global running
        while running:
            try:
                client_socket, address = self.server_socket.accept()
                client_thread = threading.Thread(
                    target=self.handle_client, 
                    args=(client_socket, address),
                    daemon=True
                )
                client_thread.start()
                self.clients.append((client_socket, client_thread))
            except Exception as e:
                print(f"Error accepting client: {e}")
    
    def start(self):
        """Запуск сервера"""
        global running
        running = True
        
        # Запуск потока чтения данных LDS
        lds_thread = threading.Thread(target=self.lds02.read_lds_data, daemon=True)
        lds_thread.start()
        
        # Запуск потока принятия клиентов
        accept_thread = threading.Thread(target=self.accept_clients, daemon=True)
        accept_thread.start()
        
        print("LDS-02 Server started. Press Ctrl+C to stop.")
        
        try:
            while running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down server...")
        finally:
            self.stop()
    
    def stop(self):
        """Остановка сервера"""
        global running
        running = False
        for client_socket, _ in self.clients:
            try:
                client_socket.close()
            except:
                pass
        self.server_socket.close()
        self.lds02.ser.close()
        print("Server stopped.")

def main():
    host=get_ip()
    server = Server(
        host=host,       # IP Raspberry Pi
        port=9999        # Порт для подключения
    )
    server.start()

if __name__ == "__main__":
    main()
