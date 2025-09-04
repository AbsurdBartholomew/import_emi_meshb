import bpy
import struct
import os
import random
import bmesh
from collections import defaultdict

#############################################################################################################
# Helper Functions

UINT32_SIZE = 4
UINT16_SIZE = 2
FLOAT_SIZE = 4
VECTOR3_SIZE = FLOAT_SIZE * 3
VECTOR2_SIZE = FLOAT_SIZE * 2

def read_uint32(file):
    return struct.unpack('I', file.read(UINT32_SIZE))[0]

def read_uint16(file):
    return struct.unpack('H', file.read(UINT16_SIZE))[0]

def read_float(file):
    return struct.unpack('f', file.read(FLOAT_SIZE))[0]

def read_byte(file):
    return struct.unpack('B', file.read(1))[0]

def read_vector3(file):
    return struct.unpack('fff', file.read(VECTOR3_SIZE))

def read_vector2(file):
    return struct.unpack('ff', file.read(VECTOR2_SIZE))

def read_la_string(file):
    str_length = read_uint32(file)
    string = file.read(str_length).decode("ascii")
    print(string)

    return string
#############################################################################################################
# Monkey4 Stuff

BLEND_ADDITIVE = 1024

SYSTEM_WINDOWS = 0
SYSTEM_PS2 = 1

system = SYSTEM_WINDOWS
matassign_list = []

class efmi_boneinfo:
    inc_fac = 0
    joint = 0
    weight = 0.0

class efmi_face:
    indexes = []

def prepare_textures():
    pass

def read_efmi_face(f):
    face_ret = efmi_face()
    global system
    global matassign_list

    flags = read_uint32(f)
    has_texture = read_uint32(f)

    if has_texture == 1:
        tex_id = read_uint32(f)
        #matassign_list.append(tex_id)

    face_length = read_uint32(f)
    face_length = face_length // 3
    
    #for i in range(face_length):
    #    face_ret.indexes.append([1024, 1024, 1024])

    x = 0
    y = 0
    z = 0

    j = 0
    for i in range(face_length):
        if system == SYSTEM_PS2:
            x = read_uint32(f)
            y = read_uint32(f)
            z = read_uint32(f)
        else:
            x = read_uint16(f)
            y = read_uint16(f)
            z = read_uint16(f)
        
        face_ret.indexes.append([x, y, z])

        if has_texture == 1:
            matassign_list.append(tex_id + 1)
        else:
            matassign_list.append(0)
        j += 1
    #print(matassign_list)
    return face_ret.indexes

