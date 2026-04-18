from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os

def generate_launch_description():
    package_name = 'amr_robot'

    slam_config = os.path.join(
        get_package_share_directory(package_name),
        'config',
        'mapper_params_online_async.yaml'
    )

    rviz_config = os.path.join(
        get_package_share_directory(package_name),
        'rviz',
        'display.rviz'
    )

    return LaunchDescription([

        Node(
            package='slam_toolbox',
            executable='async_slam_toolbox_node',
            name='slam_toolbox',
            output='screen',
            parameters=[
                slam_config,
                {'use_sim_time': False}   # ✅ FIX: dùng real time
            ],
            remappings=[
                ('/scan', '/scan')  # 🔧 sửa nếu lidar bạn khác tên
            ]
        ),

        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', rviz_config],
            parameters=[{'use_sim_time': False}]  # ✅ đồng bộ time
        )

    ])