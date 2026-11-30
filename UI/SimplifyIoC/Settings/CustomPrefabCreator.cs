using System;
using SimplifyIoC.Bootstraps;
using SimplifyIoC.UI;
using UnityEngine;

namespace SimplifyIoC.Settings
{
    public abstract class CustomPrefabCreator : ScriptableObject, IPrefabCreator
    {
        [SerializeField]
        private int _priority;
        public int priority => _priority;
        public abstract bool GetUIPrefab(string name, out SimplifyUI prefab);
        public abstract void GetUIPrefab(string name, Action<SimplifyUI> callback);
        public abstract bool GetUIPrefab(Type type, out SimplifyUI prefab);
        public abstract void GetUIPrefab(Type type, Action<SimplifyUI> callback);
        public abstract bool GetBootstrapPrefab(string name, out Bootstrap prefab);
        public abstract void GetBootstrapPrefab(string name, Action<Bootstrap> callback);
    }
}
