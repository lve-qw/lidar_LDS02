import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation


mu = 0
sigma = 3
num_points = 50
size = 200
y_offset, x_offset = 100, 100

rect_center = [0, 0]
rect_width, rect_height = 180, 120
rect_noise = 1

fig, ax = plt.subplots()
ax.set_xlim(0, size - 1)
ax.set_ylim(0, size - 1)
ax.set_aspect('equal')


grid_matrix = np.zeros((size, size))
grid = ax.imshow(grid_matrix, cmap='hot', interpolation='nearest', origin='lower', vmin=0, vmax=1)

def generate_rectangle_points(center, width, height, num_points, noise_level):
    points = []
    left = center[0] - width // 2
    right = center[0] + width // 2
    bottom = center[1] - height // 2
    top = center[1] + height // 2
    points_per_side = num_points*4
    
    # Bottom side
    x_bottom = np.linspace(left, right, points_per_side)
    y_bottom = np.full(points_per_side, bottom) + np.random.normal(0, noise_level, points_per_side)
    points.extend(np.column_stack((x_bottom, y_bottom)))
    
    # Right side
    y_right = np.linspace(bottom, top, points_per_side)
    x_right = np.full(points_per_side, right) + np.random.normal(0, noise_level, points_per_side)
    points.extend(np.column_stack((x_right, y_right)))
    
    # Top side
    x_top = np.linspace(right, left, points_per_side)
    y_top = np.full(points_per_side, top) + np.random.normal(0, noise_level, points_per_side)
    points.extend(np.column_stack((x_top, y_top)))
    
    # Left side
    y_left = np.linspace(top, bottom, points_per_side)
    x_left = np.full(points_per_side, left) + np.random.normal(0, noise_level, points_per_side)
    points.extend(np.column_stack((x_left, y_left)))
    
    return np.array(points)

def get_coordinates(points: np.ndarray):
    coords = points + np.array([x_offset, y_offset])
    coords = np.clip(coords, 0, size - 1)
    return coords.astype(int)

def update_grid(random_points, rectangle_points):
    grid_matrix.fill(0)
    all_points = np.vstack([random_points, rectangle_points])
    coords = get_coordinates(all_points)
    grid_matrix[coords[:, 1], coords[:, 0]] = 1
    return grid_matrix

def animate(frame):
    global y_offset 
    global x_offset
    random_points = np.random.normal(loc=mu, scale=sigma, size=(num_points, 2))
    rectangle_points = generate_rectangle_points(rect_center, rect_width, rect_height, num_points, rect_noise)
    updated_matrix = update_grid(random_points, rectangle_points)
    grid.set_array(updated_matrix)
    return grid,

ani = animation.FuncAnimation(
    fig, 
    animate, 
    frames=200, 
    interval=700, 
    blit=True,
    repeat=True
)

plt.show()