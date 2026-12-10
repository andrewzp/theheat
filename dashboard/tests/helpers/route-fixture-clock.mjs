// Test-only preload for the offline multi-process route fixtures.
const metadata = JSON.parse(process.env.THEHEAT_ROUTE_TEST_CLOCK)
const offset = Date.parse(metadata.fixed_at) - metadata.real_epoch * 1000
if (!Number.isFinite(offset)) throw new Error("Invalid offline route clock")

const RealDate = globalThis.Date
const now = () => Math.trunc(RealDate.now() + offset)
globalThis.Date = new Proxy(RealDate, {
  apply() { return new RealDate(now()).toString() },
  construct(target, args, newTarget) {
    return Reflect.construct(target, args.length ? args : [now()], newTarget)
  },
  get(target, name, receiver) {
    return name === "now" ? now : Reflect.get(target, name, receiver)
  },
})
