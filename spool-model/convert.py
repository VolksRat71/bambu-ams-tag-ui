"""Needs the 3MF from the link in CREDIT.txt, saved here as overture-1kg-spool.3mf, plus trimesh.
3MF -> spool.bin: little-endian int16 triangles, 0.005 mm units, spool axis on X, chip spot straight up on Y."""
import os,numpy as np,trimesh
H=os.path.dirname(os.path.abspath(__file__)); m=trimesh.load(H+'/overture-1kg-spool.3mf').to_geometry()
v=m.vertices-[0,0,33.5]; t=v[m.faces][:,:,[2,0,1]]
assert abs(np.ptp(t[:,:,1])-200)<.5 and abs(t).max()<101
(t*200).round().astype('<i2').tofile(H+'/spool.bin'); print(len(t),'triangles')
