extends Node3D
# Original mobile driving prototype. Not a BeamNG soft-body simulation.
const WORLD_SIZE := 240.0
const GRID := 32
const ACCEL := 20.0
const BRAKE := 30.0
var car: RigidBody3D
var camera: Camera3D
var speed_label: Label
var gear_label: Label
var damage_label: Label
var vehicle_health := 100.0
var impact_cooldown := 0.0
var gear := "D"
var throttle := 0.0
var brake_input := 0.0
var steer := 0.0
var paused := false
var camera_far := false
var wheel_meshes: Array[MeshInstance3D] = []
var touch_states := {"gas": false, "brake": false, "left": false, "right": false}

func _ready() -> void:
	# Split startup work across frames so mobile browsers can render between stages.
	_build_environment()
	await get_tree().process_frame
	_build_terrain()
	await get_tree().process_frame
	_build_props()
	await get_tree().process_frame
	_build_vehicle()
	await get_tree().process_frame
	_build_camera()
	_build_ui()

func _build_environment() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.22, 0.48, 0.78)
	sky_mat.sky_horizon_color = Color(0.82, 0.76, 0.62)
	sky_mat.ground_bottom_color = Color(0.28, 0.22, 0.15)
	sky_mat.ground_horizon_color = Color(0.72, 0.61, 0.43)
	sky.sky_material = sky_mat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.78, 0.72, 0.62)
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	world.environment = env
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -32, 0)
	sun.light_energy = 1.35
	sun.shadow_enabled = false
	add_child(sun)

func _height(x: float, z: float) -> float:
	return 0.8 * sin(x * 0.035 + sin(z * 0.021) * 1.7) + 0.55 * sin(z * 0.052 + x * 0.013) + 0.22 * sin(x * 0.11 + z * 0.08)

func _build_terrain() -> void:
	var vertices := PackedVector3Array()
	var indices := PackedInt32Array()
	var uvs := PackedVector2Array()
	for z in range(GRID + 1):
		for x in range(GRID + 1):
			var px := (float(x) / GRID - 0.5) * WORLD_SIZE
			var pz := (float(z) / GRID - 0.5) * WORLD_SIZE
			vertices.append(Vector3(px, _height(px, pz), pz))
			uvs.append(Vector2(float(x) / GRID * 12.0, float(z) / GRID * 12.0))
	for z in range(GRID):
		for x in range(GRID):
			var a := z * (GRID + 1) + x
			var b := a + 1
			var c := a + GRID + 1
			var d := c + 1
			indices.append_array(PackedInt32Array([a, c, b, b, c, d]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_INDEX] = indices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.generate_normals()
	var terrain := MeshInstance3D.new()
	terrain.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.62, 0.43, 0.24)
	mat.roughness = 1.0
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	terrain.material_override = mat
	add_child(terrain)
	var ground := StaticBody3D.new()
	ground.name = "TerrainCollision"
	var ground_shape := CollisionShape3D.new()
	var terrain_shape := ConcavePolygonShape3D.new()
	var faces := PackedVector3Array()
	for index in indices:
		faces.append(vertices[index])
	terrain_shape.set_faces(faces)
	ground_shape.shape = terrain_shape
	ground.add_child(ground_shape)
	add_child(ground)

