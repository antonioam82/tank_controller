#!/usr/bin/env python
# -*- coding: utf-8 -*-
import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *
import math
import os
import time
import argparse
import numpy as np
from pathlib import Path

# DIMENSIONES GRID
grid_size = 190
grid_spacing = 1

def load_obj(path):
    vertices, faces = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == "v":
                vertices.append([float(x) for x in parts[1:4]])
            elif parts[0] == "f":
                idx = []
                for token in parts[1:]:
                    i = int(token.split("/")[0])
                    idx.append(i - 1 if i > 0 else len(vertices) + i)
                faces.append(idx)
    return np.array(vertices, dtype=np.float32), faces

def triangulate(faces):
    tris = []
    for face in faces:
        for k in range(1, len(face) - 1):
            tris += [face[0], face[k], face[k + 1]]
    return np.array(tris, dtype=np.uint32)

def built_flat_mesh(vertices, faces):
    tri = triangulate(faces).reshape(-1,3)
    tri_pos = vertices[tri]
    n = np.cross(tri_pos[:, 1] - tri_pos[:, 0], tri_pos[:, 2] - tri_pos[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    positions = tri_pos.reshape(-1, 3).astype(np.float32)
    normals = np.repeat(n, 3, axis=0).astype(np.float32)
    return positions, normals

def upload(array):
    vbo = glGenBuffers(1)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, array.nbytes, array, GL_STATIC_DRAW)
    return vbo

def define_grid():
    line_data = []
    
    for x in range(-grid_size, grid_size + 1, grid_spacing):
        line_data += [x, 0, -grid_size, x, 0, grid_size]
    for z in range(-grid_size, grid_size + 1, grid_spacing):
        line_data += [-grid_size, 0, z, grid_size, 0, z]
    line_vertices = np.array(line_data, dtype=np.float32)

    return upload(line_vertices), len(line_vertices) // 3

def bind_model(pos_vbo, nrm_vbo):
    glEnable(GL_LIGHTING)
    glEnableClientState(GL_NORMAL_ARRAY)
    glBindBuffer(GL_ARRAY_BUFFER, pos_vbo)
    glVertexPointer(3, GL_FLOAT, 0, None)
    glBindBuffer(GL_ARRAY_BUFFER, nrm_vbo)
    glNormalPointer(GL_FLOAT, 0, None)

def draw_model(pos_vbo, nrm_vbo, m_count):
    bind_model(pos_vbo, nrm_vbo)
    glDrawArrays(GL_TRIANGLES, 0, m_count)



def main_loop():

    pygame.init()
    pygame.display.set_mode((800, 600), DOUBLEBUF | OPENGL)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45, (800 / 600), 0.1, 90.0)
    glMatrixMode(GL_MODELVIEW)
    #glTranslatef(0.0, 0.0, -10.0)

    glEnable(GL_DEPTH_TEST)
    glEnable(GL_NORMALIZE)
    #glRotatef(35.0, 1.0, 0.0, 0.0)

    # WIREFRAME
    #glPolygonMode(GL_FRONT_AND_BACK, GL_LINE)
    #glLineWidth(1.1)
    
    # CARGA MODELO
    base = os.path.dirname(os.path.abspath(__file__))

    # LUZ (solo se activa mientras se dibuja el modelo)
    glEnable(GL_LIGHT0)
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.30, 0.30, 0.30, 1.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.85, 0.85, 0.85, 1.0))
    glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, GL_TRUE)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    # DIBUJAR GRID
    line_vbo, line_count = define_grid()

    
    # RESTO TANQUE
    obj_base = os.path.join(base, "tanque", "resto_tanque.obj")
    vertices, faces = load_obj(obj_base)
    positions, normals = built_flat_mesh(vertices, faces)
    model_pos_vbo = upload(positions) # IDENTIFICADOR DEL BUFFER
    model_nrm_vbo = upload(normals)   # IDENTIFICADOR DEL BUFFER norms
    model_count = len(positions)
    ground = -float(vertices[:, 1].min()) + 0.01

    # TORRE
    obj_base2 = os.path.join(base, "tanque", "torre2.obj")
    vertices, faces = load_obj(obj_base2)
    positions, normals = built_flat_mesh(vertices, faces)
    model_pos_vbo2 = upload(positions) # IDENTIFICADOR DEL BUFFER vert
    model_nrm_vbo2 = upload(normals)   # IDENTIFICADOR DEL BUFFER norms
    model_count2 = len(positions)

    angle = 0.0
    clock = pygame.time.Clock()
    last_time = time.perf_counter()
    rotating = True
    tower_y_rot = 0.0
    scene_x_rot = 35.0
    scale = 1.0
    scene_y_rot = 0.0

    running = True
    while running:
        now = time.perf_counter()
        dt = min(now - last_time, 0.05)
        last_time = now

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False


        keys = pygame.key.get_pressed()

        if keys[K_m]:
            tower_y_rot += 40.0 * dt
        elif keys[K_n]:
            tower_y_rot -= 40.0 * dt

        if keys[K_f]:
            scene_x_rot += 40.0 * dt
        elif keys[K_g]:
            scene_x_rot -= 40.0 * dt

        if keys[K_x]:
            scale = min(scale * math.exp(15.0 * dt), 10.0)     # acercar
        elif keys[K_z]:
            scale = max(scale * math.exp(-15.0 * dt), 0.1)

        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # CAMARA Y ROTACION DE LA ESCENA
        scene_y_rot += 15.0 * dt
        glLoadIdentity()
        glTranslatef(0.0, 0.0, -10.0)

        # FUENTE DE LUZ
        glLightfv(GL_LIGHT0, GL_POSITION, (0.3, 1.0, 0.5, 0.0))

        glRotatef(scene_x_rot, 1.0, 0.0, 0.0)
        glRotatef(scene_y_rot, 0.0, 1.0, 0.0)

        glPushMatrix()
        glScalef(scale, scale, scale)

        # --- GRID ---
        glDisable(GL_LIGHTING)
        glEnableClientState(GL_VERTEX_ARRAY)
        glColor3f(1.0, 1.0, 1.0)
        glBindBuffer(GL_ARRAY_BUFFER, line_vbo)
        glVertexPointer(3, GL_FLOAT, 0, None)
        glDrawArrays(GL_LINES, 0, line_count)

        # -------------- RENDERIZADO MODELOS ----------------
        glPushMatrix()
        glColor3f(0.35, 0.65, 0.35)
        glTranslatef(0.0, ground, 0.0)
        draw_model(model_pos_vbo,model_nrm_vbo,model_count)
        glPushMatrix()
        glRotatef(tower_y_rot, 0.0, 1.0, 0.0)
        draw_model(model_pos_vbo2,model_nrm_vbo2,model_count2)
        glPopMatrix()
        glPopMatrix()
        # ----------------------------------------------------

        glPopMatrix()
        
        glDisableClientState(GL_NORMAL_ARRAY)
        glDisableClientState(GL_VERTEX_ARRAY)

        pygame.display.flip()
        clock.tick(60)
 
    glDeleteBuffers(5, [line_vbo, model_pos_vbo, model_nrm_vbo,
                        model_pos_vbo2, model_nrm_vbo2])
    pygame.quit()
        
    