def read_efmi_mesh(context, filepath, use_some_setting):
    global system
    global matassign_list

    if use_some_setting == False:
        system = SYSTEM_WINDOWS
    else:
        system = SYSTEM_PS2
    # mesh stuff
    vtx_list = []
    tex_vtx_list = []
    face_list = []
    normal_list = []
    #weight_list = []
    color_list = []
    # texture stuff
    tex_names = []
    tex_flags = []
    #material_list = []
    # skel stuff
    bone_name_list = []
    num_bones = 0
    has_bones = 0
    num_bone_info = 0
    bone_info_list = []
    # anim stuff
    # TODO

    print("running read_efmi_data...")
    f = open(filepath, 'rb')

    name = read_la_string(f)
    for chr in name:
        if chr == '\\':
            chr = '/'
    
    mesh_name = name
    radius = read_float(f)
    center = read_vector3(f)

    box_data = read_vector3(f)
    box_data2 = read_vector3(f)

    num_tex_sets = read_uint32(f)
    set_type = read_uint32(f)
    num_textures = read_uint32(f)
    
    for i in range(num_textures):
        tex_names.append(read_la_string(f))
        tex_flags.append(read_uint32(f))
        
        if(tex_flags[i] & ~(BLEND_ADDITIVE)):
            print("Unknown Flag")
            pass
        pass

    prepare_textures()

    type = read_uint32(f)
    assert(type == 19 or type == 18 or type == 3)

    
    num_vertices = read_uint32(f)


    for i in range(num_vertices):
        vtx_list.append(read_vector3(f))
    
    if type != 18:
        for i in range(num_vertices):
            normal_list.append(read_vector3(f))

    for i in range(num_vertices):
        r = int(read_byte(f))
        g = int(read_byte(f))
        b = int(read_byte(f))
        a = int(read_byte(f))

        color_list.append([r,g,b,a])

    if type != 3:
        for i in range(num_vertices):
            tex_vtx_list.append(read_vector2(f))
    
    print(f.tell())
    num_faces = read_uint32(f)
    print(num_faces)
    
    if f.tell() == os.fstat(f.fileno()).st_size:
        num_faces = 0
        face_list = None
        f.close()
        return {"FINISHED"}


    for j in range(num_faces):
        face_list.append(read_efmi_face(f))
        print(num_faces)
    
    has_bones = read_uint32(f)
    if has_bones == 1:
        num_bones = read_uint32(f)
        for i in range(num_bones):
            bone_name_list.append(read_la_string(f))
        
        num_bone_info = read_uint32(f)

        for i in range(num_bone_info):
            bone_info = efmi_boneinfo()
            bone_info.inc_fac = read_uint32(f)
            bone_info.joint = read_uint32(f)
            bone_info.weight = read_float(f)

            bone_info_list.append(bone_info)
    else:
        num_bones = 0
        num_bone_info = 0

    f.close()

    ####################### Mesh Construction #######################
    mesh = bpy.data.meshes.new(mesh_name)
    object = bpy.data.objects.new(mesh_name, mesh)

    object.location = bpy.context.scene.cursor_location
    bpy.context.scene.objects.link(object)

    # VCOL material
    vc = bpy.data.materials.new("vcol")
    object.data.materials.append(vc)

    mesh.vertex_colors.new("Col")

    mesh.from_pydata(vtx_list, [], face_list[0])
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)

    mesh.normals_split_custom_set_from_vertices(normal_list)
    mesh.use_auto_smooth = True

    #object.select = True
    #bpy.context.scene.objects.active = object

    vertex_map = defaultdict(list)
    for poly in mesh.polygons:
        for v_ix, l_ix in zip(poly.vertices, poly.loop_indices):
            vertex_map[v_ix].append(l_ix)
    

    for v_ix, l_ixs in vertex_map.items():
        for l_ix in l_ixs:
            r = color_list[v_ix][0]
            g = color_list[v_ix][1]
            b = color_list[v_ix][2]
            a = color_list[v_ix][3]

            mesh.vertex_colors[0].data[l_ix].color = (r/255,g/255,b/255,a/255)

    # Uvs
    if type != 3:
        vi_uv = {i: uv for i, uv in enumerate(tex_vtx_list)}
        per_loop_list = [0.0] * len(mesh.loops)

        for loop in mesh.loops:
            per_loop_list[loop.index] = vi_uv.get(loop.vertex_index)

        per_loop_list = [uv for pair in per_loop_list for uv in pair]

        mesh.uv_textures.new("UVMap")
        mesh.uv_layers[0].data.foreach_set("uv", per_loop_list)  

        # Materials
        for i in range(num_textures):
            mat = bpy.data.materials.new(name=tex_names[i])
            object.data.materials.append(mat)

            #material_list.append(mat)

        for i in range(len(mesh.polygons)):
            poly = mesh.polygons[i]
            poly.material_index = matassign_list[i]

    bm = bmesh.new()
    bm.from_mesh(mesh)
    
    del vtx_list
    del tex_vtx_list
    del color_list
    del face_list
    del normal_list

    
    # Bones
    #if has_bones == 1:
    #    arm = bpy.data.armatures.new(mesh_name)
    #    arm_object = bpy.data.objects.new(mesh_name, arm)

    #    bpy.context.scene.objects.active = arm_object
    #    bpy.ops.object.mode_set(mode='EDIT', toggle=False)
    #    edit_bones = arm_object.data.edit_bones

    #    for i in range(num_bones):
    #        bone = edit_bones.new(bone_name_list[i])
    #        bone.head = (1.0, 2.0, 0.0)
    #        bone.tail = (1.0, 2.0, 1.0)

    #return {'FINISHED'}

def read_efmi_skel(context, filepath, use_some_setting):
    print("WIP")
    pass

def read_efmi_anim(context, filepath, use_some_setting):
    print("WIP")
    pass

def read_efmi_data(context, filepath, use_some_setting):
    q, extension = os.path.splitext(filepath)
    print(extension)

    if extension == ".meshb":
        read_efmi_mesh(context, filepath, use_some_setting)
    elif extension == ".sklb":
        read_efmi_skel(context, filepath, use_some_setting)
    elif extension == ".animb":
        read_efmi_anim(context, filepath, use_some_setting)

    return {'FINISHED'}

# ImportHelper is a helper class, defines filename and
# invoke() function which calls the file selector.
from bpy_extras.io_utils import ImportHelper
from bpy.props import StringProperty, BoolProperty, EnumProperty
from bpy.types import Operator


class ImportEFMI(Operator, ImportHelper):
    """This appears in the tooltip of the operator and in the generated docs"""
    bl_idname = "import_efmi.meshb"  # important since its how bpy.ops.import_efmi.meshb is constructed
    bl_label = "Import Monkey Island 4 meshb/skelb/animb"

    # ImportHelper mixin class uses this
    filename_ext = ".meshb"

    filter_glob = StringProperty(
        default="*.meshb;*.sklb;*.animb",
        options={'HIDDEN'},
        maxlen=255,  # Max internal buffer length, longer would be clamped.
    )

    # List of operator properties, the attributes will be assigned
    # to the class instance from the operator settings before calling.
    use_setting = BoolProperty(
        name="Read PS2 Format",
        description="VERY prone to freezing - only use this if you KNOW you're reading from the PS2 version",
        default=False,
    )

    def execute(self, context):
        return read_efmi_data(context, self.filepath, self.use_setting)


# Only needed if you want to add into a dynamic menu
def menu_func_import(self, context):
    self.layout.operator(ImportEFMI.bl_idname, text="Monkey Island 4 (.meshb/.sklb/.animb)")


def register():
    bpy.utils.register_class(ImportEFMI)
    bpy.types.INFO_MT_file_import.append(menu_func_import)


def unregister():
    bpy.utils.unregister_class(ImportEFMI)
    bpy.types.INFO_MT_file_import.remove(menu_func_import)


if __name__ == "__main__":
    register()

    # test call
    bpy.ops.import_efmi.meshb('INVOKE_DEFAULT')
