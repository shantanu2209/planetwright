# First Steps with Planetwright on Windows

This guide will help you generate your first planet using Planetwright, even if you have never used Python before.

You will learn how to:

- Install Python.
- Download Planetwright.
- Open the project folder in a terminal.
- Install Planetwright.
- Generate your first planet.

Follow each step in order. You do not need any programming experience.

## Step 1: Install Python

Python is the programming language used by Planetwright.

1. Open your web browser.
2. Visit https://www.python.org/downloads/
3. Click the button to download Python 3.10 or later.
4. Open the downloaded installer.
5. **Important:** Tick the checkbox that says "Add Python to PATH".
6. Click "Install Now".
7. Wait for the installation to finish.

### Check that Python is installed

1. Press `Windows + R` on your keyboard.
2. Type `cmd` and press Enter.
3. In the Command Prompt window, type:

  ```bash
python --version
```

4. Press Enter.

You should see a Python version, such as `Python 3.12.0`.

If Windows says that Python is not recognized, see the troubleshooting section at the end of this guide.

## Step 2: Download Planetwright

1. Open the Planetwright GitHub repository:
   https://github.com/shantanu2209/planetwright

2. Click the green **Code** button.

3. Select **Download ZIP**.

4. Wait for the ZIP file to download.

5. Open your Downloads folder.

6. Right-click the downloaded ZIP file and select **Extract All**.

7. Click **Extract**.

You should now have a folder named `planetwright`.

## Step 3: Open the Planetwright folder in a terminal

1. Open the extracted `planetwright` folder in File Explorer.
2. Click the address bar at the top.
3. Type `cmd` and press Enter.
4. Command Prompt will open in that folder.
5. Type `dir` and press Enter.


You should see files such as README.md and pyproject.toml. This confirms that you are in the correct folder.

## Step 4: Install Planetwright

Now that you are inside the Planetwright project folder:

1. In the Command Prompt, type:

   ```bash
python -m pip install .
```

2. Press Enter.
3. Wait while Python downloads and installs the required packages.
4. When the installation finishes successfully, you are ready to generate your first planet.

If the installation is successful, You should see a message confirming that the installation completed successfully.

If you see an error, don't panic. Check the troubleshooting section at the end of this guide.

## Step 5: Generate your first planet

1. In the same Command Prompt window, type:

  ```bash
planetwright 7
```

2. Press Enter.
3. Wait for Planetwright to finish generating your planet. This may take several seconds.
4. Open the inner `planetwright-main` folder in File Explorer. If you see two folders with the same name, choose the one containing `README.md`.
You should find a new folder named `planet-7` inside the Planetwright project folder.

Inside it, you will find:

- `map.png` – a map of your planet.
- `globe.png` – a view of your planet from space.
- `seafloor-age.png` – a map showing the age of the sea floor.
- `height.png` – a height map of your planet.
- `summary.json` – information about your planet.
- `planet.npz` – a NumPy archive containing the generated planet's numerical data.

Congratulations! You have generated your first planet using Planetwright.

## Troubleshooting (Windows)

### 1. Python is not recognized

If you see an error saying that Python is not recognized:

- Make sure Python was installed correctly.
- Check that you selected "Add Python to PATH" during installation.
- Close Command Prompt and open it again.
- Try running `python --version` again.

### 2. The terminal is in the wrong folder

If you see an error saying that a file cannot be found:

- Open the extracted `planetwright` folder.
- Click the File Explorer address bar.
- Type `cmd` and press Enter.
- Try the command again.

### 3. Planetwright command is not recognized

Make sure you successfully completed Step 4:

`python -m pip install .`

If the command is still not recognized:

- Close Command Prompt and open it again.
- Run `python -m pip show planetwright` to check whether the package is installed.
- If it is not installed, repeat Step 4 and check for installation errors.
- If you still need help, report the error on the project's GitHub Issues page.