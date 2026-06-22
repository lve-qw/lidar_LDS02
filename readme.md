# Работа с лидаром **LDS02**

## Для запуска:

`sudo apt update && sudo apt upgrade -y`

`sudo apt install python3 python3-pip -y`

- Установи библиотеки на сервер и на клиент

  На Raspberry: `pip3 install pyserial`

  На клиенте: `pip install -r requerments.txt`

- Убедись, что на raspberry pi появилось устройство /dev/ttyUSB0 (`ls /dev/ttyUSB*` должно что-то вывести)
- Выполини команду `sudo usermod -a -G dialout $USER` чтобы дать юзеру привилегию чтения COM порта, потом перезагрузись `sudo reboot`
- На клиенте в main.py заменя IP Raspberry pi
- Запускай оба скрипта
