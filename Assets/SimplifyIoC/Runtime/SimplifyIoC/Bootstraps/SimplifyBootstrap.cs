using System;
using SimplifyIoC.Commands;
using SimplifyIoC.Mediations;
using SimplifyIoC.Signals;

//手动启动模式——需调用 Launch()，Launch 时广播 StartupSignal

namespace SimplifyIoC.Bootstraps
{
    public abstract class SimplifyBootstrap : Bootstrap
    {
        private bool _hasStartupCommand;
        /// <summary>
        /// 要控制启动时机就覆写它（记得调 base.Start()），或干脆自己调 <see cref="Bootstrap.Launch"/>。
        /// </summary>
        protected virtual void Start()
        {
            Launch();
        }

        protected void SetStartupCommand<T>() where T : Command
        {
            BindCommand<StartupSignal, T>(true);
            _hasStartupCommand = true;
        }

        protected sealed override void MapBindings()
        {
            base.MapBindings();
            BindCommands();
            BindViews();
            BindSignals();
            BindValues();
        }
        public override void Launch()
        {
            if (!_hasStartupCommand) return;
            injectionBinder.GetInstance<StartupSignal>().Dispatch();
        }
        protected virtual void BindCommands(){}

        protected virtual void BindViews(){}

        protected virtual void BindSignals(){}

        protected virtual void BindValues(){}
        /// <summary>
        /// 信号和命令绑定
        /// </summary>
        /// <typeparam name="S">信号类型</typeparam>
        /// <typeparam name="C">命令类型</typeparam>
        /// <param name="once">该命令是否只执行一次</param>
        /// <param name="crossContext">是否跨域</param>
        protected void BindCommand<S, C>(bool once = false, bool crossContext = false) where S : BaseSignal where C : Command
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.To<C>();
            if (once) binding = binding.Once();
        }
        protected void BindCommand<S, C, D>(bool once = false, bool crossContext = false, bool inSequence = false) where S : BaseSignal where C : Command where D : Command
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.To<C>();
            binding = binding.To<D>();
            if (once) binding = binding.Once();
            if (inSequence) binding = binding.InSequence();
        }
        protected void BindCommand<S, C, D, E>(bool once = false, bool crossContext = false, bool inSequence = false) where S : BaseSignal where C : Command where D : Command where  E : Command
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.To<C>();
            binding = binding.To<D>();
            binding = binding.To<E>();
            if (once) binding = binding.Once();
            if (inSequence) binding = binding.InSequence();
        }
        protected void BindCommand<S, C, D, E, F>(bool once = false, bool crossContext = false, bool inSequence = false) where S : BaseSignal where C : Command where D : Command where E : Command where F : Command
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.To<C>();
            binding = binding.To<D>();
            binding = binding.To<E>();
            binding = binding.To<F>();
            if (once) binding = binding.Once();
            if (inSequence) binding = binding.InSequence();
        }

        /// <summary>
        /// 信号直达处理器的便捷绑定：S 派发时经完整注入链解析 TService 并调用 callback，
        /// 不创建 Command、不进命令链。短路通路没有命令链，故不提供 inSequence 参数。
        /// </summary>
        /// <typeparam name="S">信号类型</typeparam>
        /// <typeparam name="TService">要解析的服务类型</typeparam>
        /// <param name="callback">无载荷处理器</param>
        /// <param name="once">该处理是否只执行一次（与命令路径一致，执行一次后移除绑定）</param>
        /// <param name="crossContext">是否跨域</param>
        protected void BindHandler<S, TService>(Action<TService> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>一个信号载荷的处理器绑定。</summary>
        protected void BindHandler<S, TService, T1>(Action<TService, T1> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>两个信号载荷的处理器绑定。</summary>
        protected void BindHandler<S, TService, T1, T2>(Action<TService, T1, T2> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>三个信号载荷的处理器绑定。</summary>
        protected void BindHandler<S, TService, T1, T2, T3>(Action<TService, T1, T2, T3> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>四个信号载荷的处理器绑定（Signal 支持的上限）。</summary>
        protected void BindHandler<S, TService, T1, T2, T3, T4>(Action<TService, T1, T2, T3, T4> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>弱类型兜底：载荷以 object[] 原样交给 callback，不做个数/类型校验。</summary>
        protected void BindHandler<S, TService>(Action<TService, object[]> callback, bool once = false, bool crossContext = false) where S : BaseSignal
        {
            if (crossContext) BindSignal<S>(true);
            var binding = commandBinder.Bind<S>();
            binding = binding.ToHandler(callback);
            if (once) binding = binding.Once();
        }
        /// <summary>
        /// View和Mediator绑定
        /// </summary>
        /// <typeparam name="V">View类型</typeparam>
        /// <typeparam name="M">Mediator类型</typeparam>
        protected void BindView<V, M>() where V : View where M : Mediator
        {
            mediationBinder.Bind<V>().ToMediator<M>();
        }
        /// <summary>
        /// View和Mediator绑定到View的父类A上
        /// </summary>
        /// <typeparam name="V">View的类型</typeparam>
        /// <typeparam name="M">Mediator类型</typeparam>
        /// <typeparam name="A">View的父类</typeparam>
        protected void BindView<V, M, A>() where V : A where A : View where M : Mediator
        {
            mediationBinder.Bind<V>().ToMediator<M>().ToAbstraction<A>();
        }
        /// <summary>
        /// 绑定为信号单例
        /// 信号为一个特殊的值类型
        /// </summary>
        /// <typeparam name="S">信号类型</typeparam>
        protected void BindSignal<S>(bool crossContext = false) where S : BaseSignal
        {
            BindValue<S>(crossContext);
        }
        /// <summary>
        /// 绑定值类型为单例
        /// </summary>
        /// <typeparam name="V">类型</typeparam>
        /// <param name="crossContext">是否跨域</param>
        protected void BindValue<V>(bool crossContext = false)
        {
            var binding = injectionBinder.Bind<V>().ToSingleton();
            if (crossContext) binding.CrossContext();
        }
        /// <summary>
        /// 绑定值类型到接口
        /// </summary>
        /// <typeparam name="I">接口类型</typeparam>
        /// <typeparam name="V">值类型</typeparam>
        /// <param name="crossContext">是否跨域</param>
        protected void BindValue<I, V>(bool crossContext = false)
        {
            var binding = injectionBinder.Bind<I>().To<V>().ToSingleton();
            if (crossContext) binding.CrossContext();
        }
        /// <summary>
        /// 绑定值类型到指定值
        /// </summary>
        /// <typeparam name="V">类型</typeparam>
        /// <param name="value">值</param>
        /// <param name="name">绑定名称</param>
        /// <param name="crossContext">是否跨域</param>
        protected void BindValue<V>(V value, string name = null, bool crossContext = false)
        {
            var binding = injectionBinder.Bind<V>().ToValue(value);
            if (!string.IsNullOrEmpty(name)) binding.ToName(name);
            if (crossContext) binding.CrossContext();
        }
        //================================
        private class StartupSignal : Signal { }
    }
}