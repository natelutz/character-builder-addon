# Tries exported characters in Godot, out of sight and without any clip pack. The project holds a folder "characters", which the add-on exported into, and face_shapes.json. Once it is imported:
#   godot --headless --path <project> --script res://trial_godot.gd -- first man woman ...    looks at each character, and saves a scene that holds it
#   godot --headless --path <project> --script res://trial_godot.gd -- again man              after another body was exported over man.glb
# Prints one line per check, FAIL where something is wrong. A check's name begins with the requirements it is for.
extends SceneTree

const POSES := 40
var failed := 0


func _initialize() -> void:
	_run()


func _check(what: String, ok: bool, more = "") -> void:
	print("ok    " if ok else "FAIL  ", what, "  ", more)
	failed += 0 if ok else 1


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	await process_frame
	for who in args.slice(1):
		if args[0] == "first":
			await _first(who)
		else:
			await _again(who)
	print(failed, " checks failed")
	quit(1 if failed else 0)


func _parts(body: Node) -> Array:
	return [body.find_children("*", "Skeleton3D", true, false).front(), body.find_children("*", "MeshInstance3D", true, false).front()]


func _first(who: String) -> void:
	var packed := load("res://characters/%s.glb" % who) as PackedScene
	_check("GDT-01, GDT-05  %s: imported and loads" % who, packed != null)
	if packed == null:
		return
	var body := packed.instantiate()
	root.add_child(body)
	await process_frame
	var sk: Skeleton3D = _parts(body)[0]
	var mesh: MeshInstance3D = _parts(body)[1]
	_check("GDT-01  %s: the import gave it its script, with no hand work" % who, body.get_script() != null and str(body.get_script().resource_path).ends_with("character_response.gd"))
	var profile := SkeletonProfileHumanoid.new()
	var lost := range(profile.bone_size).map(func(i: int) -> String: return profile.get_bone_name(i)).filter(func(n: String) -> bool: return sk.find_bone(n) < 0)
	_check("GDT-02  %s: fills Godot's humanoid bones" % who, profile.bone_size == 56 and lost.is_empty(), "%d, missing %s" % [profile.bone_size, lost])
	var wanted: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://face_shapes.json"))
	var have := range(mesh.get_blend_shape_count()).map(func(i: int) -> String: return str(mesh.mesh.get_blend_shape_name(i)))
	var missing: Array = (wanted["arkit"] + wanted["speech"]).filter(func(n: String) -> bool: return not n in have)
	var face := have.filter(func(n: String) -> bool: return not n.begins_with("fix_"))
	_check("FAC-05  %s: every face shape under its own name" % who, missing.is_empty() and face.size() == wanted["arkit"].size() + wanted["speech"].size(), "%d, missing %s" % [face.size(), missing])
	var most := {}
	for surface in mesh.mesh.get_surface_count():
		var at: PackedVector3Array = mesh.mesh.surface_get_arrays(surface)[Mesh.ARRAY_VERTEX]
		var shapes: Array = mesh.mesh.surface_get_blend_shape_arrays(surface)
		for n: String in face:
			var moved: PackedVector3Array = shapes[have.find(n)][Mesh.ARRAY_VERTEX]
			for i in at.size():
				most[n] = maxf(most.get(n, 0.0), minf(at[i].distance_to(moved[i]), moved[i].length()))         # whether Godot keeps the place or the way
	var still := face.filter(func(n: String) -> bool: return most[n] < 0.001 and n != "viseme_sil")            # silence is the face at rest
	_check("FAC-05  %s: and every one moves the face" % who, still.is_empty(), "still: %s" % [still])
	_poses(who, body, sk, mesh)
	# a scene of the user's own that holds the character, and plays a clip on it
	var scene := Node3D.new()
	scene.name = "Scene"
	var held := packed.instantiate()
	held.name = "Someone"
	scene.add_child(held)
	held.owner = scene
	var player := AnimationPlayer.new()
	player.name = "Player"
	scene.add_child(player)
	player.owner = scene
	var clip := Animation.new()
	clip.length = 1.0
	var track := clip.add_track(Animation.TYPE_ROTATION_3D)
	clip.track_set_path(track, "%s:LeftLowerArm" % str(scene.get_path_to(_parts(held)[0])))
	clip.rotation_track_insert_key(track, 0.0, Quaternion.IDENTITY)
	clip.rotation_track_insert_key(track, 1.0, Quaternion(Vector3.UP, 1.5))
	var library := AnimationLibrary.new()
	library.add_animation("bend", clip)
	player.add_animation_library("", library)
	var file := PackedScene.new()
	file.pack(scene)
	ResourceSaver.save(file, "res://scene_%s.tscn" % who)
	FileAccess.open("res://skin_%s.bin" % who, FileAccess.WRITE).store_var(_depth(mesh))
	scene.free()
	body.queue_free()


