#!/usr/bin/env python3
import socket
import json

def simple_client():
    host = '192.168.20.140'
    port = 9999
    
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((host, port))
        print(f"Connected to {host}:{port}")
        
        buffer = ""
        scan_count = 0
        
        while True:
            data = client_socket.recv(4096).decode('utf-8')
            if not data:
                break
            
            buffer += data
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                try:
                    scan_data = json.loads(line)
                    scan_count += 1
                    
                    print(f"\nScan #{scan_count}:")
                    print(f"Timestamp: {scan_data['timestamp']}ms")
                    print(f"Angles: {scan_data['start_angle']}° to {scan_data['end_angle']}°")
                    print("First 3 points:")
                    
                    for i, point in enumerate(scan_data['points'][:3]):
                        print(f"  {point['angle']:6.1f}°: {point['distance']:4}mm")
                    
                    if scan_count % 10 == 0:
                        print(f"\nTotal scans received: {scan_count}")
                        
                except json.JSONDecodeError as e:
                    print(f"[JSON] {e}")
    
    except KeyboardInterrupt:
        print("\nClient stopped")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client_socket.close()

if __name__ == "__main__":
    simple_client()