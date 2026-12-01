extends SceneTree


class Holder:
	signal never

	var u:
		get:
			await never
			return 1

	var i: int:
		get:
			await never
			return 1

	var t: Transform3D:
		get:
			await never
			return Transform3D.IDENTITY


func _init() -> void:
	var h := Holder.new()
	var which: String = OS.get_cmdline_user_args()[0]
	match which:
		"untyped":
			var a = h.u
			print("RESULT untyped: type=", typeof(a), " value=", a)
		"int_to_variant":
			var b = h.i
			print("RESULT int read into untyped local: type=", typeof(b), " value=", b)
		"int_to_int":
			var c: int = h.i
			print("RESULT int into int local: ", c)
		"int_add":
			print("RESULT int + 1: ", h.i + 1)
		"by_name":
			var d = h.get("i")
			print("RESULT get(\"i\"): type=", typeof(d), " value=", d)
		"transform":
			var o: Vector3 = h.t.origin
			print("RESULT transform origin: ", o)
	quit()