if __name__ == "__main__":
    main_loop()



'''grid_size = 190
grid_spacing = 1

def load_object(filename):
    model = Path(filename).name
    face_indices = []
    faces = []
    vertices = []
    edges = set()
    with open(filename, 'r') as file:
        for line in file:
            if line.startswith('v '):
                parts = line.strip().split()
                vertex = [float(parts[1]), float(parts[2]), float(parts[3])]
                vertices.append(vertex)
            elif line.startswith('f '):
                parts = line.strip().split()
                face_indices = [int(part) - 1 for part in parts[1:]]
                faces.append(face_indices)
                for i in range(len(face_indices)):
                    edges.add(tuple(sorted((face_indices[i], face_indices[(i + 1) % len(face_indices)]))))
        
        if model == 'maze_large_with_plazes.obj':
            verts_np = np.array(vertices)
            min_v = np.min(verts_np, axis=0)
            max_v = np.max(verts_np, axis=0)
            center = (min_v + max_v) / 2.0

            vertices = [list(np.array(v) - center) for v in vertices]

    return vertices, edges, faces 

def draw_model(path):
    glEnable(GL_POLYGON_OFFSET_FILL)
    glPolygonOffset(1.0, 1.0)

    model_name = os.path.basename(path)
    v, e, f = load_object(path)
    glBegin(GL_LINES)
    for a, b in e:
        glVertex3f(*v[a])
        glVertex3f(*v[b])
    glEnd()

    glColor3f(0.0, 0.1, 0.0)
    glBegin(GL_QUADS)
    for face in f:
        for vertex in face:
            glVertex3fv(v[vertex])
    glEnd()


def draw_grid():
    grid_list = glGenLists(1)
    glNewList(grid_list, GL_COMPILE)
    glEnable(GL_POLYGON_OFFSET_FILL)
    glPolygonOffset(0.9,0.9)
    
    glBegin(GL_QUADS)
    glColor3f(0.4,0.5,0.1)
    glVertex3f(-grid_size,-2,-grid_size)
    glVertex3f(grid_size,-2,-grid_size)
    glVertex3f(grid_size,-2,grid_size)
    glVertex3f(-grid_size,-2,grid_size)
    glEnd()
    glDisable(GL_POLYGON_OFFSET_FILL)

    glLineWidth(1.0)
    glBegin(GL_LINES)
    glColor3f(1.0, 1.0, 1.0)
    
    for x in range(-grid_size, grid_size + 1, grid_spacing):
        glVertex3f(x, -2, -grid_size)
        glVertex3f(x, -2, grid_size)

    for z in range(-grid_size, grid_size + 1, grid_spacing):
        glVertex3f(-grid_size, -2, z)
        glVertex3f(grid_size, -2, z)

    glEnd()
    glEndList()
    return grid_list


def main():
    pygame.init()
    display = (800, 600)
    #mov_z = 0.001

    scene_rotx = 0.0
    scene_roty = 0.0
    scene_rotz = 0.0

    scene_scale = 1.5
    
    pygame.display.set_mode(display, DOUBLEBUF | OPENGL)
    glEnable(GL_DEPTH_TEST)

    # CORRECCIÓN: Configurar la lente de la cámara (Perspectiva)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45, (display[0] / display[1]), 0.1, 500.0)

    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    gluLookAt(0, 30, 80,   # posición de la cámara (alejada y elevada)
              0, 0, 0,     # punto al que mira (ajustá según el centro real de tu maze)
              0, 1, 0)     # vector "arriba"
    
    base = os.path.dirname(__file__)
    obj_maze = os.path.join(base, "tanque", "maze_large_with_plazes.obj")

    model_maze = glGenLists(1)
    glNewList(model_maze, GL_COMPILE)
    draw_model(obj_maze)
    glEndList()
    
    grid = draw_grid()
    #glScale(scene_scale,scene_scale,scene_scale)


    clock = pygame.time.Clock()
    running = True
    while running:
        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN:
                if e.key == K_ESCAPE:
                    running = False

        key = pygame.key.get_pressed()

        if key[pygame.K_r]:
            scene_roty += 0.2
        elif key[pygame.K_t]:
            scene_roty -= 0.2

        if key[pygame.K_f]:
            glRotatef(0.5, 1.0, 0.0, 0.0)
        elif key[pygame.K_g]:
            glRotatef(-0.5, 1.0, 0.0, 0.0)


        if key[pygame.K_z]:
            scene_scale += 0.05
        elif key[pygame.K_x]:
            scene_scale -= 0.05



        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        glPushMatrix()
        glScalef(scene_scale,scene_scale,scene_scale)
        glRotatef(scene_roty,0,1,0)
        glCallList(grid)

        glPushMatrix()
        glRotatef(90, 1.0, 0.0, 0.0)
        glScalef(10.0,10.0,2.5)
        glTranslatef(0,0,0)
        glCallList(model_maze)

        glPopMatrix()
        #glTranslatef(0,0,mov_z)
        glPopMatrix()

        pygame.display.flip()
        clock.tick(60)

    glDeleteLists(grid, 1)
    pygame.quit()

if __name__ == "__main__":
    main()'''



