#!/usr/bin/env python3
import serial
import struct
import socket
import json
import time
import threading
import logging
from datetime import datetime
import os

# Настройка логирования
def setup_logging():
    log_dir = "/var/log/lds_server"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(f"{log_dir}/serv.log"),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

running = False

def get_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception as e:
        logger.error(f"Error getting IP address: {e}")
        return "127.0.0.1"

class LDS02:
    def __init__(self, serial_port):
        self.serial_port = serial_port
        self.latest_data = {
            "timestamp": 0,
            "start_angle": 0,
            "end_angle": 0,
            "points": [],
            "scan_time": time.time()
        }
        
        # Настройка последовательного порта
        try:
            self.ser = serial.Serial(serial_port, 115200, timeout=1)
            logger.info(f"Connected to LDS-02 on {serial_port}")
        except Exception as e:
            logger.error(f"Error opening serial port {serial_port}: {e}")
            raise
        
    def read_lds_data(self):
        """Чтение данных с LDS-02"""
        global running
        points_per_packet = 12
        
        logger.info("LDS02 reader started")
        while running:
            try:
                # Поиск начала пакета
                if self.ser.read(1) == b'\x54':
                    if self.ser.read(1) == b'\x2C':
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
                else:
                    time.sleep(0.001)
                        
            except Exception as e:
                logger.error(f"Error reading LDS data: {e}")
                time.sleep(0.1)
        
        logger.info("LDS02 reader stopped")

class Server:
    def __init__(self, host, port):
        self.host = host
        self.port = port

        try:
            self.lds02 = LDS02("/dev/ttyUSB0")
        except Exception as e:
            logger.error(f"Failed to initialize LDS02: {e}")
            raise
        
        # Настройка socket сервера
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((host, port))
        self.server_socket.listen(5)
        logger.info(f"Server listening on {host}:{port}")
        
        self.clients = []
    
    def handle_client(self, client_socket, address):
        """Обработка подключенного клиента"""
        logger.info(f"Client connected: {address}")
        try:
            while running:
                # Отправка данных клиенту
                try:
                    # Отправляем данные в формате JSON
                    data_json = json.dumps(self.lds02.latest_data)
                    client_socket.sendall((data_json + '\n').encode('utf-8'))
                    time.sleep(0.01)  # Небольшая задержка между отправками
                except (BrokenPipeError, ConnectionResetError, OSError) as e:
                    logger.warning(f"Connection error with {address}: {e}")
                    break
                except Exception as e:
                    logger.error(f"Error sending data to {address}: {e}")
                    break
        except Exception as e:
            logger.error(f"Error with client {address}: {e}")
        finally:
            try:
                client_socket.close()
            except:
                pass
            logger.info(f"Client disconnected: {address}")
    

    def accept_clients(self):
        """Принятие подключений клиентов"""
        global running
        logger.info("Client acceptor started")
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
                logger.info(f"Accepted client from {address}")
            except Exception as e:
                if running:  # Логируем только если сервер еще работает
                    logger.error(f"Error accepting client: {e}")
        
        logger.info("Client acceptor stopped")
    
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
        
        logger.info("LDS-02 Server started. Press Ctrl+C to stop.")
        
        try:
            while running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt")
        finally:
            self.stop()
    
    def stop(self):
        """Остановка сервера"""
        global running
        running = False
        logger.info("Stopping server...")
        
        # Закрываем клиентские соединения
        for client_socket, thread in self.clients:
            try:
                client_socket.close()
            except:
                pass
        
        # Закрываем серверный сокет
        try:
            self.server_socket.close()
        except:
            pass
        
        # Закрываем последовательный порт
        try:
            self.lds02.ser.close()
        except:
            pass
        
        logger.info("Server stopped.")

def main():
    try:
        host = get_ip()
        logger.info(f"Detected IP address: {host}")
        
        server = Server(
            host=host,
            port=9999
        )
        server.start()
    except Exception as e:
        logger.error(f"Failed to start server: {e}")

if __name__ == "__main__":
    main()
