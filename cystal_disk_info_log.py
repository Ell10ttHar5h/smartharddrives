#run cystal disk info
import subprocess
import requests
import pandas as pd
import mysql.connector
from datetime import datetime
from mysql.connector import Error
import os
import shutil
import sys
from tabulate import tabulate

######################### START Crystal Disk Info Subprocess ########################################

def copy_log():
    # Define paths
    crystal_disk_info_path = r"C:\Program Files\CrystalDiskInfo\DiskInfo.txt"
    crystal_disk_info_logs = r"CrystalDiskInfoLogs"

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")  # Format: YYYYMMDDHHMMSS
    datestamp = datetime.now().strftime("%Y%m%d")  # Format: YYYYMMDD

    new_folder = f"DiskInfo_{datestamp}"

    crystal_disk_info_logs = os.path.join(crystal_disk_info_logs, new_folder)

    # Ensure the logs directory exists
    if not os.path.exists(crystal_disk_info_logs):
        os.makedirs(crystal_disk_info_logs)

    # Generate the timestamped filename
    new_filename = f"DiskInfo_{timestamp}.txt"
    destination_path = os.path.join(crystal_disk_info_logs, new_filename)

    # Copy the file to the logs directory with the new filename
    shutil.copy(crystal_disk_info_path, destination_path)

    print(f"File copied to: {destination_path}")

    return destination_path;


# Path to CrystalDiskInfo executable
crystal_disk_info_path = r"C:\Program Files\CrystalDiskInfo\DiskInfo64.exe"

# Run CrystalDiskInfo with the /Log argument to export the log
try:
    result = subprocess.run([crystal_disk_info_path, "/CopyExit"], check=True)
    print(f"Log successfully updated")

except subprocess.CalledProcessError as e:
    print(f"Failed to export log: {e}")

if result.returncode == 0:
    file_path = copy_log()
else:
    print(f"Copylog failed with error: {result.stderr.decode()}")
    sys.exit(1)

######################### END Crystal Disk Info Subprocess ########################################

######################### START Crystal Disk Info Log Parse to Dataframe ##########################
# Generate the timestamp in the format yyyymmddhhmmss
timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

# Read the log file content
with open(file_path, "r") as file:
    content = file.read()

# Split the content into disk sections using the delimiter "------------"
disk_sections = content.split("----------------------------------------------------------------------------")

# Initialize a list to store disk information
disk_data = []

# Define the attributes to extract from log
required_attrs = [
    'OS', 'Date', 'Serial Number', 'Model', 'Power On Count', 'Power On Hours',
    'Health Status', 'Temperature', 'Drive Letter', 'Firmware', 'Disk Size',
    'Transfer Mode', 'Features'
]

# Parse each disk section
for section in disk_sections:
    # Initialize a dictionary to store key-value pairs for the current disk
    disk_info = {}

    # Split the section into lines
    lines = section.strip().split("\n")

    # Check if all required keywords are present in the list
    if any(any(keyword in line for line in lines) for keyword in required_attrs):
        # Extract values for required attributes
        for line in lines:
            for attr in required_attrs:
                if attr in line and ":" in line:  # Check if the line contains a colon
                    # Split only on the first instance of ":"
                    key, value = line.split(":", maxsplit=1)
                    # Strip whitespace and store the value
                    disk_info[attr.replace(' ', '_').lower()] = value.strip()

        # Append the disk info to the list
        disk_data.append(disk_info)

# Convert the list of dictionaries to a DataFrame
transformed_attrs = [attr.replace(' ', '_').lower() for attr in required_attrs]

# Create the DataFrame
df = pd.DataFrame(disk_data, columns=transformed_attrs)

# Add a timestamp column
current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # Format: YYYY-MM-DD HH:MM:SS
computer_name = os.environ['COMPUTERNAME']

df.insert(0, "computer_name", computer_name)  # Insert the timestamp as the first column
df.insert(0, "timestamp", current_timestamp)  # Insert the timestamp as the first column

df = df.rename(columns={'date': 'log_timestamp', 'timestamp': 'create_timestamp'})

