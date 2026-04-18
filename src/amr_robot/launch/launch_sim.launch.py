import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():

    package_name = 'amr_robot'

    # 🔥 1. LiDAR
    lidar = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory(package_name),
                'launch',
                'lidar.launch.py'
            )
        ),
        launch_arguments={
            'serial_port': '/dev/ttyUSB01',
            'serial_baudrate': '115200',
            'frame_id': 'laser'
        }.items()
    )

    # 🔥 2. robot_state_publisher
    rsp = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory(package_name),
                'launch',
                'rsp.launch.py'
            )
        )
    )

    # 🔥 3. TF: base_link → laser
    lidar_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=['0', '0', '0.1', '0', '0', '0', 'base_link', 'laser']
    )

    # 🔥 4. encoder_odom (QUAN TRỌNG NHẤT)
    encoder_odom = Node(
        package='amr_robot',
        executable='encoder_odom',
        name='encoder_odom',
        output='screen',
        parameters=[
            {'port': '/dev/ttyUSB0'},
            {'baudrate': 57600}
        ]
    )

    # 🔥 5. SLAM
    slam = Node(
        package='slam_toolbox',
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        output='screen',
        parameters=[
            os.path.join(
                get_package_share_directory(package_name),
                'config',
                'mapper_params_online_async.yaml'
            )
        ]
    )

    # 🔥 6. RViz
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        output='screen'
    )

    return LaunchDescription([
        rsp,
        lidar_tf,
        lidar,
        encoder_odom,   # 🔥 node chính của bạn
        slam,
        rviz
    ])