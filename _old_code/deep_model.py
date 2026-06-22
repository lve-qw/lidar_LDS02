import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import deque
import cv2

def primfacs(n):
   i = 2
   primfac = [1]
   while i * i <= n:
       while n % i == 0:
           primfac.append(i)
           n = n / i
       i = i + 1
   if n > 1:
       primfac.append(n)
   return primfac

def get_m(n):
    primfac = primfacs(n)
    return sum(primfac[:len(primfac)//2])

def get_n(n):
    primfac = primfacs(n)
    return sum(primfac[len(primfac)//2:])
    
class PointGenerator:
    """Class for generating different types of points"""
    
    def __init__(self, mu=0, sigma=3, num_points=50, size=200, offsets=(100, 100)):
        self.mu = mu
        self.sigma = sigma
        self.num_points = num_points
        self.size = size
        self.y_offset, self.x_offset = offsets
        
        # Rectangle parameters
        self.rect_center = [0, 0]
        self.rect_width, self.rect_height = 180, 120
        self.rect_noise = 0.2
    
    def generate_random_points(self):
        """Generate random points with normal distribution"""
        return np.random.normal(loc=self.mu, scale=self.sigma, size=(self.num_points, 2))
    
    def generate_rectangle_points(self, center=None, width=None, height=None, num_points=None, noise_level=None):
        """Generate points forming a rectangle with noise"""
        center = center or self.rect_center
        width = width or self.rect_width
        height = height or self.rect_height
        num_points = num_points or self.num_points
        noise_level = noise_level or self.rect_noise
        
        points = []
        left = center[0] - width // 2
        right = center[0] + width // 2
        bottom = center[1] - height // 2
        top = center[1] + height // 2
        points_per_side = num_points * 4
        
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
    
    def get_coordinates(self, points):
        """Convert points to grid coordinates with clipping"""
        coords = points + np.array([self.x_offset, self.y_offset])
        coords = np.clip(coords, 0, self.size - 1)
        return coords.astype(int)


class GridManager:
    """Class for managing the grid matrix and point updates"""
    
    def __init__(self, size=200):
        self.size = size
        self.grid_matrix = np.zeros((size, size))
    
    def update_grid(self, points_coords):
        """Update grid with new points"""
        self.grid_matrix.fill(0)
        self.grid_matrix[points_coords[:, 1], points_coords[:, 0]] = 1
        return self.grid_matrix
    
    def get_grid(self):
        """Get current grid state"""
        return self.grid_matrix.copy()
    
    def clear_grid(self):
        """Clear the grid"""
        self.grid_matrix.fill(0)


class LineDetector:
    """Class for detecting lines in matrices using computer vision"""
    
    def __init__(self):
        self.current_lines = []
    
    def preprocess_matrix(self, matrix):
        """
        Preprocess matrix for better line detection
        """
        img = (matrix * 255).astype(np.uint8)
        
        # Morphological operations to improve lines
        kernel = np.ones((3, 3), np.uint8)
        img_processed = cv2.morphologyEx(img, cv2.MORPH_CLOSE, kernel)
        
        return img_processed
    
    def find_lines_in_matrix(self, matrix):
        """
        Find lines in binary matrix using Hough transform
        
        Args:
            matrix: binary matrix (numpy array)
        
        Returns:
            list: list of detected lines in format [x1, y1, x2, y2]
        """
        # Convert matrix to image (0-255)
        img = self.preprocess_matrix(matrix)
        
        # Apply Canny edge detector
        edges = cv2.Canny(img, 50, 150, apertureSize=3)
        
        # Apply Hough transform for line detection
        lines = cv2.HoughLinesP(edges, 
                               rho=1, 
                               theta=np.pi/180, 
                               threshold=50, 
                               minLineLength=10, 
                               maxLineGap=7)
        
        # Convert result to convenient format
        detected_lines = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0] # type: ignore
                detected_lines.append([x1, y1, x2, y2])
        
        self.current_lines = detected_lines
        return detected_lines
    
    def draw_line(self, y0, x0, y1, x1):
        """
        Bresenham's line algorithm
        """
        points = []
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        x, y = x0, y0
        sx = -1 if x0 > x1 else 1
        sy = -1 if y0 > y1 else 1
        
        if dx > dy:
            err = dx / 2.0
            while x != x1:
                points.append((int(y), int(x)))
                err -= dy
                if err < 0:
                    y += sy
                    err += dx
                x += sx
        else:
            err = dy / 2.0
            while y != y1:
                points.append((int(y), int(x)))
                err -= dx
                if err < 0:
                    x += sx
                    err += dy
                y += sy
        points.append((int(y), int(x)))
        
        if points:
            rows, cols = zip(*points)
            return np.array(rows), np.array(cols)
        return np.array([]), np.array([])
    
    def create_line_visualization(self, matrix, lines, size):
        """
        Create visualization with detected lines
        """
        # Create matrix copy for visualization
        vis_matrix = matrix.copy()
        
        # Create color image for lines
        line_vis = np.zeros((size, size, 3))
        line_vis[:, :, 0] = matrix  # Red channel - original points
        line_vis[:, :, 1] = matrix  # Green channel - original points
        line_vis[:, :, 2] = matrix  # Blue channel - original points
        
        # Draw lines on top
        for line in lines:
            x1, y1, x2, y2 = line
            # Use Bresenham's algorithm to draw line
            rr, cc = self.draw_line(y1, x1, y2, x2)
            # Limit coordinates to matrix size
            valid = (rr >= 0) & (rr < size) & (cc >= 0) & (cc < size)
            rr, cc = rr[valid], cc[valid]
            
            # Draw green lines
            if len(rr) > 0:
                line_vis[rr, cc, 0] = 0  # Red = 0
                line_vis[rr, cc, 1] = 1  # Green = 1
                line_vis[rr, cc, 2] = 0  # Blue = 0
        
        return line_vis


class VisualizationManager:
    """Class for managing matplotlib visualization"""
    
    def __init__(self, size=200, plot_count=4):
        self.size = size
        self.fig, self.ax = plt.subplots(get_m(plot_count),get_n(plot_count) , figsize=(12, 3))
        
        # Initialize plots
        self.setup_plots()
        
        # Initialize matrices for both graphs
        grid_matrix = np.zeros((size, size))
        
        self.grids = []
        for itter_ax in self.ax:
            self.grids.append(
                itter_ax.imshow(grid_matrix, cmap='hot', 
                                interpolation='nearest', 
                                origin='lower', vmin=0, vmax=1
                               ))
    
    def setup_plots(self):
        """Setup plot parameters"""
        for itter_ax in self.ax:
            itter_ax.set_xlim(0, self.size - 1)
            itter_ax.set_ylim(0, self.size - 1)
            itter_ax.set_aspect('equal')
        
        self.ax[0].set_title('Исходные точки')
        self.ax[1].set_title('Обнаруженные линии')
        self.ax[2].set_title('Стены')
        
    
    def update_plots(self, og_matrix, line_visualization,finder, num_lines=0):
        """Update both plots with new data"""
        self.grids[0].set_array(og_matrix)
        
        if line_visualization is not None:
            self.grids[1].set_array(line_visualization)
        else:
            self.grids[1].set_array(og_matrix)

        finder.set_cur_grid_matrix(og_matrix)
        self.grids[2].set_array(finder.const_grid)
        
        finder.set_cur_grid_matrix(og_matrix)
        self.grids[3].set_array(finder.get_movment())
        
        
        return self.grids


class Finder():
    def __init__(self, size):
        self.max_frames = 20
        self.grid_history = []
        self.const_grid = np.zeros((size, size))
        self.grid_count = 0
        
    def set_cur_grid_matrix(self, cur_grid_matrix):
        self.cur_grid_matrix = cur_grid_matrix
        self.grid_history.append(cur_grid_matrix)
        
        # Keep only the last max_frames
        if self.grid_count <= self.max_frames:
            # Update constant grid by summing all frames in history
            self.const_grid+=self.cur_grid_matrix
            self.const_grid[self.const_grid > 2] = 2.0
            self.grid_count+=1
        
    def get_movment(self):
        mask = (self.const_grid == 2)
        movment_grid = self.cur_grid_matrix * mask
        return movment_grid
        


class AnimationController:
    """Main controller class that coordinates all components"""
    
    def __init__(self):
        self.size = 200
        self.point_generator = PointGenerator(size=self.size)
        self.grid_manager = GridManager(size=self.size)
        self.line_detector = LineDetector()
        self.visualization = VisualizationManager(size=self.size)
        self.finder =  Finder(size=self.size)
        
        self.animation = None
    
    def animate_frame(self, frame):
        """Process one animation frame"""
        # Generate data
        random_points = self.point_generator.generate_random_points()
        rectangle_points = self.point_generator.generate_rectangle_points()
        
        # Combine and get coordinates
        all_points = np.vstack([random_points, rectangle_points])
        points_coords = self.point_generator.get_coordinates(all_points)
        
        # Update grid
        updated_matrix = self.grid_manager.update_grid(points_coords)
        
        # Find lines
        current_lines = self.line_detector.find_lines_in_matrix(updated_matrix)
        
        # Create visualization for second plot
        if current_lines:
            line_visualization = self.line_detector.create_line_visualization(
                updated_matrix, current_lines, self.size)
        else:
            line_visualization = None
        
        # Update plots
        return self.visualization.update_plots(
            updated_matrix, line_visualization, self.finder,len(current_lines))
    
    def start_animation(self, frames=200, interval=700):
        """Start the animation"""
        self.animation = animation.FuncAnimation(
            self.visualization.fig, 
            self.animate_frame, 
            frames=frames, 
            interval=interval, 
            blit=True,
            repeat=True
        )
        
        plt.tight_layout()
        plt.show()
    
    def stop_animation(self):
        """Stop the animation"""
        if self.animation:
            self.animation.event_source.stop()


def main():
    """Main function to run the application"""
    controller = AnimationController()
    controller.start_animation()


if __name__ == "__main__":
    main()