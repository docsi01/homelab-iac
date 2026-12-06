output "nodes" {
  value = { for name, n in local.nodes : name => { ip = n.ip, role = n.role } }
}