// 路由实例的登记处。main.js 创建路由后登记，需要做页面跳转的工具模块从这里取。
// 路由模块会引入外壳与状态模块，它们又用到这些工具模块；工具模块若直接引入路由，模块之间会互相引用，
// 开发时热更新会报「Cannot access … before initialization」，所以改由这里转交。
let instance = null

export function registerRouter(router) {
  instance = router
}

export function currentRouter() {
  return instance
}
