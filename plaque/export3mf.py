"""Bambu Studio project-style 3MF (one object, two parts with filament assignments) + binary STL."""
import io
import struct
import uuid
import zipfile
from xml.sax.saxutils import quoteattr, escape
import numpy as np

APP = "BambuStudio-02.00.00.95"
NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')


def mesh_arrays(man):
    mesh = man.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    t = np.asarray(mesh.tri_verts).astype(np.int64)
    return v, t


def write_stl(path, v, t, name="mesh"):
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n
    rec["v"] = tri
    with open(path, "wb") as f:
        f.write(name.encode()[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())


def _mesh_xml(v, t):
    out = io.StringIO()
    out.write("    <mesh>\n     <vertices>\n")
    for x, y, z in v:
        out.write(f'      <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>\n')
    out.write("     </vertices>\n     <triangles>\n")
    for a, b, c in t:
        out.write(f'      <triangle v1="{a}" v2="{b}" v3="{c}"/>\n')
    out.write("     </triangles>\n    </mesh>\n")
    return out.getvalue()


def _u():
    return str(uuid.uuid4())


def write_3mf(path, base, relief, title, bed_center=(170.0, 160.0), thumbnail_png=None,
              part_names=("base (filament 1)", "relief (filament 2)")):
    vb, tb = mesh_arrays(base)
    vr, tr = mesh_arrays(relief)
    allv = np.vstack([vb, vr])
    c = (allv.min(0) + allv.max(0)) / 2          # object origin = bbox centre
    vb, vr = vb - c, vr - c
    zlift = c[2] - allv.min(0)[2]

    ident12 = "1 0 0 0 1 0 0 0 1 0 0 0"
    ident16 = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
    build_tf = f"1 0 0 0 1 0 0 0 1 {bed_center[0]:g} {bed_center[1]:g} {zlift:.6g}"

    obj_model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        ' <resources>\n'
        f'  <object id="1" p:UUID="{_u()}" type="model">\n{_mesh_xml(vb, tb)}  </object>\n'
        f'  <object id="2" p:UUID="{_u()}" type="model">\n{_mesh_xml(vr, tr)}  </object>\n'
        ' </resources>\n <build/>\n</model>\n')

    root_model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        f' <metadata name="Application">{APP}</metadata>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f' <metadata name="Title">{escape(title)}</metadata>\n'
        ' <resources>\n'
        f'  <object id="3" p:UUID="{_u()}" type="model">\n'
        '   <components>\n'
        f'    <component p:path="/3D/Objects/object_1.model" objectid="1" p:UUID="{_u()}" transform="{ident12}"/>\n'
        f'    <component p:path="/3D/Objects/object_1.model" objectid="2" p:UUID="{_u()}" transform="{ident12}"/>\n'
        '   </components>\n'
        '  </object>\n'
        ' </resources>\n'
        f' <build p:UUID="{_u()}">\n'
        f'  <item objectid="3" p:UUID="{_u()}" transform="{build_tf}" printable="1"/>\n'
        ' </build>\n'
        '</model>\n')

    thumb_meta = ('    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>\n'
                  if thumbnail_png else "")
    model_settings = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="3">
    <metadata key="name" value={quoteattr(title)}/>
    <metadata key="extruder" value="1"/>
    <metadata face_count="{len(tb) + len(tr)}"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value={quoteattr(part_names[0])}/>
      <metadata key="matrix" value="{ident16}"/>
      <metadata key="extruder" value="1"/>
      <mesh_stat face_count="{len(tb)}" edges_fixed="0" degenerate_facets="0" facets_reversed="0" backwards_edges="0"/>
    </part>
    <part id="2" subtype="normal_part">
      <metadata key="name" value={quoteattr(part_names[1])}/>
      <metadata key="matrix" value="{ident16}"/>
      <metadata key="extruder" value="2"/>
      <mesh_stat face_count="{len(tr)}" edges_fixed="0" degenerate_facets="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
{thumb_meta}    <model_instance>
      <metadata key="object_id" value="3"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="101"/>
    </model_instance>
  </plate>
  <assemble>
   <assemble_item object_id="3" instance_id="0" transform="{build_tf}" offset="0 0 0" />
  </assemble>
</config>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="config" ContentType="text/xml"/>
</Types>
'''
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
    if thumbnail_png:
        rels += (' <Relationship Target="/Metadata/plate_1.png" Id="rel-2" '
                 'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>\n')
    rels += '</Relationships>\n'
    model_rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
'''
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", root_model)
        z.writestr("3D/_rels/3dmodel.model.rels", model_rels)
        z.writestr("3D/Objects/object_1.model", obj_model)
        z.writestr("Metadata/model_settings.config", model_settings)
        if thumbnail_png:
            z.write(thumbnail_png, "Metadata/plate_1.png")
    return len(tb), len(tr)
