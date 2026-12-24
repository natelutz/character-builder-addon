# Character Builder: sets the corrective shapes from the pose, every frame. Put this script on the imported character's root node.
#
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The Character Builder authors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

# The same rule as response.py in the add-on: every joint is read against its own rest, and at rest every shape is off.
extends Node3D

const KEYS := {"knee": [45.0, 90.0, 135.0], "elbow": [65.0, 100.0, 130.0]}
const DOWN := 30.0

# What the skin was made on is read from the skin itself: Godot may give the skeleton another rest pose on import, but the skin keeps the old one.
var skeleton: Skeleton3D
var body: MeshInstance3D
var shape := {}
var bind := {}                                                  # bone: from the body as it was made to the bone


func _ready() -> void:
	skeleton = find_children("*", "Skeleton3D", true, false).front()
	for m: MeshInstance3D in find_children("*", "MeshInstance3D", true, false):
		for i in m.mesh.get_blend_shape_count():
			var n := str(m.mesh.get_blend_shape_name(i))
			if n.begins_with("fix_"):
				shape[n] = i
				body = m
	if skeleton and body:
		var skin := body.skin
		for i in skin.get_bind_count():
			var n := skin.get_bind_name(i)
			bind[str(n) if n else skeleton.get_bone_name(skin.get_bind_bone(i))] = skin.get_bind_pose(i)
		skeleton.skeleton_updated.connect(update)
		update()


func _now(bone: String) -> Transform3D:
	return skeleton.get_bone_global_pose(skeleton.find_bone(bone))


# the direction from one joint to the next: as the body was made, and now as the bone above sees it
func _seen(a: String, b: String, above: String) -> Array[Vector3]:
	var turn: Basis = (_now(above) * bind[above]).basis.orthonormalized()
	var made: Vector3 = bind[b].affine_inverse().origin - bind[a].affine_inverse().origin
	return [made.normalized(), turn.inverse() * (_now(b).origin - _now(a).origin).normalized()]


func _put(n: String, value: float) -> void:
	if n in shape:
		body.set_blend_shape_value(shape[n], clampf(value, 0, 1))


func update() -> void:
	for s: String in ["Left", "Right"]:
		var o := 1.0 if s == "Left" else -1.0
		var e := "_" + s[0]
		for j: Array in [["knee", "LowerLeg", "Foot", "UpperLeg"], ["elbow", "LowerArm", "Hand", "UpperArm"]]:
			var d := _seen(s + j[1], s + j[2], s + j[3])
			var degrees := rad_to_deg(d[0].angle_to(d[1]))
			var at: Array = KEYS[j[0]]
			for i in at.size():
				var before: float = at[i - 1] if i > 0 else 0.0
				var v := clampf((degrees - before) / (at[i] - before), 0, 1)
				if i + 1 < at.size():
					v -= clampf((degrees - at[i]) / (at[i + 1] - at[i]), 0, 1)
				_put("fix_%s%d%s" % [j[0], int(at[i]), e], v)
		# Godot's axes: left is +x, up +y, ahead +z
		var thigh := _seen(s + "UpperLeg", s + "LowerLeg", "Hips")
		_put("fix_hip" + e, rad_to_deg(atan2(thigh[1].z, -thigh[1].y) - atan2(thigh[0].z, -thigh[0].y)) / 90)
		var a := _seen(s + "UpperArm", s + "LowerArm", "UpperChest")
		var arm := a[1]
		var side := maxf(arm.x * o, 0)
		var front := maxf(arm.z, 0)
		var back := maxf(-arm.z - maxf(-a[0].z, 0), 0)
		var whole := maxf(side + front + back, 0.0001)
		var up := rad_to_deg(arm.angle_to(Vector3.DOWN))
		var up0 := rad_to_deg(a[0].angle_to(Vector3.DOWN))
		var raised := clampf((up - up0) / (150 - DOWN), 0, 1)
		_put("fix_armside" + e, raised * side / whole)
		_put("fix_armforward" + e, raised * front / whole)
		_put("fix_armdown" + e, maxf(clampf((up0 - up) / up0, 0, 1), clampf(back / 0.5, 0, 1)))
		_put("fix_armback" + e, rad_to_deg(asin(minf(back, 1))) / 40)