# Step 1: Extract values from the first row
os_value = df.at[0, 'os']
log_timestamp_value = df.at[0, 'log_timestamp']

# Step 2: Fill the 'os' and 'log_timestamp' columns with the extracted values
df['os'] = os_value
df['log_timestamp'] = log_timestamp_value

# Step 3: Remove the first row
df = df.drop(0).reset_index(drop=True)

######################### END Crystal Disk Info Log Parse to Dataframe ##########################

######################### START Crystal Disk Info Dataframe insert into Database ################
# MySQL connection details
host = '192.168.1.1'          # Replace with your MySQL host
database = ''  # Replace with your MySQL database name
user = ''      # Replace with your MySQL username
password = ''  # Replace with your MySQL password

try:
    # Step 1: Establish a connection to the MySQL database
    connection = mysql.connector.connect(
        host=host,
        database=database,
        user=user,
        password=password
    )

    if connection.is_connected():
        print("Connected to MySQL database:", database)

    # Step 2: Create a cursor object
    cursor = connection.cursor()

    #------------------------------smart_devices table insert---------------------------------------
    selected_columns = ['create_timestamp','log_timestamp', 'serial_number','model','firmware','disk_size','transfer_mode','features','os','computer_name']
    df_selected = df[selected_columns]

    # # Step 3: Prepare the SQL INSERT query
    columns = ', '.join(df_selected.columns)  # Get column names
    placeholders = ', '.join(['%s'] * len(df_selected.columns))  # Create placeholders for values
    insert_query = f"INSERT IGNORE INTO smart_devices ({columns}) VALUES ({placeholders})"

    # # Step 4: Convert DataFrame rows to a list of tuples
    data_to_insert = [tuple(row) for row in df_selected.to_numpy()]

    # Step 5: Execute the INSERT query with multiple rows
    cursor.executemany(insert_query, data_to_insert)

    # Step 6: Commit the transaction
    connection.commit()
    print(f"DataFrame successfully written to MySQL table: smart_devices")

    #-------------------------------------smart_devices_details table insert---------------------------------------
    selected_columns = ['create_timestamp','log_timestamp','serial_number','power_on_count','power_on_hours','health_status','temperature','drive_letter','computer_name']
    df_selected = df[selected_columns]

    # # Step 3: Prepare the SQL INSERT query
    columns = ', '.join(df_selected.columns)  # Get column names
    placeholders = ', '.join(['%s'] * len(df_selected.columns))  # Create placeholders for values
    insert_query = f"INSERT IGNORE INTO smart_devices_details ({columns}) VALUES ({placeholders})"

    # # Step 4: Convert DataFrame rows to a list of tuples
    data_to_insert = [tuple(row) for row in df_selected.to_numpy()]

    # Step 5: Execute the INSERT query with multiple rows
    cursor.executemany(insert_query, data_to_insert)

    # Step 6: Commit the transaction
    connection.commit()
    print(f"DataFrame successfully written to MySQL table: smart_devices_details")

except Error as e:
    print(f"Error: {e}")

######################### END Crystal Disk Info Dataframe insert into Database ################

finally:
    # Step 7: Close the cursor and connection
    if connection.is_connected():
        cursor.close()
        connection.close()
        print("MySQL connection is closed")

        dateandtime = df['log_timestamp'].iloc[0]

        df2 = df.rename(columns={
            'serial_number': 'sn',
            'power_on_hours': 'hours',
            'health_status': 'health',
            'computer_name': 'cn'
        })

        selected_columns = ['cn','sn', 'hours', 'health']

        df2 = df2[selected_columns]

        df2['hours'] = df2['hours'].str.replace(' hours', '', regex=False)

        # print(df[selected_columns].iloc[0])
        table = tabulate(df2, headers='keys', tablefmt='plain', showindex=True)
        table = dateandtime + '\n\n' + table
        # Encode the table as UTF-8
        encoded_table = table.encode('utf-8')

        # Print the encoded table (for demonstration)
        print(encoded_table.decode('utf-8'))  # Decode to print as a string
