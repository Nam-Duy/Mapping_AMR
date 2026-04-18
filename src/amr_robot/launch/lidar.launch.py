from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():

    # ===== RPLIDAR DRIVER =====
    rplidar_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('rplidar_ros'),
                'launch',
                'rplidar_a1_launch.py'
            )
        ),
        launch_arguments={
            'serial_port': '/dev/ttyUSB1',  
            'serial_baudrate': '115200',
            'frame_id': 'laser'
        }.items()
    )

    # ===== TF: base_link -> laser =====
    lidar_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=['0', '0', '0.1', '0', '0', '0', 'base_link', 'laser']
    )

    return LaunchDescription([
        rplidar_launch,
        lidar_tf
    ])