'''grid_size = 190
grid_spacing = 1

def load_object(filename):
    model = Path(filename).name
    face_indices = []
    faces = []
    vertices = []
    edges = set()
    with open(filename, 'r') as file:
        for line in file:
            if line.startswith('v '):
                parts = line.strip().split()
                vertex = [float(parts[1]), float(parts[2]), float(parts[3])]
                vertices.append(vertex)
            elif line.startswith('f '):
                parts = line.strip().split()
                face_indices = [int(part) - 1 for part in parts[1:]]
                faces.append(face_indices)
                for i in range(len(face_indices)):
                    edges.add(tuple(sorted((face_indices[i], face_indices[(i + 1) % len(face_indices)]))))
        
        if model == 'maze_large_with_plazes.obj':
            verts_np = np.array(vertices)
            min_v = np.min(verts_np, axis=0)
            max_v = np.max(verts_np, axis=0)
            center = (min_v + max_v) / 2.0

            vertices = [list(np.array(v) - center) for v in vertices]

    return vertices, edges, faces 

def draw_model(path):
    glEnable(GL_POLYGON_OFFSET_FILL)
    glPolygonOffset(1.0, 1.0)

    model_name = os.path.basename(path)
    v, e, f = load_object(path)
    glBegin(GL_LINES)
    for a, b in e:
        glVertex3f(*v[a])
        glVertex3f(*v[b])
    glEnd()

    glColor3f(0.0, 0.1, 0.0)
    glBegin(GL_QUADS)
    for face in f:
        for vertex in face:
            glVertex3fv(v[vertex])
    glEnd()


def draw_grid():
    grid_list = glGenLists(1)
    glNewList(grid_list, GL_COMPILE)
    glEnable(GL_POLYGON_OFFSET_FILL)
    glPolygonOffset(0.9,0.9)
    
    glBegin(GL_QUADS)
    glColor3f(0.4,0.5,0.1)
    glVertex3f(-grid_size,-2,-grid_size)
    glVertex3f(grid_size,-2,-grid_size)
    glVertex3f(grid_size,-2,grid_size)
    glVertex3f(-grid_size,-2,grid_size)
    glEnd()
    glDisable(GL_POLYGON_OFFSET_FILL)

    glLineWidth(1.0)
    glBegin(GL_LINES)
    glColor3f(1.0, 1.0, 1.0)
    
    for x in range(-grid_size, grid_size + 1, grid_spacing):
        glVertex3f(x, -2, -grid_size)
        glVertex3f(x, -2, grid_size)

    for z in range(-grid_size, grid_size + 1, grid_spacing):
        glVertex3f(-grid_size, -2, z)
        glVertex3f(grid_size, -2, z)

    glEnd()
    glEndList()
    return grid_list


def main():
    pygame.init()
    display = (800, 600)
    #mov_z = 0.001

    scene_rotx = 0.0
    scene_roty = 0.0
    scene_rotz = 0.0

    scene_scale = 1.5
    
    pygame.display.set_mode(display, DOUBLEBUF | OPENGL)
    glEnable(GL_DEPTH_TEST)

    # CORRECCIÓN: Configurar la lente de la cámara (Perspectiva)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45, (display[0] / display[1]), 0.1, 500.0)

    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    gluLookAt(0, 30, 80,   # posición de la cámara (alejada y elevada)
              0, 0, 0,     # punto al que mira (ajustá según el centro real de tu maze)
              0, 1, 0)     # vector "arriba"
    
    base = os.path.dirname(__file__)
    obj_maze = os.path.join(base, "tanque", "maze_large_with_plazes.obj")

    model_maze = glGenLists(1)
    glNewList(model_maze, GL_COMPILE)
    draw_model(obj_maze)
    glEndList()
    
    grid = draw_grid()
    #glScale(scene_scale,scene_scale,scene_scale)


    clock = pygame.time.Clock()
    running = True
    while running:
        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN:
                if e.key == K_ESCAPE:
                    running = False

        key = pygame.key.get_pressed()

        if key[pygame.K_r]:
            scene_roty += 0.2
        elif key[pygame.K_t]:
            scene_roty -= 0.2

        if key[pygame.K_f]:
            glRotatef(0.5, 1.0, 0.0, 0.0)
        elif key[pygame.K_g]:
            glRotatef(-0.5, 1.0, 0.0, 0.0)


        if key[pygame.K_z]:
            scene_scale += 0.05
        elif key[pygame.K_x]:
            scene_scale -= 0.05



        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        glPushMatrix()
        glScalef(scene_scale,scene_scale,scene_scale)
        glRotatef(scene_roty,0,1,0)
        glCallList(grid)

        glPushMatrix()
        glRotatef(90, 1.0, 0.0, 0.0)
        glScalef(10.0,10.0,2.5)
        glTranslatef(0,0,0)
        glCallList(model_maze)

        glPopMatrix()
        #glTranslatef(0,0,mov_z)
        glPopMatrix()

        pygame.display.flip()
        clock.tick(60)

    glDeleteLists(grid, 1)
    pygame.quit()

if __name__ == "__main__":
    main()'''

