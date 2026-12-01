using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Scripting;

namespace SimplifyIoC.Utils
{
    [AttributeUsage(AttributeTargets.Method)]
    public class BindEventAttribute : PreserveAttribute
    {
        public readonly string eventName;
        public readonly string[] targetNames;

        /// <summary>
        /// bind the event(s) on target member(s) to this method
        /// </summary>
        /// <param name="eventName">The event name to bind</param>
        /// <param name="targetNames">The target field/property names (the event hosts) to bind. Names must resolve to UnityEvent holders.</param>
        public BindEventAttribute(string eventName, params string[] targetNames)
        {
            this.eventName = eventName;
            this.targetNames = targetNames;
        }
    }

    public static class BindEventExtension
    {
        //成员查找按 (Type, name) 缓存（targetNames 解析事件宿主用，两个查找的 FLAGS 相同，共用常量）
        private const BindingFlags _LOOKUP_FLAGS = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic |
                                                  BindingFlags.IgnoreCase;
        private static readonly Dictionary<(Type, string), FieldInfo> _FIELD_LOOKUP = new();
        private static readonly Dictionary<(Type, string), PropertyInfo> _PROPERTY_LOOKUP = new();

        private static FieldInfo GetFieldCached(Type type, string name)
        {
            var key = (type, name);
            if (!_FIELD_LOOKUP.TryGetValue(key, out var value))
            {
                value = type.GetField(name, _LOOKUP_FLAGS);
                _FIELD_LOOKUP[key] = value;
            }
            return value;
        }

        private static PropertyInfo GetPropertyCached(Type type, string name)
        {
            var key = (type, name);
            if (!_PROPERTY_LOOKUP.TryGetValue(key, out var value))
            {
                value = type.GetProperty(name, _LOOKUP_FLAGS);
                _PROPERTY_LOOKUP[key] = value;
            }
            return value;
        }

        public static Action<T, BindEventAttribute, MethodInfo, Type> GetEventMethodParser<T>(this T target)
        {
            return MethodParser;
        }

        private static void MethodParser<T>(T target, BindEventAttribute attribute, MethodInfo method,
            Type targetType)
        {
            if (string.IsNullOrWhiteSpace(attribute.eventName)
                || attribute.targetNames.Length == 0) return;
            //多目标支持：每个 targetName 独立解析、互不影响。
            foreach (var targetName in attribute.targetNames)
            {
                var fieldInfo = GetFieldCached(targetType, targetName);
                if (fieldInfo != null)
                {
                    if (fieldInfo.FieldType.HasElementType)
                    {
                        //是数组
                        var arr = fieldInfo.GetValue(target) as object[];
                        TryAddListener(arr, attribute.eventName, target, method);
                        continue;
                    }
                    if (fieldInfo.FieldType.IsGenericType &&
                             fieldInfo.FieldType.GetGenericTypeDefinition() == typeof(List<>))
                    {
                        //用 IList 拷贝完成数组转换，避免反射调用。
                        var arr = MaterializeArray(fieldInfo.GetValue(target));
                        TryAddListener(arr,attribute.eventName, target, method);
                        continue;
                    }
                    TryAddListener(fieldInfo.GetValue(target), attribute.eventName, target, method);
                    continue;
                }
                var propertyInfo = GetPropertyCached(targetType, targetName);
                if (propertyInfo == null) continue;
                if (propertyInfo.PropertyType.HasElementType)
                {
                    var arr = propertyInfo.GetValue(target) as object[];
                    TryAddListener(arr, attribute.eventName, target, method);
                    continue;
                }

                if (propertyInfo.PropertyType.IsGenericType &&
                    propertyInfo.PropertyType.GetGenericTypeDefinition() == typeof(List<>))
                {
                    //同上：用 IList 拷贝完成数组转换，避免反射调用。
                    var arr = MaterializeArray(propertyInfo.GetValue(target));
                    TryAddListener(arr, attribute.eventName, target, method);
                    continue;
                }
                TryAddListener(propertyInfo.GetValue(target), attribute.eventName, target, method);
            }
            
        }

