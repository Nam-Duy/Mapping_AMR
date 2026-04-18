from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():

    # Nav2 bringup
    nav2_bringup_dir = get_package_share_directory('nav2_bringup')
    nav2_launch_file = os.path.join(
        nav2_bringup_dir,
        'launch',
        'navigation_launch.py'
    )

    # Params
    params_file = os.path.join(
        get_package_share_directory('amr_robot'),
        'config',
        'nav2_params.yaml'
    )

    # Map
    map_file = os.path.join(
        get_package_share_directory('amr_robot'),
        'maps',
        'map.yaml'
    )

    # Robot description
    robot_urdf = os.path.join(
        get_package_share_directory('amr_robot'),
        'urdf',
        'robot.urdf'
    )

    robot_description = open(robot_urdf).read()

    return LaunchDescription([

        # Robot state publisher
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{
                'use_sim_time': True,
                'robot_description': robot_description
            }],
            output='screen'
        ),

        # Nav2
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([nav2_launch_file]),
            launch_arguments={
                'map': map_file,
                'params_file': params_file,
                'use_sim_time': 'true'
            }.items()
        ),
    ])
