
import psutil
import platform
import socket
import time
from datetime import datetime, timedelta

# ==========================================================
# 1. CPU MONITORING
# ==========================================================

def get_cpu_usage(interval=1):
    """Get CPU usage, per-core usage, frequency and core count."""

    try:
        cpu_percent = psutil.cpu_percent(interval=interval)
        per_core = psutil.cpu_percent(interval=None, percpu=True)
        frequency = psutil.cpu_freq()

        # CPU temperature where supported
        temperatures = {}

        try:
            sensor_data = psutil.sensors_temperatures()

            for sensor, readings in sensor_data.items():
                temperatures[sensor] = [
                    {
                        "label": item.label,
                        "temperature": item.current
                    }
                    for item in readings
                ]

        except (AttributeError, NotImplementedError):
            pass

        return {
            "success": True,
            "cpu_usage_percent": cpu_percent,
            "per_core_usage": per_core,
            "physical_cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
            "frequency_mhz": frequency.current if frequency else None,
            "max_frequency_mhz": frequency.max if frequency else None,
            "temperature": temperatures or "Not available"
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 2. MEMORY MONITORING
# ==========================================================

def get_memory_info():
    """Get RAM and swap memory information."""

    try:
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()

        return {
            "success": True,

            "ram": {
                "total_gb": round(memory.total / (1024 ** 3), 2),
                "available_gb": round(memory.available / (1024 ** 3), 2),
                "used_gb": round(memory.used / (1024 ** 3), 2),
                "usage_percent": memory.percent
            },

            "swap": {
                "total_gb": round(swap.total / (1024 ** 3), 2),
                "used_gb": round(swap.used / (1024 ** 3), 2),
                "free_gb": round(swap.free / (1024 ** 3), 2),
                "usage_percent": swap.percent
            }
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 3. STORAGE MONITORING
# ==========================================================

def get_storage_info():
    """Get disk partitions and storage usage."""

    try:
        partitions = []

        for partition in psutil.disk_partitions(all=False):

            try:
                usage = psutil.disk_usage(partition.mountpoint)

                partitions.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "filesystem": partition.fstype,
                    "total_gb": round(usage.total / (1024 ** 3), 2),
                    "used_gb": round(usage.used / (1024 ** 3), 2),
                    "free_gb": round(usage.free / (1024 ** 3), 2),
                    "usage_percent": usage.percent
                })

            except (PermissionError, OSError):
                continue

        return {
            "success": True,
            "partitions": partitions
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 4. BATTERY MONITORING
# ==========================================================

def get_battery_info():
    """Get battery percentage, charging status and remaining time."""

    try:
        battery = psutil.sensors_battery()

        if battery is None:
            return {
                "success": True,
                "available": False,
                "message": "No battery detected."
            }

        remaining_time = battery.secsleft

        if remaining_time in (
            psutil.POWER_TIME_UNKNOWN,
            psutil.POWER_TIME_UNLIMITED
        ):
            remaining_time = None

        else:
            remaining_time = str(
                timedelta(seconds=remaining_time)
            )

        return {
            "success": True,
            "available": True,
            "percentage": battery.percent,
            "charging": battery.power_plugged,
            "remaining_time": remaining_time
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 5. NETWORK MONITORING
# ==========================================================

def get_network_info():
    """Get network interfaces, connectivity and data statistics."""

    try:
        interfaces = psutil.net_if_addrs()
        interface_stats = psutil.net_if_stats()
        network_counters = psutil.net_io_counters(pernic=True)

        interface_details = {}

        for name, addresses in interfaces.items():

            address_list = []

            for address in addresses:
                address_list.append({
                    "family": str(address.family),
                    "address": address.address
                })

            stats = interface_stats.get(name)
            counters = network_counters.get(name)

            interface_details[name] = {
                "addresses": address_list,
                "is_up": stats.isup if stats else None,
                "speed_mbps": stats.speed if stats else None,
                "bytes_sent": counters.bytes_sent if counters else None,
                "bytes_received": counters.bytes_recv if counters else None
            }

        total = psutil.net_io_counters()

        # Check external network connectivity
        connected = False

        try:
            connection = socket.create_connection(
                ("1.1.1.1", 53),
                timeout=2
            )
            connection.close()
            connected = True

        except OSError:
            connected = False

        return {
            "success": True,
            "internet_connected": connected,
            "interfaces": interface_details,
            "total_upload_mb": round(total.bytes_sent / (1024 ** 2), 2),
            "total_download_mb": round(total.bytes_recv / (1024 ** 2), 2)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 6. GPU MONITORING (NVIDIA)
# ==========================================================

def get_gpu_info():
    """Get NVIDIA GPU utilization, temperature and VRAM."""

    try:
        import pynvml

        pynvml.nvmlInit()

        gpu_count = pynvml.nvmlDeviceGetCount()
        gpu_details = []

        for index in range(gpu_count):

            handle = pynvml.nvmlDeviceGetHandleByIndex(index)

            name = pynvml.nvmlDeviceGetName(handle)

            if isinstance(name, bytes):
                name = name.decode("utf-8")

            utilization = pynvml.nvmlDeviceGetUtilizationRates(
                handle
            )

            memory = pynvml.nvmlDeviceGetMemoryInfo(handle)

            try:
                temperature = pynvml.nvmlDeviceGetTemperature(
                    handle,
                    pynvml.NVML_TEMPERATURE_GPU
                )
            except pynvml.NVMLError:
                temperature = None

            gpu_details.append({
                "index": index,
                "name": name,
                "gpu_usage_percent": utilization.gpu,
                "memory_usage_percent": utilization.memory,
                "temperature_celsius": temperature,
                "vram_total_gb": round(
                    memory.total / (1024 ** 3), 2
                ),
                "vram_used_gb": round(
                    memory.used / (1024 ** 3), 2
                ),
                "vram_free_gb": round(
                    memory.free / (1024 ** 3), 2
                )
            })

        return {
            "success": True,
            "gpu_count": gpu_count,
            "gpus": gpu_details
        }

    except ImportError:
        return {
            "success": False,
            "available": False,
            "message": "NVIDIA monitoring library is not installed."
        }

    except Exception as e:
        return {
            "success": False,
            "available": False,
            "error": str(e)
        }

    finally:
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass

# ==========================================================
# 7. SYSTEM INFORMATION
# ==========================================================

def get_system_info():
    """Get operating system, hostname, processor and uptime."""

    try:
        boot_timestamp = psutil.boot_time()

        boot_time = datetime.fromtimestamp(boot_timestamp)
        current_time = datetime.now()

        uptime = current_time - boot_time

        return {
            "success": True,
            "operating_system": platform.system(),
            "os_release": platform.release(),
            "os_version": platform.version(),
            "hostname": socket.gethostname(),
            "processor": platform.processor(),
            "architecture": platform.architecture()[0],
            "machine": platform.machine(),
            "python_version": platform.python_version(),
            "boot_time": boot_time.strftime("%Y-%m-%d %H:%M:%S"),
            "uptime": str(uptime).split(".")[0]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

# ==========================================================
# 8. COMPLETE SYSTEM REPORT
# ==========================================================

def get_full_system_report():
    """Get a complete report of the computer's health."""

    return {
        "timestamp": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),

        "cpu": get_cpu_usage(),

        "memory": get_memory_info(),

        "storage": get_storage_info(),

        "battery": get_battery_info(),

        "network": get_network_info(),

        "gpu": get_gpu_info(),

        "system": get_system_info()
    }