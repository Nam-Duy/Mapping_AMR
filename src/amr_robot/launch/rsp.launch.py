import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.substitutions import LaunchConfiguration
from launch.actions import DeclareLaunchArgument
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    # Use sim time if true
    use_sim_time = LaunchConfiguration('use_sim_time')

    # Path to URDF/Xacro
    pkg_path = get_package_share_directory('amr_robot')
    xacro_file = os.path.join(pkg_path, 'description', 'robot.urdf.xacro')

    # Parse xacro
    doc = xacro.process_file(xacro_file)
    robot_description = doc.toxml()

    # Robot State Publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': use_sim_time
        }]
    )

    # ❌ Remove joint_state_publisher when using Gazebo
    # If needed for RViz without Gazebo, uncomment the block below:
    
    joint_state_publisher = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        parameters=[{'use_sim_time': use_sim_time}]
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use simulation time'
        ),
        joint_state_publisher,   # disabled for Gazebo
        robot_state_publisher
    ])