# random poses: what the character's script makes of them goes into a file, for same_rule.py to hold against the add-on's own rule
func _poses(who: String, body: Node, sk: Skeleton3D, mesh: MeshInstance3D) -> void:
	var dice := RandomNumberGenerator.new()
	dice.seed = 7
	var seen := []
	for pose in POSES:
		for n in ["LeftLowerLeg", "RightLowerLeg", "LeftLowerArm", "RightLowerArm", "LeftUpperLeg", "RightUpperLeg", "LeftUpperArm", "RightUpperArm", "Spine", "Chest"]:
			var i := sk.find_bone(n)
			var turn := Quaternion(Vector3(dice.randfn(), dice.randfn(), dice.randfn()).normalized(), dice.randf_range(0, 0.3 if n in ["Spine", "Chest"] else 1.9))
			sk.set_bone_pose_rotation(i, sk.get_bone_rest(i).basis.get_rotation_quaternion() * turn)
		body.update()
		var values := {}
		for i in mesh.get_blend_shape_count():
			var n := str(mesh.mesh.get_blend_shape_name(i))
			if n.begins_with("fix_"):
				values[n.substr(4)] = mesh.get_blend_shape_value(i)
		var bones := {}
		for i in sk.get_bone_count():
			var n := sk.get_bone_name(i)
			if n in body.bind:
				var made: Transform3D = body.bind[n].affine_inverse()
				var now := sk.get_bone_global_pose(i)
				var t: Basis = (now * body.bind[n]).basis.orthonormalized()
				bones[n] = [[made.origin.x, made.origin.y, made.origin.z], [now.origin.x, now.origin.y, now.origin.z], [t.x.x, t.x.y, t.x.z, t.y.x, t.y.y, t.y.z, t.z.x, t.z.y, t.z.z]]
		seen.append([values, bones])
	sk.reset_bone_poses()
	FileAccess.open("res://seen_%s.json" % who, FileAccess.WRITE).store_string(JSON.stringify(seen))


# how deep the trunk is, front to back, a little above its middle
func _depth(mesh: MeshInstance3D) -> float:
	var box := mesh.get_aabb()
	var low := 9.0
	var high := -9.0
	for surface in mesh.mesh.get_surface_count():
		for p: Vector3 in mesh.mesh.surface_get_arrays(surface)[Mesh.ARRAY_VERTEX]:
			var up := (p.y - box.position.y) / box.size.y
			if absf(p.x) < 0.1 and up > 0.56 and up < 0.64:
				low = minf(low, p.z)
				high = maxf(high, p.z)
	return high - low


func _again(who: String) -> void:
	var scene := load("res://scene_%s.tscn" % who) as PackedScene
	_check("GDT-06  %s: a scene that holds it still loads after it was exported again" % who, scene != null)
	if scene == null:
		return
	var s := scene.instantiate()
	root.add_child(s)
	await process_frame
	var sk: Skeleton3D = _parts(s.get_node("Someone"))[0]
	var mesh: MeshInstance3D = _parts(s.get_node("Someone"))[1]
	var before: float = FileAccess.open("res://skin_%s.bin" % who, FileAccess.READ).get_var()
	_check("GDT-06  %s: and has the changed body" % who, _depth(mesh) > before + 0.03, "belly %.0f mm deep, then %.0f" % [1000 * before, 1000 * _depth(mesh)])
	var player: AnimationPlayer = s.get_node("Player")
	var i := sk.find_bone("LeftLowerArm")
	player.play("bend")
	player.seek(0.0, true)
	var a := sk.get_bone_pose_rotation(i)
	player.seek(0.9, true)
	_check("GDT-06  %s: and its clip still plays" % who, a.angle_to(sk.get_bone_pose_rotation(i)) > 1.0, "%.2f radians" % a.angle_to(sk.get_bone_pose_rotation(i)))
	s.queue_free()