func _mat(color: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.82
	return m

func _add_box(parent: Node3D, size: Vector3, pos: Vector3, color: Color) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position = pos
	mi.material_override = _mat(color)
	parent.add_child(mi)
	return mi

func _build_props() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7331
	for i in range(36):
		var x := rng.randf_range(-105, 105)
		var z := rng.randf_range(-105, 105)
		if abs(x) < 12 and abs(z) < 24:
			continue
		if i % 3 == 0:
			var trunk := MeshInstance3D.new()
			var cyl := CylinderMesh.new()
			cyl.top_radius = 0.13
			cyl.bottom_radius = 0.2
			cyl.height = 2.0
			trunk.mesh = cyl
			trunk.position = Vector3(x, 1.0, z)
			trunk.material_override = _mat(Color(0.28, 0.19, 0.11))
			add_child(trunk)
			var crown := MeshInstance3D.new()
			var sphere := SphereMesh.new()
			sphere.radius = 1.05
			sphere.height = 1.7
			crown.mesh = sphere
			crown.position = Vector3(x, 2.25, z)
			crown.material_override = _mat(Color(0.34, 0.39, 0.19))
			add_child(crown)
		else:
			var rock := MeshInstance3D.new()
			var sphere := SphereMesh.new()
			sphere.radius = rng.randf_range(0.45, 1.5)
			sphere.height = sphere.radius * 1.25
			rock.mesh = sphere
			rock.scale = Vector3(1.5, 0.75, 1.1)
			rock.position = Vector3(x, 0.4, z)
			rock.material_override = _mat(Color(0.48, 0.37, 0.25))
			add_child(rock)

func _build_vehicle() -> void:
	car = RigidBody3D.new()
	car.name = "WhiteOffroadPickup"
	car.mass = 1550.0
	car.linear_damp = 0.12
	car.angular_damp = 2.0
	car.position = Vector3(0, 3.0, 0)
	car.continuous_cd = true
	car.contact_monitor = true
	car.max_contacts_reported = 8
	car.body_entered.connect(_on_car_body_entered)
	add_child(car)
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(1.95, 0.72, 4.25)
	cs.shape = shape
	cs.position = Vector3(0, 0.35, 0)
	car.add_child(cs)
	_add_box(car, Vector3(2.0, 0.72, 4.25), Vector3(0, 0.35, 0), Color(0.88, 0.9, 0.91))
	_add_box(car, Vector3(1.78, 0.82, 1.75), Vector3(0, 1.08, -0.55), Color(0.91, 0.93, 0.94))
	_add_box(car, Vector3(1.65, 0.12, 1.25), Vector3(0, 1.57, -0.52), Color(0.16, 0.23, 0.27))
	_add_box(car, Vector3(1.72, 0.25, 1.35), Vector3(0, 0.82, 1.38), Color(0.82, 0.84, 0.85))
	for x in [-0.98, 0.98]:
		for z in [-1.42, 1.42]:
			var wheel := MeshInstance3D.new()
			var cylinder := CylinderMesh.new()
			cylinder.top_radius = 0.48
			cylinder.bottom_radius = 0.48
			cylinder.height = 0.32
			wheel.mesh = cylinder
			wheel.rotation_degrees.z = 90
			wheel.position = Vector3(x, -0.05, z)
			wheel.material_override = _mat(Color(0.055, 0.06, 0.065))
			car.add_child(wheel)
			wheel_meshes.append(wheel)
	for j in range(2):
		var other := RigidBody3D.new()
		other.mass = 1000.0
		other.position = Vector3(-5.0 + j * 10.0, 2.0, -12.0 - j * 7.0)
		add_child(other)
		var other_shape := CollisionShape3D.new()
		var other_box := BoxShape3D.new()
		other_box.size = Vector3(2.0, 1.1, 4.2)
		other_shape.shape = other_box
		other.add_child(other_shape)
		_add_box(other, Vector3(2.0, 1.1, 4.2), Vector3.ZERO, Color(0.82, 0.85, 0.86))

func _build_camera() -> void:
	camera = Camera3D.new()
	camera.current = true
	camera.fov = 72
	add_child(camera)

func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(root)
	var title := Label.new()
	title.text = "DESERT DRIVE  •  TOXIC DUNES"
	title.position = Vector2(24, 18)
	title.add_theme_font_size_override("font_size", 22)
	title.add_theme_color_override("font_color", Color.WHITE)
	root.add_child(title)
	speed_label = Label.new()
	speed_label.position = Vector2(980, 18)
	speed_label.add_theme_font_size_override("font_size", 30)
	speed_label.add_theme_color_override("font_color", Color.WHITE)
	root.add_child(speed_label)
	gear_label = Label.new()
	gear_label.position = Vector2(1110, 60)
	gear_label.add_theme_font_size_override("font_size", 24)
	gear_label.add_theme_color_override("font_color", Color.GREEN)
	root.add_child(gear_label)
	damage_label = Label.new()
	damage_label.position = Vector2(24, 112)
	damage_label.add_theme_font_size_override("font_size", 22)
	damage_label.add_theme_color_override("font_color", Color(0.55, 1.0, 0.62))
	root.add_child(damage_label)
	_make_hold_button(root, "◀", Vector2(28, 570), Vector2(100, 100), "left")
	_make_hold_button(root, "▶", Vector2(138, 570), Vector2(100, 100), "right")
	_make_hold_button(root, "فرامل", Vector2(890, 570), Vector2(125, 100), "brake")
	_make_hold_button(root, "بنزين", Vector2(1030, 570), Vector2(145, 100), "gas")
	for i in range(3):
		var g: String = ["R", "N", "D"][i]
		var b := Button.new()
		b.text = g
		b.position = Vector2(1120, 150 + i * 58)
		b.size = Vector2(90, 48)
		b.pressed.connect(_set_gear.bind(g))
		root.add_child(b)
	var pause_btn := Button.new()
	pause_btn.text = "Ⅱ"
	pause_btn.position = Vector2(24, 64)
	pause_btn.size = Vector2(72, 48)
	pause_btn.pressed.connect(_toggle_pause)
	root.add_child(pause_btn)
	var cam_btn := Button.new()
	cam_btn.text = "CAM"
	cam_btn.position = Vector2(105, 64)
	cam_btn.size = Vector2(100, 48)
	cam_btn.pressed.connect(_toggle_camera)
	root.add_child(cam_btn)
	var reset_btn := Button.new()
	reset_btn.text = "إعادة السيارة"
	reset_btn.position = Vector2(220, 64)
	reset_btn.size = Vector2(150, 48)
	reset_btn.pressed.connect(_reset_vehicle)
	root.add_child(reset_btn)

func _make_hold_button(root: Control, caption: String, pos: Vector2, size: Vector2, action: String) -> void:
	var b := Button.new()
	b.text = caption
	b.position = pos
	b.size = size
	b.add_theme_font_size_override("font_size", 24)
	b.button_down.connect(func(): touch_states[action] = true)
	b.button_up.connect(func(): touch_states[action] = false)
	root.add_child(b)

func _set_gear(value: String) -> void:
	gear = value

func _toggle_pause() -> void:
	paused = not paused
	get_tree().paused = paused

func _toggle_camera() -> void:
	camera_far = not camera_far

func _reset_vehicle() -> void:
	car.global_transform = Transform3D(Basis.IDENTITY, Vector3(0, 4, 0))
	car.linear_velocity = Vector3.ZERO
	car.angular_velocity = Vector3.ZERO
	car.sleeping = false
	vehicle_health = 100.0
	impact_cooldown = 1.0

func _on_car_body_entered(body: Node) -> void:
	if body.name == "TerrainCollision" or impact_cooldown > 0.0:
		return
	var impact_speed := car.linear_velocity.length()
	if impact_speed > 10.0:
		vehicle_health = maxf(0.0, vehicle_health - (impact_speed - 8.0) * 1.8)
		impact_cooldown = 0.8

func _physics_process(delta: float) -> void:
	if car == null:
		return
	impact_cooldown = maxf(0.0, impact_cooldown - delta)
	throttle = 1.0 if touch_states["gas"] else 0.0
	brake_input = 1.0 if touch_states["brake"] else 0.0
	steer = float(touch_states["right"]) - float(touch_states["left"])
	var forward := -car.global_transform.basis.z
	var forward_speed := car.linear_velocity.dot(forward)
	if gear == "D" and throttle > 0.0:
		car.apply_central_force(forward * ACCEL * (vehicle_health / 100.0) * car.mass)
	elif gear == "R" and throttle > 0.0:
		car.apply_central_force(-forward * ACCEL * 0.55 * (vehicle_health / 100.0) * car.mass)
	if brake_input > 0.0 and car.linear_velocity.length() > 0.1:
		car.apply_central_force(-car.linear_velocity.normalized() * BRAKE * car.mass)
	if gear == "N":
		car.apply_central_force(-car.linear_velocity * car.mass * 0.5)
	var steering_power: float = clampf(abs(forward_speed) / 8.0, 0.0, 1.0)
	if abs(steer) > 0.01:
		car.apply_torque(Vector3.UP * -steer * 2600.0 * steering_power)
	if car.global_position.y < -8.0:
		car.global_position = Vector3(0, 4, 0)
		car.linear_velocity = Vector3.ZERO
	speed_label.text = str(int(abs(forward_speed) * 3.6)) + " km/h"
	gear_label.text = "GEAR  " + gear
	damage_label.text = "سلامة السيارة: " + str(int(vehicle_health)) + "%"
	damage_label.add_theme_color_override("font_color", Color(0.55, 1.0, 0.62) if vehicle_health > 60.0 else Color(1.0, 0.72, 0.25) if vehicle_health > 25.0 else Color(1.0, 0.3, 0.25))
	var offset := Vector3(0, 5.0, 10.0) if not camera_far else Vector3(0, 9.0, 17.0)
	var target := car.global_position + car.global_transform.basis * offset
	camera.global_position = camera.global_position.lerp(target, min(delta * 4.0, 1.0))
	camera.look_at(car.global_position + Vector3(0, 1.0, 0), Vector3.UP)
	for wheel in wheel_meshes:
		wheel.rotate_x(forward_speed * delta / 0.48)
