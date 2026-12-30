extends SceneTree

func _init() -> void:
	var packed: PackedScene = load("res://assets/qa_asset.glb") as PackedScene
	if packed == null:
		push_error("No se pudo cargar res://assets/qa_asset.glb")
		quit(2)
		return
	var root: Node = packed.instantiate()
	if root == null:
		push_error("El GLB no instancio una escena.")
		quit(3)
		return
	get_root().add_child(root)
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(root, meshes)
	if meshes.is_empty():
		push_error("La escena importada no tiene MeshInstance3D.")
		quit(4)
		return
	var aabb := AABB()
	var first := true
	var surfaces := 0
	for mesh in meshes:
		if mesh.mesh == null:
			continue
		surfaces += mesh.mesh.get_surface_count()
		var world: AABB = mesh.global_transform * mesh.get_aabb()
		if first:
			aabb = world
			first = false
		else:
			aabb = aabb.merge(world)
	if first or aabb.size.y <= 0.0:
		push_error("AABB invalida tras importar el GLB.")
		quit(5)
		return
	print("godot_ok meshes=%d surfaces=%d height=%.3f size=%.3f,%.3f,%.3f" % [
		meshes.size(),
		surfaces,
		aabb.size.y,
		aabb.size.x,
		aabb.size.y,
		aabb.size.z,
	])
	root.free()
	quit(0)


func _collect_meshes(node: Node, out: Array[MeshInstance3D]) -> void:
	if node is MeshInstance3D:
		out.append(node)
	for child in node.get_children():
		_collect_meshes(child, out)
