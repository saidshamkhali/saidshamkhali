"""Polished stone: a warm base with soft clouds and thin darker veins."""
import kit


def marble(name, base, vein, rough=.4, scale=3.2):
    mat = kit.material(name, base, rough=rough, sss=.10, coat=.18)
    if mat.get("veined"):
        return mat
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6
    noise.inputs["Distortion"].default_value = 1.4
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    while len(elements) < 5:
        elements.new(.5)
    for element, (at, color) in zip(elements, ((.30, base), (.47, base), (.50, vein), (.53, base), (.80, base))):
        element.position, element.color = at, kit.srgb(color)
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
    mat["veined"] = True
    return mat