        private static void TryAddListener(object[] eventSources, string eventName, object handlerTarget,
            MethodInfo method)
        {
            foreach (var eventSource in eventSources)
            {
                TryAddListener(eventSource, eventName, handlerTarget, method);
            }
        }

        private static void TryAddListener(object eventSource, string eventName, object handlerTarget, MethodInfo method)
        {
            var ue = GetEvent(eventSource, eventName);
            if (ue != null) AddListener(ue, handlerTarget, method);
        }

        /// <summary>
        /// 把 List&lt;T&gt; 物化为 object[]：经 IList.CopyTo 拷贝，零反射；元素均为引用类型，无装箱。
        /// </summary>
        private static object[] MaterializeArray(object source)
        {
            if (source is object[] arr) return arr;
            var il = (IList)source;
            var res = new object[il.Count];
            il.CopyTo(res, 0);
            return res;
        }

        //AddListener 的 MethodInfo 按事件类型缓存，避免每次调用都 GetMethod。
        private static readonly Dictionary<Type, MethodInfo> _ADD_LISTENER_CACHE = new();

        /// <summary>
        /// 用公开的 AddListener(UnityAction[...]) 绑定，而不是反射调用
        /// UnityEventBase.AddListener(object, MethodInfo)。后者是 protected 且只有反射引用，
        /// IL2CPP + managed stripping 会把它剥掉（link.xml 对 UnityEngine 引擎程序集不生效），
        /// 打包后 GetMethod 返回 null、绑定静默失效且没有任何报错。
        /// </summary>
        private static void AddListener(UnityEventBase ue, object target, MethodInfo method)
        {
            var type = ue.GetType();
            if (!_ADD_LISTENER_CACHE.TryGetValue(type, out var add))
            {
                add = FindPublicAddListener(type);
                _ADD_LISTENER_CACHE[type] = add;
            }
            if (add == null)
            {
                Debug.LogWarning($"[BindEvent] {type.FullName} 没有可用的公开 AddListener，事件未绑定");
                return;
            }

            try
            {
                var delegateType = add.GetParameters()[0].ParameterType;
                var handler = Delegate.CreateDelegate(delegateType, target, method);
                add.Invoke(ue, new object[] { handler });
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[BindEvent] 绑定 {type.FullName}.{method.Name} 失败：{e.Message}");
            }
        }

        private static MethodInfo FindPublicAddListener(Type eventType)
        {
            foreach (var m in eventType.GetMethods(BindingFlags.Instance | BindingFlags.Public))
            {
                if (m.Name != "AddListener") continue;
                var parameters = m.GetParameters();
                if (parameters.Length == 1 && typeof(Delegate).IsAssignableFrom(parameters[0].ParameterType))
                    return m;
            }
            return null;
        }

        //事件成员查找按 (类型, 名称) 缓存；MemberInfo 为 null 表示确认无此成员。
        private static readonly Dictionary<(Type, string), MemberInfo> _EVENT_MEMBER_CACHE = new();

        private static UnityEventBase GetEvent(object target, string name)
        {
            if (target == null) return null;
            var type = target.GetType();
            var key = (type, name);
            if (!_EVENT_MEMBER_CACHE.TryGetValue(key, out var member))
            {
                member = type.GetField(name, BindingFlags.Instance | BindingFlags.Public)
                         ?? (MemberInfo)type.GetProperty(name, BindingFlags.Instance | BindingFlags.Public);
                _EVENT_MEMBER_CACHE[key] = member;
            }
            switch (member)
            {
                case FieldInfo fieldInfo: return fieldInfo.GetValue(target) as UnityEventBase;
                case PropertyInfo propInfo: return propInfo.GetValue(target) as UnityEventBase;
                default: return null;
            }
        }
    }
}