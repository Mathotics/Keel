import { useEffect, useRef, useState } from "react";
import { StatusBar } from "expo-status-bar";
import * as Device from "expo-device";
import * as LocalAuthentication from "expo-local-authentication";
import * as SecureStore from "expo-secure-store";
import {
  ActivityIndicator,
  Alert,
  AppState,
  BackHandler,
  Modal,
  PanResponder,
  Platform,
  Linking,
  Pressable,
  RefreshControl,
  ScrollView,
  StatusBar as NativeStatusBar,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";

import { canRunQuery, loadBacklog, loadBoards, loadCalendarIssues, loadCatalog, loadCompletedAt, loadGanttLinks, loadInboxIssues, loadIssueDetail, loadProfile, loadProjectSprints, loadSnapshots, loadWidgets, login, read, readAll, renameLabel, requestPasswordReset, requestUsername, revokeToken, runQuery, send } from "./src/api";
import { backlogView } from "./src/backlog";
import { boardView } from "./src/board";
import { calendarView, focusForView, moveFocus } from "./src/calendar";
import { ganttView, focusForView as ganttFocusForView, moveFocus as ganttMoveFocus } from "./src/gantt";
import { linkMap } from "./src/linkmap";
import { wbsView } from "./src/wbs";
import { inboxView } from "./src/inbox";
import { CHART_CHOICES, pieSlices } from "./src/charts";
import { NO_WIDGETS, QUERY_DENIED, SQL_TABLE, SQL_TYPES, defaultWidgets, foldStoreKey, homeCards, missingInbox, nextSort, parseFolded, parseSqlCache, parseWidgets, sqlCacheKey, widgetsKey } from "./src/widgets";
import { findView } from "./src/find";
import { blankFilter, filterMenus, labelOptions, peopleOptions, projectOptions, sprintOptions, toggleChoice } from "./src/filters";
import { BASES, DELETE_BODY, DELETE_TITLE, DELETED, FREQS, MONTHS, PRIORITIES, SCOPES, SPAWNS, WEEKDAYS, blankItem, blankRecipe, childTypeOf, parentChoices, prepareRecipe, recipeFromSeries, seriesView } from "./src/series";
import { completionNotice, NEEDS_CONNECTION, planningView, prepareSprint, prepareSprintUpdate, sprintDetail } from "./src/planning";
import { healthUrl, isConnected, parseOrigin } from "./src/origin";
import { connectionMode, forcedOffline, reachability, reachabilityKnown, setForcedOffline, setReachable, shouldStayOffline, subscribeReachability } from "./src/reach";
import { ALWAYS, ON_LAUNCH, ON_RESUME, shouldUnlock } from "./src/lock";
import { applyPasswordEdit, maskPassword } from "./src/password";
import { NEEDS_CONNECTION as ACCOUNT_OFFLINE, deviceWhen, isThisPhone, preparePassword, prepareProfile } from "./src/account";
import { PHONE_NOTE, appBarSlots, bellState, mergeInbox, noticeCacheKey, noticeList, openNotice, preferenceBody, preferenceRows, togglePreference, viewedNotices, withoutNotice } from "./src/notifications";
import { phoneDelivery, phoneSetup, pushIsFresh, pushIssueId } from "./src/phone";
import {
  absorbRules,
  bag,
  bodyFromForm,
  chooseReminderPhone,
  chooseReminderServer,
  deleteRule,
  firesForIssues,
  formFromRule,
  formatWall,
  markDelivered,
  parseWall,
  putRule,
  queueState,
  reminderConflict,
  reminderIsOn,
  resolveRule,
  savedIssues,
  snoozeStamp,
  unseenCatchUps,
} from "./src/reminders";
import {
  CADENCES,
  CURRENCIES,
  NEEDS_CONNECTION as PROJECT_OFFLINE,
  prepareProjectReadme,
  prepareProjectUpdate,
} from "./src/project";
import {
  prepareNoteComment,
  prepareNotePage,
  prepareNoteSection,
  selectedPage,
} from "./src/notes";
import { NO_ACTIVE_SPRINT, NO_ISSUES, NO_PROJECTS, foldedStories } from "./src/work";
import {
  NOT_ON_SERVER,
  absorbIssues,
  choosePhone,
  chooseServer,
  discardIssue,
  dropProject,
  dropQueueItem,
  emptyStore,
  forgetProject,
  enableProject,
  findIssue,
  findSeries,
  hasWaiting,
  queueComment,
  queueCreate,
  queueDelete,
  queueRecreate,
  queueRemoveComment,
  queueSeries,
  queueUpdate,
  newClientKey,
  rememberSeries,
  savedSeries,
  seriesKnown,
  presentQueue,
  conflictView,
  rememberDetail,
  renameProject,
  retainUpload,
  storeKey,
  workView,
} from "./src/offline";
import { pullLibrary } from "./src/sync";
import { inputWhen, prepareCreate, prepareUpdate, assignableSprints, createOpening, createSeedForSprint, defaultSprintId, openingSprints, sprintsForCreate, untouchedCost } from "./src/create";
import { LOOKUP_ISSUE, LOOKUP_PERSON, LOOKUP_PROJECT, issueLabel, lookupDirty, projectLabel, suggestIssues, suggestPeople, suggestProjects } from "./src/lookup";
import { LICENSE_TEXT } from "./src/license";
import { formatWhen, monthCells, monthTitle, readWhen, shiftMonth, WEEKDAYS as CALENDAR_DAYS, wrapUnit } from "./src/when";
import { formatMinutes, formatMoney, amountForEditing, amountForIdle, issueKeyParts, leaveIssuePrompt, linkEnds, parseMarkdown, projectCurrency, savedIssueId } from "./src/issue";
import { claimsMenuDismiss, claimsPageBack, notePhase, releasesMenuDismiss, releasesPageBack } from "./src/swipe";

const ADDRESS_KEY = "keel.serverAddress";
const LOCK_KEY = "keel.lockSetting";
const TOKEN_KEY = "keel.token";
const TOKEN_ID_KEY = "keel.tokenId";
const NAME_KEY = "keel.displayName";
const LABEL_KEY = "keel.label";
const USER_ID_KEY = "keel.userId";
const OFFLINE_KEY = "keel.forceOffline";
const CONNECTED = "Connected";
const FAILED = "Could not connect.";
const TOP_INSET = Platform.OS === "android" ? NativeStatusBar.currentHeight || 24 : 44;
const MENU_PHASES = ["home", "projects", "board", "find", "backlog", "sprints", "calendar", "gantt", "wbs", "links", "schedules"];
const TAB_PHASES = ["home", "projects", "board", "find", "backlog", "sprints", "calendar", "gantt", "wbs", "links", "schedules"];
const CREATE_PHASES = ["home", "projects", "board", "backlog", "find", "calendar", "gantt", "wbs", "links", "sprints", "sprint", "schedules"];
const MARKS = ["#0068B0", "#7C3AED", "#0F7A73", "#DB2777", "#D97706"];

const LOCK_OPTIONS = [
  { id: ALWAYS, title: "Remain unlocked" },
  { id: ON_RESUME, title: "Unlock after switching away" },
  { id: ON_LAUNCH, title: "Unlock after the app is closed" },
];

function deviceLabel() {
  const name = (Device.deviceName || Device.modelName || "Android").trim();
  return (name || "Android").slice(0, 100);
}

export default function App() {
  const [phase, setPhase] = useState("booting");
  const [address, setAddress] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [tone, setTone] = useState("idle");
  const [busy, setBusy] = useState(false);
  const [account, setAccount] = useState(null);
  const [lockSetting, setLockSetting] = useState(ON_LAUNCH);
  const [hasDeviceLock, setHasDeviceLock] = useState(false);
  const [draftLabel, setDraftLabel] = useState("");
  const [issueId, setIssueId] = useState(null);
  const [library, setLibrary] = useState(emptyStore());
  const [libraryReady, setLibraryReady] = useState(false);
  const [workError, setWorkError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const prompting = useRef(false);
  const listPhase = useRef("home");
  const queueFrom = useRef("home");
  const issueBackRef = useRef(null);
  const requestBackRef = useRef(() => false);
  const canSwipeBackRef = useRef(false);
  const drawerOpenRef = useRef(false);
  const lastBackAt = useRef(0);
  const leavingIssue = useRef(false);
  const historyRef = useRef([]);
  const phaseTrack = useRef("booting");
  const restoringRef = useRef(false);
  const pageBack = useRef(
    PanResponder.create({
      onMoveShouldSetPanResponderCapture: (_event, gesture) =>
        canSwipeBackRef.current && !drawerOpenRef.current && claimsPageBack(gesture),
      onPanResponderRelease: (_event, gesture) => {
        if (!canSwipeBackRef.current || drawerOpenRef.current || !releasesPageBack(gesture)) {
          return;
        }
        requestBackRef.current();
      },
      onPanResponderTerminationRequest: () => false,
      onShouldBlockNativeResponder: () => true,
    }),
  ).current;
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [online, setOnline] = useState(false);
  const [forceOffline, setForceOffline] = useState(false);
  const [remoteIssues, setRemoteIssues] = useState(null);
  const [inboxMode, setInboxMode] = useState("offline");
  const [remoteBoards, setRemoteBoards] = useState(null);
  const [boardMode, setBoardMode] = useState("offline");
  const [boardProjectId, setBoardProjectId] = useState(null);
  const [accountView, setAccountView] = useState(null);
  const [accountLink, setAccountLink] = useState("loading");
  const [notices, setNotices] = useState([]);
  const [noticeError, setNoticeError] = useState("");
  const [phoneAlert, setPhoneAlert] = useState(phoneSetup(null));
  const [reminderNote, setReminderNote] = useState("");
  const [snoozeIssueId, setSnoozeIssueId] = useState(null);
  const [snoozeUntil, setSnoozeUntil] = useState("");
  const [settingsProjectId, setSettingsProjectId] = useState(null);
  const [settingsProject, setSettingsProject] = useState(null);
  const [settingsLink, setSettingsLink] = useState("loading");
  const [notesTree, setNotesTree] = useState(null);
  const [notesLink, setNotesLink] = useState("loading");
  const [notesPageId, setNotesPageId] = useState(null);
  const [notesComments, setNotesComments] = useState([]);
  const notesFrom = useRef("project");
  const [remoteBacklog, setRemoteBacklog] = useState(null);
  const [remoteSprints, setRemoteSprints] = useState(null);
  const [backlogMode, setBacklogMode] = useState("offline");
  const [backlogProjectId, setBacklogProjectId] = useState(null);
  const [planningSprints, setPlanningSprints] = useState(null);
  const [planningMode, setPlanningMode] = useState("offline");
  const [planningProjectId, setPlanningProjectId] = useState(null);
  const [openSprint, setOpenSprint] = useState(null);
  const [createSeed, setCreateSeed] = useState(null);
  const [sprintNotice, setSprintNotice] = useState("");
  const [findResult, setFindResult] = useState(null);
  const [remoteCalendar, setRemoteCalendar] = useState(null);
  const [completedAt, setCompletedAt] = useState(null);
  const [calendarLink, setCalendarLink] = useState("offline");
  const [calendarProjectId, setCalendarProjectId] = useState(null);
  const [calendarViewName, setCalendarViewName] = useState("month");
  const [calendarWhen, setCalendarWhen] = useState("start");
  const [calendarFocus, setCalendarFocus] = useState(localToday);
  const [remoteGantt, setRemoteGantt] = useState(null);
  const [ganttLinks, setGanttLinks] = useState([]);
  const [ganttLink, setGanttLink] = useState("offline");
  const [ganttProjectId, setGanttProjectId] = useState(null);
  const [ganttViewName, setGanttViewName] = useState("month");
  const [ganttFocus, setGanttFocus] = useState(localToday);
  const [remoteWbs, setRemoteWbs] = useState(null);
  const [wbsSprints, setWbsSprints] = useState([]);
  const [wbsLink, setWbsLink] = useState("offline");
  const [wbsProjectId, setWbsProjectId] = useState(null);
  const [wbsLayout, setWbsLayout] = useState("outline");
  const [wbsBreakdown, setWbsBreakdown] = useState("parent");
  const [wbsSeries, setWbsSeries] = useState([]);
  const [wbsFields, setWbsFields] = useState(["type", "status"]);
  const [wbsExplicit, setWbsExplicit] = useState(false);
  const [remoteLinks, setRemoteLinks] = useState(null);
  const [linkEdges, setLinkEdges] = useState([]);
  const [linkMode, setLinkMode] = useState("offline");
  const [linkProjectId, setLinkProjectId] = useState(null);
  const [remoteSeries, setRemoteSeries] = useState(null);
  const [scheduleLink, setScheduleLink] = useState("offline");
  const [scheduleProjectId, setScheduleProjectId] = useState(null);
  const [openSeries, setOpenSeries] = useState(null);
  const [recipe, setRecipe] = useState(blankRecipe);
  const [recipeMode, setRecipeMode] = useState("create");
  const [recipeScope, setRecipeScope] = useState("series");
  const [recipeIssue, setRecipeIssue] = useState(null);
  const [scheduleNotice, setScheduleNotice] = useState("");
  const [listFilter, setListFilter] = useState(blankFilter);
  const [filterSprints, setFilterSprints] = useState([]);
  const [homeWidgets, setHomeWidgets] = useState(null);
  const [homeFolded, setHomeFolded] = useState([]);
  const [homeSorts, setHomeSorts] = useState({});
  const [sqlResults, setSqlResults] = useState({});
  const sqlResultsRef = useRef({});
  const [canAddSql, setCanAddSql] = useState(false);
  const [widgetForm, setWidgetForm] = useState(null);
  const accountRef = useRef(null);
  const phaseRef = useRef("booting");
  const openedPushRef = useRef(false);
  const libraryRef = useRef(emptyStore());
  const armChain = useRef(Promise.resolve());
  const reminderAsked = useRef(null);
  const applyReminderRef = useRef(async () => null);
  const libraryGen = useRef(0);
  const librarySyncedAt = useRef(0);
  const syncTail = useRef(Promise.resolve());
  const refreshGate = useRef(Promise.resolve());
  const probeRef = useRef(() => {});
  const lockRef = useRef(ON_LAUNCH);
  const deviceLockRef = useRef(false);

  useEffect(() => {
    accountRef.current = account;
  }, [account]);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    if (!account) {
      return undefined;
    }
    const subscription = BackHandler.addEventListener("hardwareBackPress", () => {
      if (drawerOpenRef.current) {
        return false;
      }
      return requestBackRef.current();
    });
    return () => subscription.remove();
  }, [account]);

  useEffect(() => {
    lockRef.current = lockSetting;
  }, [lockSetting]);

  useEffect(() => {
    deviceLockRef.current = hasDeviceLock;
  }, [hasDeviceLock]);

  useEffect(() => {
    let active = true;
    boot()
      .then((next) => {
        if (active) {
          applyBoot(next);
        }
      })
      .catch(() => {
        if (active) {
          setMessage("Enter the server address.");
          setPhase("signedOut");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => subscribeReachability(setOnline), []);

  useEffect(() => {
    const origin = account && account.origin;
    if (!origin) {
      setReachable(false);
      return undefined;
    }
    let stopped = false;
    async function probe() {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 5000);
      try {
        const response = await fetch(healthUrl(origin), { signal: controller.signal });
        let body = null;
        try {
          body = await response.json();
        } catch {
          body = null;
        }
        if (!stopped) {
          setReachable(response.ok && isConnected(body));
        }
      } catch {
        if (!stopped) {
          setReachable(false);
        }
      } finally {
        clearTimeout(timer);
      }
    }
    probe();
    probeRef.current = probe;
    const interval = setInterval(probe, 15000);
    return () => {
      stopped = true;
      clearInterval(interval);
    };
  }, [account]);

  useEffect(() => {
    const sub = AppState.addEventListener("change", (next) => {
      if (next === "active") {
        probeRef.current();
        if (libraryRef.current) {
          armReminders(libraryRef.current);
        }
      }
      if (next !== "active" || prompting.current) {
        return;
      }
      if (
        shouldUnlock({
          signedIn: accountRef.current !== null,
          setting: lockRef.current,
          hasDeviceLock: deviceLockRef.current,
          event: "resume",
        })
      ) {
        promptUnlock();
      }
    });
    return () => sub.remove();
  }, []);

  async function boot() {
    const [savedAddress, savedLock, savedOffline, token, tokenId, displayName, label, userId, level] =
      await Promise.all([
        AsyncStorage.getItem(ADDRESS_KEY),
        AsyncStorage.getItem(LOCK_KEY),
        AsyncStorage.getItem(OFFLINE_KEY),
        SecureStore.getItemAsync(TOKEN_KEY),
        SecureStore.getItemAsync(TOKEN_ID_KEY),
        SecureStore.getItemAsync(NAME_KEY),
        SecureStore.getItemAsync(LABEL_KEY),
        SecureStore.getItemAsync(USER_ID_KEY),
        LocalAuthentication.getEnrolledLevelAsync(),
      ]);
    const setting = savedLock || ON_LAUNCH;
    const enrolled = level !== LocalAuthentication.SecurityLevel.NONE;
    const parsed = savedAddress ? parseOrigin(savedAddress) : null;
    const signedIn =
      token && tokenId && displayName && label && parsed && parsed.ok
        ? {
            token,
            tokenId,
            displayName,
            label,
            origin: parsed.origin,
            userId: userId || null,
          }
        : null;
    return { savedAddress: savedAddress || "", setting, enrolled, signedIn, forceOffline: savedOffline === "1" };
  }

  function applyBoot(next) {
    setForcedOffline(next.forceOffline);
    setForceOffline(next.forceOffline);
    setAddress(next.savedAddress);
    setLockSetting(next.setting);
    setHasDeviceLock(next.enrolled);
    setAccount(next.signedIn);
    if (!next.savedAddress) {
      setMessage("Enter the server address.");
    }
    if (
      shouldUnlock({
        signedIn: next.signedIn !== null,
        setting: next.setting,
        hasDeviceLock: next.enrolled,
        event: "launch",
      })
    ) {
      promptUnlock();
      return;
    }
    listPhase.current = "home";
    setPhase(next.signedIn ? "home" : "signedOut");
  }

  async function promptUnlock() {
    if (prompting.current) {
      return;
    }
    prompting.current = true;
    setPhase("locked");
    try {
      const result = await LocalAuthentication.authenticateAsync({
        promptMessage: "Unlock Keel",
        cancelLabel: "Cancel",
        disableDeviceFallback: false,
      });
      listPhase.current = "home";
      setPhase(result.success ? "home" : "locked");
    } catch {
      setPhase("locked");
    } finally {
      prompting.current = false;
    }
  }

  function onAddressChange(value) {
    setAddress(value);
    setTone("idle");
    setMessage(value.trim() ? "" : "Enter the server address.");
  }

  async function onCheck() {
    const parsed = parseOrigin(address);
    if (!parsed.ok) {
      setTone("error");
      setMessage(parsed.message);
      if (!address.trim()) {
        await AsyncStorage.removeItem(ADDRESS_KEY);
      }
      return;
    }
    await AsyncStorage.setItem(ADDRESS_KEY, parsed.origin);
    setAddress(parsed.origin);
    setBusy(true);
    setMessage("");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch(healthUrl(parsed.origin), {
        signal: controller.signal,
      });
      let body = null;
      try {
        body = await response.json();
      } catch {
        body = null;
      }
      if (response.ok && isConnected(body)) {
        setReachable(true);
        setTone("ok");
        setMessage(CONNECTED);
      } else {
        setReachable(false);
        setTone("error");
        setMessage(FAILED);
      }
    } catch {
      setReachable(false);
      setTone("error");
      setMessage(FAILED);
    } finally {
      clearTimeout(timer);
      setBusy(false);
    }
  }

  async function onForgotPassword() {
    const parsed = parseOrigin(address);
    if (!parsed.ok) {
      setTone("error");
      setMessage(parsed.message);
      return;
    }
    if (!username.trim()) {
      setTone("error");
      setMessage("Enter a username.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const body = await requestPasswordReset(parsed.origin, username.trim());
      setTone("ok");
      setMessage(body.notice);
    } catch (error) {
      setTone("error");
      setMessage(error instanceof Error ? error.message : "Could not connect.");
    } finally {
      setBusy(false);
    }
  }

  async function onForgotUsername(email) {
    const parsed = parseOrigin(address);
    if (!parsed.ok) {
      setTone("error");
      setMessage(parsed.message);
      return;
    }
    const addressText = String(email || "").trim();
    if (!addressText) {
      setTone("error");
      setMessage("Enter an email address.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const body = await requestUsername(parsed.origin, addressText);
      setTone("ok");
      setMessage(body.notice);
    } catch (error) {
      setTone("error");
      setMessage(error instanceof Error ? error.message : "Could not connect.");
    } finally {
      setBusy(false);
    }
  }

  async function onSignIn() {
    const parsed = parseOrigin(address);
    if (!parsed.ok) {
      setTone("error");
      setMessage(parsed.message);
      return;
    }
    if (!username.trim() || !password) {
      setTone("error");
      setMessage("Enter your username and password.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const body = await login(
        parsed.origin,
        username.trim(),
        password,
        deviceLabel(),
      );
      await SecureStore.setItemAsync(TOKEN_KEY, body.token);
      await SecureStore.setItemAsync(TOKEN_ID_KEY, String(body.token_id));
      await SecureStore.setItemAsync(NAME_KEY, body.display_name);
      await SecureStore.setItemAsync(LABEL_KEY, body.label);
      await AsyncStorage.setItem(ADDRESS_KEY, parsed.origin);
      setAccount({
        token: body.token,
        tokenId: String(body.token_id),
        displayName: body.display_name,
        label: body.label,
        origin: parsed.origin,
        userId: null,
      });
      setPassword("");
      setTone("idle");
      setMessage("");
      listPhase.current = "home";
      setPhase("home");
    } catch (error) {
      setTone("error");
      setMessage(
        error.message === "Sign in."
          ? "This server does not accept app sign-in yet."
          : error.message || FAILED,
      );
    } finally {
      setBusy(false);
    }
  }

  function onSignOut() {
    const waiting = hasWaiting(library);
    Alert.alert(
      "Sign out",
      waiting
        ? "Changes waiting on this phone stay here and upload the next time you sign in. Sign out?"
        : "Sign out of Keel on this phone?",
      [
        { text: "Cancel", style: "cancel" },
        { text: "Sign out", style: "destructive", onPress: signOut },
      ],
    );
  }

  async function signOut() {
    if (!account) {
      return;
    }
    setBusy(true);
    try {
      await revokeToken(account.origin, account.token, account.tokenId);
    } catch (error) {
      if (error.status !== 401) {
        setTone("error");
        setMessage(error.message || FAILED);
        setBusy(false);
        return;
      }
    }
    await clearAccount();
    setBusy(false);
  }

  async function clearAccount() {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    await SecureStore.deleteItemAsync(TOKEN_ID_KEY);
    await SecureStore.deleteItemAsync(NAME_KEY);
    await SecureStore.deleteItemAsync(LABEL_KEY);
    await SecureStore.deleteItemAsync(USER_ID_KEY);
    setAccount(null);
    setPassword("");
    setMessage("");
    setTone("idle");
    setPhase("signedOut");
  }

  function adoptLibrary(store) {
    libraryGen.current += 1;
    libraryRef.current = store;
    setLibrary(store);
    armReminders(store);
  }

  async function persistLibrary(userId, store) {
    const current = libraryRef.current;
    const delivered = current && current.reminders && current.reminders.delivered;
    let next = store;
    if (delivered && next) {
      next = JSON.parse(JSON.stringify(next));
      next.reminders = next.reminders || {
        defaultRule: null,
        seriesRules: [],
        issueRules: [],
        states: [],
        queue: [],
        delivered: {},
      };
      next.reminders.delivered = { ...delivered, ...(next.reminders.delivered || {}) };
    }
    adoptLibrary(next);
    if (userId) {
      await AsyncStorage.setItem(storeKey(userId), JSON.stringify(next));
    }
  }

  function armReminders(store) {
    if (!store) {
      return;
    }
    const ticket = libraryGen.current;
    const snapshot = JSON.parse(JSON.stringify(store));
    armChain.current = armChain.current.catch(() => {}).then(() => schedulePhoneReminders(snapshot, ticket));
  }

  async function schedulePhoneReminders(store, ticket) {
    let Notifications;
    try {
      Notifications = require("expo-notifications");
    } catch {
      return;
    }
    try {
      if (Platform.OS === "android") {
        await Notifications.setNotificationChannelAsync("keel-reminders", {
          name: "Reminders",
          importance: Notifications.AndroidImportance.HIGH,
        });
        if (Notifications.setNotificationCategoryAsync) {
          await Notifications.setNotificationCategoryAsync("reminder", [
            { identifier: "snooze", buttonTitle: "Snooze", options: { opensAppToForeground: true } },
            {
              identifier: "dismiss",
              buttonTitle: "Dismiss",
              options: { isDestructive: true, opensAppToForeground: false },
            },
          ]);
        }
      }
      let permission = reminderAsked.current;
      if (!permission) {
        permission = await Notifications.getPermissionsAsync();
        if (!permission || permission.status !== "granted") {
          permission = await Notifications.requestPermissionsAsync();
        }
        reminderAsked.current = permission;
      }
      if (!permission || permission.status !== "granted") {
        setReminderNote("Notifications are blocked. Allow them for Keel in Android settings. If exact alarms are off, reminders may be late.");
        return;
      }
      setReminderNote("If exact alarms are off for Keel, reminders may be late.");
      if (libraryGen.current !== ticket) {
        return;
      }
      const scheduled = await Notifications.getAllScheduledNotificationsAsync();
      await Promise.all(
        (scheduled || [])
          .filter((item) => String(item.identifier || "").startsWith("reminder-"))
          .map((item) => Notifications.cancelScheduledNotificationAsync(item.identifier)),
      );
      const reminders = bag(store);
      const now = new Date();
      const fires = firesForIssues(savedIssues(store), reminders, now, true);
      const fresh = unseenCatchUps(fires, reminders);
      if (fresh.length && libraryGen.current === ticket) {
        const marked = markDelivered(store, fresh);
        libraryRef.current = marked;
        setLibrary(marked);
        const person = accountRef.current;
        if (person && person.userId) {
          await AsyncStorage.setItem(storeKey(person.userId), JSON.stringify(marked));
        }
      }
      const triggerFor = (date) => {
        if (Notifications.SchedulableTriggerInputTypes && Notifications.SchedulableTriggerInputTypes.DATE) {
          return {
            type: Notifications.SchedulableTriggerInputTypes.DATE,
            date,
            channelId: "keel-reminders",
          };
        }
        return { date, channelId: "keel-reminders" };
      };
      const upcoming = fires.filter((fire) => !fire.catch_up && parseWall(fire.at) > now);
      const soon = new Date(Date.now() + 1500);
      const shown = fresh.map((fire, index) => ({
        ...fire,
        at: formatWall(soon),
        slot: index,
      }));
      for (const fire of shown.concat(upcoming)) {
        if (libraryGen.current !== ticket) {
          return;
        }
        const when = fire.slot == null ? parseWall(fire.at) : soon;
        if (!when) {
          continue;
        }
        await Notifications.scheduleNotificationAsync({
          identifier: `reminder-${fire.issue_id}-${fire.at}-${fire.slot == null ? "plan" : `catch-${fire.slot}`}`,
          content: {
            title: fire.issue_key || "Reminder",
            body: [fire.issue_title, (fire.reasons || []).join(", ")].filter(Boolean).join("\n"),
            data: { kind: "reminder", issueId: fire.issue_id },
            categoryIdentifier: "reminder",
          },
          trigger: triggerFor(when),
        });
      }
    } catch {
      return;
    }
  }

  async function applyReminder(action) {
    const person = accountRef.current;
    if (!person) {
      return "Sign in.";
    }
    const current = libraryRef.current;
    const now = formatWall(new Date());
    let next = current;
    if (action.type === "save") {
      next = putRule(current, action.scope, action.ids, action.body, now);
    } else if (action.type === "reset") {
      next = deleteRule(current, action.scope, action.ids);
    } else if (action.type === "choose-phone") {
      next = chooseReminderPhone(current, action.queueId);
    } else if (action.type === "choose-server") {
      next = chooseReminderServer(current, action.queueId);
    } else if (action.type === "snooze") {
      const until = snoozeStamp(action.until);
      if (!until) {
        return "Choose a time.";
      }
      next = queueState(current, action.issueId, "snooze", { until, now });
    } else if (action.type === "dismiss") {
      next = queueState(current, action.issueId, "dismiss", { now });
    } else if (action.type === "resume") {
      next = queueState(current, action.issueId, "resume", { now });
    }
    await persistLibrary(person.userId, next);
    scheduleSync(person, next);
    return null;
  }

  function knownOffline() {
    return shouldStayOffline({
      known: reachabilityKnown(),
      online: reachability(),
      forced: forcedOffline(),
    });
  }

  async function loadNotices(current) {
    const person = current || account;
    if (!person) {
      return [];
    }
    const key = noticeCacheKey(person.userId);
    let cached = [];
    try {
      const raw = await AsyncStorage.getItem(key);
      cached = raw ? JSON.parse(raw) : [];
    } catch {
      cached = [];
    }
    if (knownOffline()) {
      const saved = mergeInbox(cached, null, false);
      setNotices(saved);
      return saved;
    }
    try {
      const server = await readAll(person.origin, person.token, "/api/v1/notifications");
      const live = mergeInbox(cached, server, true);
      await AsyncStorage.setItem(key, JSON.stringify(live));
      setNotices(live);
      setNoticeError("");
      return live;
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      const saved = mergeInbox(cached, null, false);
      setNotices(saved);
      return saved;
    }
  }

  async function markNoticesRead(current, list) {
    const person = current || account;
    const ids = viewedNotices(list);
    if (!person || !ids.length || knownOffline()) {
      return list;
    }
    await Promise.all(ids.map(async (id) => {
      try {
        await send(person.origin, person.token, "POST", `/api/v1/notifications/${id}/read`);
      } catch (err) {
        if (err.status === 401) {
          throw err;
        }
      }
    }));
    return loadNotices(person);
  }

  async function registerPhone(person) {
    let Notifications;
    try {
      Notifications = require("expo-notifications");
    } catch {
      return;
    }
    try {
      if (Platform.OS === "android") {
        await Notifications.setNotificationChannelAsync("keel-alerts", {
          name: "Alerts",
          importance: Notifications.AndroidImportance.HIGH,
        });
      }
      const permission = await Notifications.requestPermissionsAsync();
      if (!permission || permission.status !== "granted") {
        return;
      }
      const device = await Notifications.getDevicePushTokenAsync();
      const token = device && device.data ? String(device.data) : "";
      if (!token) {
        return;
      }
      await send(person.origin, person.token, "PUT", "/api/v1/notifications/phone/token", { token });
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
    }
  }

  async function refreshPhone(person) {
    if (knownOffline()) {
      return;
    }
    try {
      const setup = phoneSetup(await read(person.origin, person.token, "/api/v1/notifications/phone"));
      setPhoneAlert(setup);
      if (setup.mode === "fcm") {
        await registerPhone(person);
      }
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
    }
  }

  useEffect(() => {
    if (!account) {
      setNotices([]);
      setPhoneAlert(phoneSetup(null));
      return undefined;
    }
    let stopped = false;
    async function refresh() {
      try {
        const list = await loadNotices(account);
        if (stopped) {
          return;
        }
        await refreshPhone(account);
        if (phaseRef.current === "notifications") {
          await markNoticesRead(account, list);
        }
      } catch (err) {
        if (!stopped && err.status === 401) {
          await clearAccount();
          setTone("error");
          setMessage("Sign in.");
        }
      }
    }
    refresh();
    const timer = setInterval(refresh, 30000);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [account]);

  useEffect(() => {
    if (!account) {
      return undefined;
    }
    let Notifications;
    try {
      Notifications = require("expo-notifications");
    } catch {
      return undefined;
    }
    function openIssue(response) {
      const data = response
        && response.notification
        && response.notification.request
        && response.notification.request.content
        && response.notification.request.content.data;
      if (data && data.kind === "reminder") {
        const reminderId = Number(data.issueId);
        const action = response.actionIdentifier;
        if (action === "dismiss" && Number.isInteger(reminderId)) {
          applyReminderRef.current({ type: "dismiss", issueId: reminderId });
          return;
        }
        if (action === "snooze" && Number.isInteger(reminderId)) {
          setSnoozeIssueId(reminderId);
          setSnoozeUntil("");
        }
        if (Number.isInteger(reminderId)) {
          setIssueId(reminderId);
          setPhase("issue");
        }
        return;
      }
      const issueId = pushIssueId(response);
      if (!issueId) {
        return;
      }
      setIssueId(issueId);
      setPhase("issue");
    }
    let subscription;
    try {
      Notifications.setNotificationHandler({
        handleNotification: async () => ({
          shouldShowBanner: true,
          shouldShowList: true,
          shouldPlaySound: true,
          shouldSetBadge: false,
        }),
      });
      subscription = Notifications.addNotificationResponseReceivedListener(openIssue);
      if (!openedPushRef.current) {
        openedPushRef.current = true;
        Notifications.getLastNotificationResponseAsync().then((response) => {
          if (pushIsFresh(response, Date.now())) {
            openIssue(response);
          }
        }).catch(() => {});
      }
    } catch {
      return undefined;
    }
    return () => {
      if (subscription && subscription.remove) {
        subscription.remove();
      }
    };
  }, [account]);

  function useSavedCopy() {
    setInboxMode("offline");
    setBoardMode("offline");
    setBacklogMode("offline");
    setPlanningMode("offline");
    setCalendarLink("offline");
    setScheduleLink("offline");
    setAccountLink("offline");
    setSettingsLink("offline");
  }

  async function toggleForceOffline() {
    if (forcedOffline()) {
      setForcedOffline(false);
      setForceOffline(false);
      await AsyncStorage.setItem(OFFLINE_KEY, "0");
      await probeRef.current();
      if (reachability()) {
        scheduleSync(account, libraryRef.current);
      }
      return;
    }
    setForcedOffline(true);
    setForceOffline(true);
    await AsyncStorage.setItem(OFFLINE_KEY, "1");
    useSavedCopy();
  }

  async function keepUploadedLibrary(currentAccount, userId, before, uploaded) {
    const kept = retainUpload(libraryRef.current, before, uploaded);
    const owner = currentAccount && currentAccount.userId
      ? String(currentAccount.userId)
      : String(userId || "");
    await persistLibrary(owner, kept);
    return kept;
  }

  async function refreshLibrary(currentAccount, currentStore, options) {
    const run = refreshGate.current.catch(() => {}).then(() =>
      refreshLibraryNow(currentAccount, libraryRef.current || currentStore, options),
    );
    refreshGate.current = run;
    return run;
  }

  async function refreshLibraryNow(currentAccount, currentStore, options) {
    if (forcedOffline()) {
      return currentStore;
    }
    const maxAgeMs = options && options.maxAgeMs;
    if (maxAgeMs && Date.now() - librarySyncedAt.current < maxAgeMs) {
      return currentStore;
    }
    const started = libraryGen.current;
    const client = {
      profile: () => loadProfile(currentAccount.origin, currentAccount.token),
      snapshots: () => loadSnapshots(currentAccount.origin, currentAccount.token),
      catalog: () => loadCatalog(currentAccount.origin, currentAccount.token),
      read: (path) => read(currentAccount.origin, currentAccount.token, path),
      send: (method, path, body) =>
        send(currentAccount.origin, currentAccount.token, method, path, body),
    };
    const result = await pullLibrary(currentStore, client);
    if (started !== libraryGen.current) {
      return keepUploadedLibrary(currentAccount, result.userId, currentStore, result.store);
    }
    let nextStore = result.store;
    const projects = Object.values(nextStore.projects || {}).filter((project) => project.enabled);
    const lists = await Promise.all(
      projects.map(async (project) => {
        try {
          const issues = await read(
            currentAccount.origin,
            currentAccount.token,
            `/api/v1/projects/${project.id}/issues`,
          );
          return { id: project.id, issues: issues || [] };
        } catch (err) {
          if (err.status === 401) {
            throw err;
          }
          return null;
        }
      }),
    );
    for (const list of lists) {
      if (list) {
        nextStore = absorbIssues(nextStore, list.id, list.issues);
      }
    }
    try {
      nextStore = absorbRules(nextStore, await client.read("/api/v1/reminders"));
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
    }
    if (started !== libraryGen.current) {
      return keepUploadedLibrary(currentAccount, result.userId, currentStore, nextStore);
    }
    const userId = String(result.userId);
    if (userId !== currentAccount.userId) {
      await SecureStore.setItemAsync(USER_ID_KEY, userId);
      const signed = { ...currentAccount, userId };
      accountRef.current = signed;
      setAccount(signed);
    }
    await persistLibrary(userId, nextStore);
    librarySyncedAt.current = Date.now();
    setWorkError("");
    return nextStore;
  }

  async function openLibrary(options) {
    if (knownOffline()) {
      return { offline: true, store: libraryRef.current };
    }
    const maxAgeMs = options && options.force ? 0 : 20000;
    const store = await refreshLibrary(account, libraryRef.current, { maxAgeMs });
    return { offline: false, store: store || libraryRef.current };
  }

  function scheduleSync(currentAccount, store) {
    const started = libraryGen.current;
    syncTail.current = syncTail.current.catch(() => {}).then(async () => {
      if (started !== libraryGen.current) {
        return;
      }
      if (knownOffline()) {
        return;
      }
      try {
        const before = libraryGen.current;
        const next = await refreshLibrary(currentAccount, store);
        if (!next || libraryGen.current > before + 1) {
          return;
        }
        const showing = phaseRef.current;
        if (showing === "home") {
          await refreshInbox(currentAccount, next);
        } else if (showing === "board") {
          await refreshBoard(currentAccount, next);
        } else if (showing === "backlog") {
          await refreshBacklog(currentAccount, next, backlogProjectId);
        } else if (showing === "calendar") {
          await refreshCalendar(currentAccount, next, calendarProjectId, calendarWhen);
        } else if (showing === "gantt") {
          await refreshGantt(currentAccount, next, ganttProjectId);
        } else if (showing === "wbs") {
          await refreshWbs(currentAccount, next, wbsProjectId);
        } else if (showing === "links") {
          await refreshLinks(currentAccount, next, linkProjectId);
        } else if (showing === "sprints" || showing === "sprint") {
          await refreshPlanning(currentAccount, next, planningProjectId);
          if (showing === "sprint" && openSprint) {
            await refreshOpenSprint(currentAccount, next, planningProjectId, openSprint.id);
          }
        } else if (showing === "schedules") {
          await refreshSchedules(currentAccount, next, scheduleProjectId);
        }
      } catch (err) {
        if (err.status === 401) {
          await clearAccount();
          setTone("error");
          setMessage("Sign in.");
        }
      }
    });
  }

  async function refreshSqlWidgets(currentAccount, widgets, replaceAll = false) {
    const next = replaceAll ? {} : { ...sqlResultsRef.current };
    for (const widget of widgets || []) {
      if (!SQL_TYPES.includes(widget.widget_type) || !widget.id) {
        continue;
      }
      try {
        const result = await runQuery(currentAccount.origin, currentAccount.token, widget.sql);
        next[widget.id] = {
          columns: result.columns || [],
          rows: result.rows || [],
          omitted: Boolean(result.omitted),
          truncated: Boolean(result.truncated),
          error: "",
        };
      } catch (err) {
        if (err.status === 401) {
          throw err;
        }
        next[widget.id] = {
          columns: [],
          rows: [],
          omitted: false,
          truncated: false,
          error: err.status === 403 ? QUERY_DENIED : err.message || FAILED,
        };
      }
    }
    await rememberSqlResults(currentAccount.userId, next);
  }

  async function refreshWidgets(currentAccount) {
    if (forcedOffline() || !currentAccount.userId) {
      return homeWidgets || defaultWidgets();
    }
    const widgets = await loadWidgets(currentAccount.origin, currentAccount.token);
    await rememberWidgets(currentAccount.userId, widgets || []);
    setCanAddSql(await canRunQuery(currentAccount.origin, currentAccount.token));
    await refreshSqlWidgets(currentAccount, widgets || [], true);
    return widgets || [];
  }

  async function refreshInbox(currentAccount, currentLibrary) {
    if (forcedOffline() || !currentAccount.userId) {
      return;
    }
    const projects = Object.values((currentLibrary && currentLibrary.projects) || {}).filter(
      (project) => project.enabled,
    );
    try {
      const issues = await loadInboxIssues(
        currentAccount.origin,
        currentAccount.token,
        projects,
        currentAccount.userId,
      );
      const times = await loadCompletedAt(currentAccount.origin, currentAccount.token, issues);
      setRemoteIssues(issues.map((issue) => ({ ...issue, completedOn: times[issue.id] || null })));
      setInboxMode("online");
      await refreshWidgets(currentAccount);
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteIssues(null);
      setInboxMode("offline");
    }
  }

  async function refreshBoard(currentAccount, currentLibrary) {
    if (forcedOffline()) {
      return;
    }
    const projects = Object.values((currentLibrary && currentLibrary.projects) || {}).filter(
      (project) => project.enabled,
    );
    try {
      const boards = await loadBoards(currentAccount.origin, currentAccount.token, projects);
      setRemoteBoards(boards);
      setBoardMode("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteBoards(null);
      setBoardMode("offline");
    }
  }

  async function refreshFilterSprints(currentAccount, currentLibrary) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    try {
      const groups = await Promise.all(projects.map(async (project) => {
        const sprints = await read(
          currentAccount.origin,
          currentAccount.token,
          `/api/v1/projects/${project.id}/sprints`,
        );
        return (sprints || []).map((sprint) => ({
          id: sprint.id,
          name: sprint.name,
          state: sprint.state,
          projectId: project.id,
          projectKey: project.key,
        }));
      }));
      setFilterSprints(groups.flat().filter((sprint) => sprint.state !== "completed"));
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
    }
  }

  function filterChoices(projectId) {
    return {
      sprints: sprintOptions(library, filterSprints, projectId),
      projects: projectOptions(library),
      assignees: peopleOptions(library, "unassigned", "Unassigned"),
      reporters: peopleOptions(library, "none", "None"),
      labels: labelOptions(library),
    };
  }

  function wantsPull(arg) {
    return Boolean(arg && arg.pull);
  }

  async function openBoard(arg) {
    const pull = wantsPull(arg);
    listPhase.current = "board";
    setPhase("board");
    if (boardMode !== "online") {
      setBoardMode("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setBoardMode("offline");
        return;
      }
      await refreshBoard(account, loaded.store);
      await refreshFilterSprints(account, loaded.store);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setBoardMode("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  function enabledProjects(store) {
    return Object.values((store && store.projects) || {})
      .filter((project) => project.enabled)
      .sort((left, right) => (left.key || "").localeCompare(right.key || ""));
  }

  async function refreshBacklog(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return;
    }
    const project = enabledProjects(currentLibrary).find((item) => item.id === projectId);
    if (!project) {
      setRemoteBacklog([]);
      setRemoteSprints([]);
      setBacklogMode("online");
      setWorkError("");
      return;
    }
    try {
      const loaded = await loadBacklog(currentAccount.origin, currentAccount.token, project);
      setRemoteBacklog(loaded.issues);
      setRemoteSprints(loaded.sprints);
      setBacklogMode("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteBacklog(null);
      setRemoteSprints(null);
      setBacklogMode("offline");
    }
  }

  async function openBacklog(arg) {
    const pull = wantsPull(arg);
    const projectId = arg && typeof arg === "object" ? arg.projectId : arg;
    listPhase.current = "backlog";
    setPhase("backlog");
    if (backlogMode !== "online") {
      setBacklogMode("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setBacklogMode("offline");
        return;
      }
      const current = loaded.store;
      const projects = enabledProjects(current);
      const chosen = projectId || backlogProjectId || (projects[0] && projects[0].id) || null;
      if (chosen) {
        setBacklogProjectId(chosen);
      }
      await refreshBacklog(account, current, chosen);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setBacklogMode("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  function savedActiveSprint(store, projectId) {
    const project = enabledProjects(store).find((item) => item.id === projectId);
    if (!project || !project.sprint || project.sprint.state !== "active") {
      return null;
    }
    return project.sprint;
  }

  async function refreshPlanning(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return null;
    }
    const project = enabledProjects(currentLibrary).find((item) => item.id === projectId);
    if (!project) {
      setPlanningSprints([]);
      setPlanningMode("online");
      setWorkError("");
      return [];
    }
    try {
      const sprints = await loadProjectSprints(currentAccount.origin, currentAccount.token, project);
      setPlanningSprints(sprints);
      setPlanningMode("online");
      setWorkError("");
      return sprints;
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setPlanningSprints(null);
      setPlanningMode("offline");
      return null;
    }
  }

  async function refreshOpenSprint(currentAccount, currentLibrary, projectId, sprintId) {
    if (forcedOffline()) {
      return null;
    }
    try {
      const detail = await read(currentAccount.origin, currentAccount.token, `/api/v1/sprints/${sprintId}`);
      setOpenSprint(detail);
      setPlanningMode("online");
      return detail;
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      const saved = savedActiveSprint(currentLibrary, projectId);
      setOpenSprint(saved && saved.id === sprintId ? saved : null);
      setPlanningMode("offline");
      return null;
    }
  }

  async function openSprints(arg) {
    const pull = wantsPull(arg);
    const projectId = arg && typeof arg === "object" ? arg.projectId : arg;
    listPhase.current = "sprints";
    setPhase("sprints");
    setSprintNotice("");
    if (planningMode !== "online") {
      setPlanningMode("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setPlanningMode("offline");
        return;
      }
      const current = loaded.store;
      const projects = enabledProjects(current);
      const chosen = projectId || planningProjectId || (projects[0] && projects[0].id) || null;
      if (chosen) {
        setPlanningProjectId(chosen);
      }
      await refreshPlanning(account, current, chosen);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setPlanningMode("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function showSprint(projectId, sprintId, options) {
    const pull = wantsPull(options);
    listPhase.current = "sprint";
    setPhase("sprint");
    setSprintNotice("");
    if (!pull) {
      const saved = savedActiveSprint(library, projectId);
      const listed = (planningSprints || []).find((sprint) => sprint.id === sprintId);
      setOpenSprint(saved && saved.id === sprintId ? saved : listed || null);
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const detail = await refreshOpenSprint(account, library, projectId, sprintId);
      if (detail && detail.state === "active") {
        await refreshFilterSprints(account, library);
      }
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
      }
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function planSprint(draft) {
    const prepared = prepareSprint(draft);
    if (prepared.error) {
      return prepared.error;
    }
    try {
      await send(account.origin, account.token, "POST", `/api/v1/projects/${planningProjectId}/sprints`, prepared.body);
      await refreshPlanning(account, library, planningProjectId);
      setWorkError("");
      return "";
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "";
      }
      return err.message || FAILED;
    }
  }

  async function saveSprint(draft) {
    const prepared = prepareSprintUpdate(openSprint, draft);
    if (prepared.error) {
      return prepared.error;
    }
    if (!Object.keys(prepared.changes).length) {
      return "";
    }
    try {
      await send(account.origin, account.token, "PATCH", `/api/v1/sprints/${openSprint.id}`, prepared.changes);
      const store = await refreshLibrary(account, library);
      await refreshPlanning(account, store || library, planningProjectId);
      await refreshOpenSprint(account, store || library, planningProjectId, openSprint.id);
      setWorkError("");
      return "";
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "";
      }
      return err.message || FAILED;
    }
  }

  async function startOpenSprint() {
    try {
      await send(account.origin, account.token, "POST", `/api/v1/sprints/${openSprint.id}/start`);
      const store = await refreshLibrary(account, library);
      await refreshPlanning(account, store || library, planningProjectId);
      await refreshOpenSprint(account, store || library, planningProjectId, openSprint.id);
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    }
  }

  async function completeOpenSprint() {
    try {
      const result = await send(account.origin, account.token, "POST", `/api/v1/sprints/${openSprint.id}/complete`);
      const store = await refreshLibrary(account, library);
      const sprints = await refreshPlanning(account, store || library, planningProjectId);
      await refreshOpenSprint(account, store || library, planningProjectId, openSprint.id);
      setSprintNotice(completionNotice(result, sprints || []));
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    }
  }

  function openFound(jump) {
    if (!jump) {
      return false;
    }
    if (jump.target === "issue" && jump.issueId) {
      listPhase.current = "find";
      setIssueId(jump.issueId);
      setPhase("issue");
      return true;
    }
    if (jump.target === "project" && jump.projectId) {
      openProjectHome(jump.projectId);
      return true;
    }
    if (jump.target === "sprint" && jump.sprintId) {
      setPlanningProjectId(jump.projectId || null);
      showSprint(jump.projectId, jump.sprintId);
      return true;
    }
    return false;
  }

  function openFind() {
    listPhase.current = "find";
    setPhase("find");
    setFindResult(findView({ library, query: "", payload: null }));
  }

  async function runFind(query) {
    const view = findView({ library, query, payload: null });
    if (view.prompt) {
      setFindResult(view);
      return;
    }
    if (view.jump) {
      openFound(view.jump);
      return;
    }
    if (knownOffline()) {
      setFindResult(view);
      return;
    }
    try {
      const payload = await read(
        account.origin,
        account.token,
        `/api/v1/search?q=${encodeURIComponent(String(query || "").trim())}`,
      );
      const found = findView({ library, query, payload });
      if (openFound(found.jump)) {
        return;
      }
      setFindResult(found);
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      const fallback = findView({ library, query, payload: null });
      const prefix = err.status === 404
        ? "Find on the server is not available yet."
        : (err.message || FAILED);
      fallback.banner = `${prefix} ${fallback.banner || ""}`.trim();
      setFindResult(fallback);
    }
  }

  async function refreshCalendar(currentAccount, currentLibrary, projectId, when) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    try {
      const issues = await loadCalendarIssues(
        currentAccount.origin,
        currentAccount.token,
        projects,
        Number(currentAccount.userId),
        projectId,
      );
      const times = when === "completed"
        ? await loadCompletedAt(currentAccount.origin, currentAccount.token, issues)
        : null;
      setRemoteCalendar(issues);
      setCompletedAt(times);
      setCalendarLink("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteCalendar(null);
      setCompletedAt(null);
      setCalendarLink("offline");
    }
  }

  async function openCalendar(arg) {
    const pull = wantsPull(arg);
    listPhase.current = "calendar";
    setPhase("calendar");
    if (calendarLink !== "online") {
      setCalendarLink("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setCalendarLink("offline");
        return;
      }
      await refreshCalendar(account, loaded.store, calendarProjectId, calendarWhen);
      await refreshFilterSprints(account, loaded.store);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setCalendarLink("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function refreshGantt(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    try {
      const issues = await loadCalendarIssues(
        currentAccount.origin,
        currentAccount.token,
        projects,
        Number(currentAccount.userId),
        projectId,
      );
      let links = [];
      try {
        links = await loadGanttLinks(currentAccount.origin, currentAccount.token, issues);
      } catch (err) {
        if (err.status === 401) {
          throw err;
        }
        links = [];
      }
      setRemoteGantt(issues);
      setGanttLinks(links);
      setGanttLink("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteGantt(null);
      setGanttLinks([]);
      setGanttLink("offline");
    }
  }

  async function openGantt(arg) {
    const pull = wantsPull(arg);
    listPhase.current = "gantt";
    setPhase("gantt");
    if (ganttLink !== "online") {
      setGanttLink("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setGanttLink("offline");
        return;
      }
      await refreshGantt(account, loaded.store, ganttProjectId);
      await refreshFilterSprints(account, loaded.store);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setGanttLink("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function refreshWbs(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    const scope = projectId == null
      ? projects
      : projects.filter((item) => item.id === projectId);
    try {
      const issues = await loadCalendarIssues(
        currentAccount.origin,
        currentAccount.token,
        projects,
        Number(currentAccount.userId),
        projectId,
      );
      const lists = await Promise.all(scope.map(async (project) => {
        try {
          return await loadProjectSprints(currentAccount.origin, currentAccount.token, project);
        } catch (err) {
          if (err.status === 401) {
            throw err;
          }
          return [];
        }
      }));
      const seriesLists = await Promise.all(scope.map(async (project) => {
        try {
          const rows = await readAll(
            currentAccount.origin,
            currentAccount.token,
            `/api/v1/projects/${project.id}/series`,
          );
          return (rows || []).map((series) => ({
            ...series,
            projectKey: project.key,
            projectName: project.name,
            currency: project.currency || "USD",
          }));
        } catch (err) {
          if (err.status === 401) {
            throw err;
          }
          return [];
        }
      }));
      let remembered = currentLibrary;
      seriesLists.forEach((rows, index) => {
        remembered = rememberSeries(remembered, scope[index].id, rows);
      });
      setLibrary(remembered);
      setRemoteWbs(issues);
      setWbsSprints(lists.flat());
      setWbsSeries(seriesLists.flat());
      setWbsLink("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteWbs(null);
      setWbsSprints([]);
      setWbsSeries([]);
      setWbsLink("offline");
    }
  }

  async function openWbs(arg) {
    const pull = wantsPull(arg);
    listPhase.current = "wbs";
    setPhase("wbs");
    if (wbsLink !== "online") {
      setWbsLink("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setWbsLink("offline");
        return;
      }
      await refreshWbs(account, loaded.store, wbsProjectId);
      await refreshFilterSprints(account, loaded.store);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWbsLink("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function refreshLinks(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    try {
      const issues = await loadCalendarIssues(
        currentAccount.origin,
        currentAccount.token,
        projects,
        Number(currentAccount.userId),
        projectId,
      );
      let links = [];
      try {
        links = await loadGanttLinks(currentAccount.origin, currentAccount.token, issues);
      } catch (err) {
        if (err.status === 401) {
          throw err;
        }
        links = [];
      }
      setRemoteLinks(issues);
      setLinkEdges(links);
      setLinkMode("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteLinks(null);
      setLinkEdges([]);
      setLinkMode("offline");
    }
  }

  async function openLinks(arg) {
    const pull = wantsPull(arg);
    listPhase.current = "links";
    setPhase("links");
    if (linkMode !== "online") {
      setLinkMode("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      if (loaded.offline) {
        setLinkMode("offline");
        return;
      }
      await refreshLinks(account, loaded.store, linkProjectId);
      await refreshFilterSprints(account, loaded.store);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setLinkMode("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function refreshSchedules(currentAccount, currentLibrary, projectId) {
    if (forcedOffline()) {
      return;
    }
    const projects = enabledProjects(currentLibrary);
    const project = projects.find((item) => item.id === projectId) || projects[0];
    if (!project) {
      setRemoteSeries([]);
      setScheduleProjectId(null);
      setScheduleLink("online");
      setWorkError("");
      return;
    }
    setScheduleProjectId(project.id);
    try {
      const series = await readAll(
        currentAccount.origin,
        currentAccount.token,
        `/api/v1/projects/${project.id}/series`,
      );
      const latest = libraryRef.current && libraryRef.current.projects && libraryRef.current.projects[project.id]
        ? libraryRef.current
        : currentLibrary;
      const remembered = rememberSeries(latest, project.id, series || []);
      await persistLibrary(currentAccount.userId, remembered);
      setRemoteSeries(series || []);
      setScheduleLink("online");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        throw err;
      }
      setRemoteSeries(null);
      setScheduleLink("offline");
    }
  }

  async function openSchedules(arg) {
    const pull = wantsPull(arg);
    const projectId = arg && typeof arg === "object" ? arg.projectId : arg;
    listPhase.current = "schedules";
    setPhase("schedules");
    setScheduleNotice("");
    if (!pull) {
      setRecipe(blankRecipe());
      setRecipeMode("create");
      setRecipeIssue(null);
      setOpenSeries(null);
    }
    if (scheduleLink !== "online") {
      setScheduleLink("offline");
    }
    if (pull) {
      setRefreshing(true);
    }
    try {
      const loaded = await openLibrary({ force: pull });
      const projects = enabledProjects(loaded.store);
      const requested = projectId || scheduleProjectId;
      const project = projects.find((item) => item.id === requested) || projects[0] || null;
      if (project) {
        setScheduleProjectId(project.id);
      }
      if (loaded.offline) {
        setScheduleLink("offline");
        return;
      }
      await refreshSchedules(account, loaded.store, project ? project.id : null);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setScheduleLink("offline");
      setWorkError(err.message || FAILED);
    } finally {
      if (pull) {
        setRefreshing(false);
      }
    }
  }

  async function openProjectHome(projectId) {
    listPhase.current = "projects";
    setSettingsProjectId(projectId);
    setSettingsProject(null);
    setSettingsLink("loading");
    setWorkError("");
    setPhase("project");
    setRefreshing(true);
    try {
      const project = await read(account.origin, account.token, `/api/v1/projects/${projectId}`);
      setSettingsProject(project);
      setSettingsLink("online");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setSettingsProject(null);
      setSettingsLink(err.status ? "error" : "offline");
      setWorkError(err.status ? err.message || FAILED : "");
    } finally {
      setRefreshing(false);
    }
  }

  async function saveProjectReadme(readme) {
    const prepared = prepareProjectReadme(readme);
    setBusy(true);
    try {
      const saved = await send(
        account.origin,
        account.token,
        "PATCH",
        `/api/v1/projects/${settingsProjectId}`,
        prepared.body,
      );
      setSettingsProject(saved);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function openNotes(projectId, pageId, from) {
    notesFrom.current = from || "project";
    setSettingsProjectId(projectId);
    setNotesPageId(pageId || null);
    setNotesTree(null);
    setNotesLink("loading");
    setWorkError("");
    setPhase("notes");
    setRefreshing(true);
    try {
      const project = await read(account.origin, account.token, `/api/v1/projects/${projectId}`);
      const tree = await read(account.origin, account.token, `/api/v1/projects/${projectId}/notes`);
      setSettingsProject(project);
      setNotesTree(tree);
      const chosen = selectedPage(tree, pageId);
      const openId = chosen ? chosen.page.id : null;
      setNotesPageId(openId);
      await loadNoteComments(openId);
      setNotesLink("online");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setNotesTree(null);
      setNotesLink(err.status ? "error" : "offline");
      setWorkError(err.status ? err.message || FAILED : "");
    } finally {
      setRefreshing(false);
    }
  }

  async function reloadNotes(pageId) {
    const tree = await read(
      account.origin,
      account.token,
      `/api/v1/projects/${settingsProjectId}/notes`,
    );
    setNotesTree(tree);
    const chosen = selectedPage(tree, pageId);
    const openId = chosen ? chosen.page.id : null;
    setNotesPageId(openId);
    await loadNoteComments(openId);
    return tree;
  }

  async function loadNoteComments(pageId) {
    if (!pageId) {
      setNotesComments([]);
      return [];
    }
    try {
      const comments = await read(
        account.origin,
        account.token,
        `/api/v1/notes/pages/${pageId}/comments`,
      );
      const rows = Array.isArray(comments) ? comments : [];
      setNotesComments(rows);
      return rows;
    } catch (err) {
      setNotesComments([]);
      if (err.status === 401) {
        throw err;
      }
      return [];
    }
  }

  async function showNotePage(pageId) {
    setNotesPageId(pageId);
    await loadNoteComments(pageId);
  }

  async function addNoteSection(title) {
    const prepared = prepareNoteSection(title);
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      await send(
        account.origin,
        account.token,
        "POST",
        `/api/v1/projects/${settingsProjectId}/notes/sections`,
        prepared.body,
      );
      await reloadNotes(notesPageId);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function addNotePage(sectionId, title) {
    const prepared = prepareNotePage(title, "");
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      const page = await send(
        account.origin,
        account.token,
        "POST",
        `/api/v1/notes/sections/${sectionId}/pages`,
        prepared.body,
      );
      await reloadNotes(page.id);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function saveNotePage(pageId, title, body) {
    const prepared = prepareNotePage(title, body);
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      await send(
        account.origin,
        account.token,
        "PATCH",
        `/api/v1/notes/pages/${pageId}`,
        prepared.body,
      );
      await reloadNotes(pageId);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function deleteNotePage(pageId) {
    setBusy(true);
    try {
      await send(account.origin, account.token, "DELETE", `/api/v1/notes/pages/${pageId}`);
      await reloadNotes(null);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function addNoteComment(pageId, body) {
    const prepared = prepareNoteComment(body);
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      await send(
        account.origin,
        account.token,
        "POST",
        `/api/v1/notes/pages/${pageId}/comments`,
        prepared.body,
      );
      await loadNoteComments(pageId);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function deleteNoteComment(pageId, commentId) {
    setBusy(true);
    try {
      await send(
        account.origin,
        account.token,
        "DELETE",
        `/api/v1/notes/comments/${commentId}`,
      );
      await loadNoteComments(pageId);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function deleteNoteSection(sectionId) {
    setBusy(true);
    try {
      await send(
        account.origin,
        account.token,
        "DELETE",
        `/api/v1/notes/sections/${sectionId}`,
      );
      await reloadNotes(null);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function openProjectSettings(projectId) {
    listPhase.current = "projects";
    setSettingsProjectId(projectId);
    setSettingsProject(null);
    setSettingsLink("loading");
    setWorkError("");
    setPhase("projectSettings");
    setRefreshing(true);
    try {
      const project = await read(account.origin, account.token, `/api/v1/projects/${projectId}`);
      setSettingsProject(project);
      setSettingsLink("online");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setSettingsProject(null);
      setSettingsLink(err.status ? "error" : "offline");
      setWorkError(err.status ? err.message || FAILED : "");
    } finally {
      setRefreshing(false);
    }
  }

  async function saveProjectSettings(draft) {
    const prepared = prepareProjectUpdate(draft);
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      const saved = await send(
        account.origin,
        account.token,
        "PATCH",
        `/api/v1/projects/${settingsProjectId}`,
        prepared.body,
      );
      setSettingsProject(saved);
      const named = renameProject(library, saved.id, saved.name);
      if (named.projects[saved.id]) {
        named.projects[saved.id].currency = saved.currency || "USD";
      }
      await persistLibrary(account.userId, named);
      scheduleSync(account, named);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  function projectWaiting(projectId) {
    const project = library.projects && library.projects[projectId];
    const queued = (library.queue || []).some((item) => item.projectId === projectId);
    const pending = project
      ? Object.values(project.issues || {}).some((issue) => issue.pending || issue.conflict)
      : false;
    return queued || pending;
  }

  function askDeleteProject() {
    const project = settingsProject;
    if (!project) {
      return;
    }
    const waiting = projectWaiting(project.id)
      ? " Changes waiting on this phone for this project will be dropped."
      : "";
    Alert.alert(
      `Delete ${project.key}?`,
      `Delete ${project.key} and every issue, sprint, comment, and dependency link in it? This cannot be undone.${waiting}`,
      [
        { text: "Keep it", style: "cancel" },
        { text: "Delete", style: "destructive", onPress: () => removeProject(project.id) },
      ],
    );
  }

  async function removeProject(projectId) {
    setBusy(true);
    try {
      await send(account.origin, account.token, "DELETE", `/api/v1/projects/${projectId}`);
      await persistLibrary(account.userId, forgetProject(library, projectId));
      if (boardProjectId === projectId) {
        setBoardProjectId(null);
      }
      setSettingsProject(null);
      setPhase("projects");
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    } finally {
      setBusy(false);
    }
  }

  async function showSchedule(seriesId, issue) {
    listPhase.current = issue ? listPhase.current : "schedules";
    setPhase("schedule");
    setRecipeIssue(issue || null);
    setRecipeScope("series");
    if (Number(seriesId) < 0) {
      const record = findSeries(library, seriesId);
      setRecipeMode("pending");
      setOpenSeries(record ? record.raw : null);
      setRecipe(record ? recipeFromSeries(record.raw) : null);
      setWorkError(record ? "" : "That schedule is not on this phone.");
      return;
    }
    setRecipeMode(issue ? "occurrence" : "edit");
    setOpenSeries(null);
    setRecipe(null);
    setRefreshing(true);
    try {
      const series = await read(account.origin, account.token, `/api/v1/series/${seriesId}`);
      let parentKey = "";
      let keepParent = false;
      if (series.parent_id) {
        try {
          const parent = await read(account.origin, account.token, `/api/v1/issues/${series.parent_id}`);
          parentKey = parent.key || "";
        } catch (err) {
          if (err.status === 401) {
            throw err;
          }
          keepParent = true;
        }
      }
      const person = (library.people || []).find((item) => item.id === series.assignee_id);
      const draft = recipeFromSeries(series, {
        parentKey,
        assignee: person ? person.display_name : "",
      });
      draft.items = (draft.items || []).map((item) => {
        const owner = (library.people || []).find((row) => row.id === item.assigneeId);
        return owner ? { ...item, assignee: owner.display_name } : item;
      });
      if (issue && issue.seriesItemId) {
        const match = draft.items.find((item) => item.id === issue.seriesItemId);
        if (match) {
          draft.title = match.title;
          draft.description = match.description;
          draft.type = match.type;
          draft.priority = match.priority;
          draft.labels = match.labels;
          draft.startOffset = match.startOffset;
          draft.startTime = match.startTime;
          draft.dueOffset = match.dueOffset;
          draft.dueTime = match.dueTime;
        }
      }
      setRecipe({
        ...draft,
        keepParent,
        keepAssignee: Boolean(series.assignee_id) && !person,
      });
      setOpenSeries(series);
      setScheduleProjectId(series.project_id);
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    } finally {
      setRefreshing(false);
    }
  }

  function openRepeat(issue) {
    setRecipeIssue(issue);
    setRecipe(blankRecipe());
    setRecipeMode("repeat");
    setOpenSeries(null);
    setWorkError("");
    setPhase("schedule");
  }

  function changeRecipe(patch) {
    setRecipe((current) => ({
      ...current,
      ...patch,
      keepParent: patch.parentKey === undefined ? current.keepParent : false,
      keepAssignee: patch.assignee === undefined ? current.keepAssignee : false,
    }));
  }

  async function resolvedEnds(draft, offline) {
    if (lookupDirty(draft.assigneeCommitted ?? "", draft.assigneeQuery ?? "")) {
      return { error: LOOKUP_PERSON };
    }
    if (lookupDirty(draft.parentCommitted ?? "", draft.parentQuery ?? "")) {
      return { error: LOOKUP_ISSUE };
    }
    let assigneeId = null;
    const assignee = String(draft.assignee || "").trim();
    if (assignee && !draft.keepAssignee) {
      let people = library.people || [];
      if (!people.length && !offline) {
        people = await readAll(account.origin, account.token, "/api/v1/users");
      }
      const found = (people || []).find(
        (person) => String(person.display_name || "").toLowerCase() === assignee.toLowerCase(),
      );
      if (!found) {
        return { error: "Choose an assignee." };
      }
      assigneeId = found.id;
    }
    let parentId = null;
    const parentKey = String(draft.parentKey || "").trim();
    if (parentKey && !draft.keepParent) {
      let parent = savedIssueId(library, parentKey);
      if (!parent && offline) {
        return { error: "Choose a parent issue." };
      }
      if (!parent) {
        const parts = issueKeyParts(parentKey);
        if (!parts) {
          return { error: "Choose a parent issue." };
        }
        const projects = await read(account.origin, account.token, "/api/v1/projects");
        const project = (projects || []).find((item) => String(item.key).toUpperCase() === parts.key);
        const issues = project
          ? await readAll(account.origin, account.token, `/api/v1/projects/${project.id}/issues`)
          : [];
        const found = (issues || []).find((item) => Number(item.number) === parts.number);
        parent = found ? found.id : null;
      }
      if (!parent) {
        return { error: "Choose a parent issue." };
      }
      parentId = parent;
    }
    return { assigneeId, parentId };
  }

  async function personId(name, offline) {
    const assignee = String(name || "").trim();
    if (!assignee) {
      return { id: null };
    }
    let people = library.people || [];
    if (!people.length && !offline) {
      people = await readAll(account.origin, account.token, "/api/v1/users");
    }
    const found = (people || []).find(
      (person) => String(person.display_name || "").toLowerCase() === assignee.toLowerCase(),
    );
    if (!found) {
      return { error: "Choose an assignee." };
    }
    return { id: found.id };
  }

  async function fileSeriesOffline(body, projectId, returnToIssue) {
    const filed = queueSeries(libraryRef.current, projectId, body);
    if (filed.error) {
      return filed.error;
    }
    await persistLibrary(account.userId, filed.store);
    setScheduleProjectId(projectId);
    scheduleSync(account, filed.store);
    if (returnToIssue && recipeIssue) {
      setIssueId(recipeIssue.id);
      setPhase("issue");
      return null;
    }
    setRecipe(blankRecipe());
    setRecipeMode("create");
    setRecipeIssue(null);
    setOpenSeries(null);
    setScheduleNotice(NOT_ON_SERVER);
    setPhase("schedules");
    return null;
  }

  async function saveRecipe(action) {
    if (action === "add" || action === "remove") {
      try {
        if (action === "remove") {
          const projectId = recipeIssue.projectId;
          await send(account.origin, account.token, "POST", `/api/v1/issues/${recipeIssue.id}/series`, {
            scope: recipeScope,
            item_action: "remove",
          });
          await openSchedules(projectId);
          setScheduleNotice("Item removed from the schedule.");
          return null;
        } else {
          const child = { epic: "story", story: "subtask" }[recipeIssue.type];
          const title = String((recipe && recipe.addTitle) || "").trim();
          if (!child) {
            return "This issue cannot have a child.";
          }
          if (!title) {
            return "Each item needs a title.";
          }
          await send(account.origin, account.token, "POST", `/api/v1/issues/${recipeIssue.id}/series`, {
            scope: recipeScope,
            item_action: "add",
            item: {
              title,
              type: child,
              description: "",
              priority: "p4",
              labels: [],
            },
          });
        }
        setIssueId(recipeIssue.id);
        setPhase("issue");
        return null;
      } catch (err) {
        if (err.status === 401) {
          await clearAccount();
          setTone("error");
          setMessage("Sign in.");
          return null;
        }
        return err.message || FAILED;
      }
    }
    const prepared = prepareRecipe(recipe, { requireTitle: recipeMode !== "repeat" });
    if (prepared.error) {
      return prepared.error;
    }
    const offlineFile = knownOffline() && (recipeMode === "create" || recipeMode === "repeat");
    let body = { ...prepared.body };
    let readyToFile = false;
    let fileProjectId = scheduleProjectId;
    let returnToIssue = false;
    try {
      if (Array.isArray(body.items)) {
        for (const item of body.items) {
          if (item.assignee) {
            const owner = await personId(item.assignee, offlineFile);
            if (owner.error) {
              return owner.error;
            }
            item.assignee_id = owner.id;
          }
          delete item.assignee;
        }
      }
      if (recipeMode === "repeat") {
        if (Number(recipeIssue && recipeIssue.id) < 0) {
          return "This issue is not on the server yet.";
        }
        if (!String(recipe.labels || "").trim()) {
          delete body.labels;
        }
        delete body.items;
        body = {
          ...body,
          title: recipeIssue.title,
          description: recipeIssue.descriptionText || "",
          type: recipeIssue.type || "story",
          priority: recipeIssue.priority || body.priority,
          parent_id: recipeIssue.parentId,
          assignee_id: recipeIssue.assigneeId,
          seed_issue_id: recipeIssue.id,
        };
        fileProjectId = recipeIssue.projectId;
        returnToIssue = true;
        if (offlineFile) {
          return fileSeriesOffline(body, fileProjectId, true);
        }
        readyToFile = true;
        await send(account.origin, account.token, "POST", `/api/v1/projects/${recipeIssue.projectId}/series`, body);
        setIssueId(recipeIssue.id);
        setPhase("issue");
        return null;
      }
      if (recipeMode === "occurrence") {
        delete body.type;
        delete body.items;
        await send(account.origin, account.token, "POST", `/api/v1/issues/${recipeIssue.id}/series`, {
          scope: recipeScope,
          ...body,
        });
        setIssueId(recipeIssue.id);
        setPhase("issue");
        return null;
      }
      const ends = await resolvedEnds(recipe, offlineFile);
      if (ends.error) {
        return ends.error;
      }
      if (!recipe.keepParent) {
        body.parent_id = ends.parentId;
      }
      if (!recipe.keepAssignee) {
        body.assignee_id = ends.assigneeId;
      }
      if (recipeMode === "edit") {
        const updated = await send(account.origin, account.token, "PATCH", `/api/v1/series/${openSeries.id}`, body);
        setOpenSeries(updated);
        setWorkError("");
        return null;
      }
      if (offlineFile) {
        return fileSeriesOffline(body, scheduleProjectId, false);
      }
      readyToFile = true;
      const created = await send(
        account.origin,
        account.token,
        "POST",
        `/api/v1/projects/${scheduleProjectId}/series`,
        body,
      );
      await showSchedule(created.id);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return null;
      }
      if (readyToFile && !err.status) {
        return fileSeriesOffline(body, fileProjectId, returnToIssue);
      }
      if (err.status === 404 && recipeMode === "occurrence") {
        return "Editing one occurrence from the phone is not available on this server yet.";
      }
      return err.message || FAILED;
    }
  }

  async function pauseSchedule(paused) {
    try {
      const updated = await send(
        account.origin,
        account.token,
        "POST",
        `/api/v1/series/${openSeries.id}/${paused ? "pause" : "resume"}`,
      );
      setOpenSeries(updated);
      setWorkError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    }
  }

  async function deleteSchedule() {
    try {
      const projectId = openSeries.project_id;
      await send(account.origin, account.token, "DELETE", `/api/v1/series/${openSeries.id}`);
      await openSchedules(projectId);
      setScheduleNotice(DELETED);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    }
  }

  useEffect(() => {
    const userId = account && account.userId;
    if (!userId) {
      setHomeWidgets(account ? defaultWidgets() : null);
      setHomeFolded([]);
      setHomeSorts({});
      sqlResultsRef.current = {};
      setSqlResults({});
      setCanAddSql(false);
      setWidgetForm(null);
      return undefined;
    }
    let active = true;
    Promise.all([
      AsyncStorage.getItem(widgetsKey(userId)),
      AsyncStorage.getItem(foldStoreKey(userId)),
      AsyncStorage.getItem(sqlCacheKey(userId)),
    ]).then(([widgetsRaw, foldedRaw, sqlRaw]) => {
      if (!active) {
        return;
      }
      setHomeWidgets(parseWidgets(widgetsRaw) || defaultWidgets());
      setHomeFolded(parseFolded(foldedRaw));
      const cachedSql = parseSqlCache(sqlRaw);
      sqlResultsRef.current = cachedSql;
      setSqlResults(cachedSql);
    });
    return () => {
      active = false;
    };
  }, [account && account.userId]);

  async function rememberWidgets(userId, widgets) {
    setHomeWidgets(widgets);
    if (userId) {
      await AsyncStorage.setItem(widgetsKey(userId), JSON.stringify(widgets));
    }
  }

  async function rememberFolded(userId, folded) {
    setHomeFolded(folded);
    if (userId) {
      await AsyncStorage.setItem(foldStoreKey(userId), JSON.stringify(folded));
    }
  }

  async function rememberSqlResults(userId, results) {
    sqlResultsRef.current = results;
    setSqlResults(results);
    if (userId) {
      await AsyncStorage.setItem(sqlCacheKey(userId), JSON.stringify(results));
    }
  }

  useEffect(() => {
    if (!account) {
      setLibraryReady(false);
      return undefined;
    }
    let active = true;
    (async () => {
      let store = emptyStore();
      if (account.userId) {
        const raw = await AsyncStorage.getItem(storeKey(account.userId));
        if (raw) {
          try {
            store = JSON.parse(raw);
          } catch {
            store = emptyStore();
          }
        }
      }
      if (!active) {
        return;
      }
      adoptLibrary(store);
      setLibraryReady(true);
      if (account.userId) {
        setInboxMode("offline");
      }
      try {
        if (!knownOffline()) {
          const next = await refreshLibrary(account, store);
          const current = accountRef.current && accountRef.current.userId
            ? accountRef.current
            : account;
          if (active && current.userId) {
            await refreshInbox(current, next || store);
          }
        }
      } catch (err) {
        if (!active) {
          return;
        }
        if (err.status === 401) {
          await clearAccount();
          setTone("error");
          setMessage("Sign in.");
          return;
        }
        if (account.userId) {
          setInboxMode("offline");
        }
        setWorkError(
          workView(store).some((section) => section.saved)
            ? "Showing the saved copy. Could not connect."
            : err.message || FAILED,
        );
      }
    })();
    return () => {
      active = false;
    };
  }, [account && account.token, account && account.origin]);

  async function toggleProject(projectId, enabled) {
    if (!account) {
      return;
    }
    if (!enabled && hasWaiting(library, projectId)) {
      Alert.alert(
        "Stop saving this project?",
        "Waiting changes for this project will be dropped from this phone.",
        [
          { text: "Cancel", style: "cancel" },
          {
            text: "Turn off",
            style: "destructive",
            onPress: () => persistLibrary(account.userId, dropProject(library, projectId)),
          },
        ],
      );
      return;
    }
    const next = enabled ? enableProject(library, projectId) : dropProject(library, projectId);
    await persistLibrary(account.userId, next);
  }

  async function saveLock(setting) {
    setLockSetting(setting);
    await AsyncStorage.setItem(LOCK_KEY, setting);
  }

  function openQueue() {
    if (phase !== "queue") {
      queueFrom.current = TAB_PHASES.includes(phase) ? phase : listPhase.current;
    }
    if (TAB_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setMessage("");
    setDrawerOpen(false);
    setPhase("queue");
  }

  function openLicense() {
    if (TAB_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setMessage("");
    setDrawerOpen(false);
    setPhase("license");
  }

  function openSettings() {
    if (TAB_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setDraftLabel(account ? account.label : "");
    setMessage("");
    setDrawerOpen(false);
    setPhase("settings");
  }

  async function openNotifications() {
    if (TAB_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setNoticeError("");
    setDrawerOpen(false);
    setPhase("notifications");
    try {
      const list = await loadNotices(account);
      await markNoticesRead(account, list);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setNoticeError(err.message || FAILED);
    }
  }

  async function openNoticeItem(row) {
    const choice = openNotice(row);
    if (choice.missing) {
      setNoticeError("That notification does not exist.");
      return;
    }
    if (!knownOffline()) {
      try {
        await send(account.origin, account.token, "POST", `/api/v1/notifications/${row.id}/read`);
        await loadNotices(account);
      } catch (err) {
        if (err.status === 401) {
          await clearAccount();
          setTone("error");
          setMessage("Sign in.");
          return;
        }
      }
    }
    if (choice.issueId == null) {
      return;
    }
    setIssueId(choice.issueId);
    setPhase("issue");
  }

  async function deleteNoticeItem(row) {
    if (knownOffline()) {
      setNoticeError(FAILED);
      return;
    }
    try {
      await send(account.origin, account.token, "DELETE", `/api/v1/notifications/${row.id}`);
      const next = withoutNotice(notices, row.id);
      setNotices(next);
      await AsyncStorage.setItem(noticeCacheKey(account.userId), JSON.stringify(next));
      setNoticeError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setNoticeError(err.message || FAILED);
    }
  }

  function deleteAllNoticeItems() {
    if (!notices.length) {
      return;
    }
    Alert.alert("Delete all notifications?", "This cannot be undone.", [
      { text: "Keep them", style: "cancel" },
      { text: "Delete all", style: "destructive", onPress: () => removeAllNotices() },
    ]);
  }

  async function removeAllNotices() {
    if (knownOffline()) {
      setNoticeError(FAILED);
      return;
    }
    try {
      await send(account.origin, account.token, "DELETE", "/api/v1/notifications");
      setNotices([]);
      await AsyncStorage.setItem(noticeCacheKey(account.userId), JSON.stringify([]));
      setNoticeError("");
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setNoticeError(err.message || FAILED);
    }
  }

  async function savePreferences(rows) {
    if (knownOffline()) {
      return ACCOUNT_OFFLINE;
    }
    setBusy(true);
    try {
      const saved = await send(
        account.origin,
        account.token,
        "PUT",
        "/api/v1/notifications/preferences",
        preferenceBody(rows),
      );
      setAccountView((current) => (
        current ? { ...current, preferences: preferenceRows(saved) } : current
      ));
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function openAccount() {
    if (TAB_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setAccountView(null);
    setAccountLink("loading");
    setWorkError("");
    setDrawerOpen(false);
    setPhase("account");
    setRefreshing(true);
    try {
      const [profile, tokens, catalog] = await Promise.all([
        loadProfile(account.origin, account.token),
        read(account.origin, account.token, "/api/v1/profile/tokens"),
        loadCatalog(account.origin, account.token),
      ]);
      let preferences = preferenceRows([]);
      try {
        preferences = preferenceRows(
          await read(account.origin, account.token, "/api/v1/notifications/preferences"),
        );
      } catch (prefErr) {
        if (prefErr.status === 401) {
          throw prefErr;
        }
      }
      setAccountView({
        profile,
        tokens: tokens || [],
        people: catalog.people || [],
        preferences,
      });
      setAccountLink("online");
      const next = { ...library, people: catalog.people || [], labels: catalog.labels || library.labels };
      await persistLibrary(account.userId, next);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setAccountView(null);
      setAccountLink(err.status ? "error" : "offline");
      setWorkError(err.status ? err.message || FAILED : "");
    } finally {
      setRefreshing(false);
    }
  }

  async function rememberProfile(profile) {
    await SecureStore.setItemAsync(NAME_KEY, profile.display_name);
    setAccount({ ...account, displayName: profile.display_name });
    setUsername(profile.username);
  }

  async function saveProfile(draft) {
    const prepared = prepareProfile(draft);
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      const saved = await send(account.origin, account.token, "PATCH", "/api/v1/profile", prepared.body);
      await rememberProfile(saved);
      setAccountView((current) => current ? { ...current, profile: saved } : current);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  async function savePassword(draft) {
    const prepared = preparePassword({ ...draft, username: accountView && accountView.profile ? accountView.profile.username : "" });
    if (prepared.error) {
      return prepared.error;
    }
    setBusy(true);
    try {
      await send(account.origin, account.token, "POST", "/api/v1/profile/password", prepared.body);
      return null;
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return "Sign in.";
      }
      return err.message || FAILED;
    } finally {
      setBusy(false);
    }
  }

  function askRevokeDevice(token) {
    const mine = isThisPhone(token, account.tokenId);
    Alert.alert(
      mine ? "Revoke this phone?" : `Revoke ${token.label}?`,
      mine
        ? "Keel will return to sign-in. The server address stays."
        : "That device will have to sign in again.",
      [
        { text: "Keep it", style: "cancel" },
        { text: "Revoke", style: "destructive", onPress: () => revokeDevice(token) },
      ],
    );
  }

  async function revokeDevice(token) {
    const mine = isThisPhone(token, account.tokenId);
    setBusy(true);
    try {
      await send(account.origin, account.token, "DELETE", `/api/v1/profile/tokens/${token.id}`);
      if (mine) {
        await clearAccount();
        return;
      }
      const tokens = await read(account.origin, account.token, "/api/v1/profile/tokens");
      setAccountView((current) => current ? { ...current, tokens: tokens || [] } : current);
    } catch (err) {
      if (err.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setWorkError(err.message || FAILED);
    } finally {
      setBusy(false);
    }
  }

  async function saveLabel() {
    if (!account) {
      return;
    }
    const label = (draftLabel.trim() || deviceLabel()).slice(0, 100);
    setBusy(true);
    try {
      await renameLabel(account.origin, account.token, account.tokenId, label);
      await SecureStore.setItemAsync(LABEL_KEY, label);
      setAccount({ ...account, label });
      setDraftLabel(label);
      setTone("ok");
      setMessage("Phone name saved.");
    } catch (error) {
      if (error.status === 401) {
        await clearAccount();
        setTone("error");
        setMessage("Sign in.");
        return;
      }
      setTone("error");
      setMessage(error.message || FAILED);
    } finally {
      setBusy(false);
    }
  }

  const signedIn = Boolean(account) && phase !== "booting" && phase !== "locked" && phase !== "signedOut";

  function barTitle() {
    if (phase === "board" && boardProjectId != null && library.projects && library.projects[boardProjectId]) {
      return `${library.projects[boardProjectId].key} board`;
    }
    if (phase === "issue" && issueId != null) {
      const saved = findIssue(library, issueId);
      const key = saved && ((saved.page && saved.page.key) || (saved.raw && saved.raw.key));
      if (key) {
        return key;
      }
    }
    if (phase === "sprint" && openSprint && openSprint.name) {
      return openSprint.name;
    }
    if (phase === "notes") {
      if (settingsProject && settingsProject.key) {
        return `${settingsProject.key} notes`;
      }
      return "Notes";
    }
    if (phase === "project" || phase === "projectSettings") {
      if (settingsProject && settingsProject.key) {
        return phase === "projectSettings"
          ? `${settingsProject.key} settings`
          : settingsProject.key;
      }
      const local = settingsProjectId != null && library.projects && library.projects[settingsProjectId];
      if (local) {
        return phase === "projectSettings" ? `${local.key} settings` : local.key;
      }
      return phase === "projectSettings" ? "Project settings" : "Project";
    }
    const titles = {
      home: "Home",
      projects: "Projects",
      board: "Board",
      find: "Find",
      backlog: "Backlog",
      sprints: "Sprints",
      sprint: "Sprint",
      calendar: "Calendar",
      gantt: "Gantt",
      wbs: "WBS",
      links: "Dependencies",
      schedules: "Schedules",
      schedule: "Schedule",
      create: "Create issue",
      settings: "Settings",
      account: "Profile",
      notifications: "Notifications",
      license: "License",
      queue: "Offline Queue",
      issue: "Issue",
    };
    return titles[phase] || "Keel";
  }

  function shellBack() {
    if (phase === "issue") {
      if (issueBackRef.current && issueBackRef.current()) {
        return;
      }
      setPhase(listPhase.current);
      return;
    }
    if (phase === "create" || phase === "settings" || phase === "account" || phase === "notifications" || phase === "license") {
      setMessage("");
      setPhase(listPhase.current);
      return;
    }
    if (phase === "queue") {
      setMessage("");
      setPhase(queueFrom.current || "home");
      return;
    }
    if (phase === "sprint") {
      listPhase.current = "sprints";
      setPhase("sprints");
      return;
    }
    if (phase === "notes") {
      if (notesFrom.current === "find") {
        setPhase("find");
        return;
      }
      setPhase("project");
      return;
    }
    if (phase === "projectSettings") {
      setPhase("project");
      return;
    }
    if (phase === "project") {
      listPhase.current = "projects";
      setPhase("projects");
      return;
    }
    if (phase === "schedule") {
      if (recipeIssue) {
        setIssueId(recipeIssue.id);
        setPhase("issue");
        return;
      }
      setRecipe(blankRecipe());
      setRecipeMode("create");
      setPhase("schedules");
    }
  }

  function requestBack(confirmed) {
    if (drawerOpen) {
      return false;
    }
    const now = Date.now();
    if (!confirmed && now - lastBackAt.current < 350) {
      return true;
    }
    if (phase === "create" && !confirmed) {
      if (leavingIssue.current) {
        return true;
      }
      leavingIssue.current = true;
      lastBackAt.current = now;
      confirmLeaveIssue(
        () => {
          leavingIssue.current = false;
          requestBack(true);
        },
        () => {
          leavingIssue.current = false;
        },
      );
      return true;
    }
    if (phase === "issue" && issueBackRef.current && issueBackRef.current()) {
      lastBackAt.current = now;
      return true;
    }
    const previous = historyRef.current[historyRef.current.length - 1];
    if (!previous) {
      if (MENU_PHASES.includes(phase)) {
        return false;
      }
      lastBackAt.current = now;
      restoringRef.current = true;
      shellBack();
      return true;
    }
    lastBackAt.current = now;
    restoringRef.current = true;
    historyRef.current.pop();
    setMessage("");
    if (TAB_PHASES.includes(previous) || previous === "sprint") {
      listPhase.current = previous;
    }
    if (phase === "schedule" && previous === "issue" && recipeIssue) {
      setIssueId(recipeIssue.id);
    }
    if (phase === "schedule" && previous === "schedules") {
      setRecipe(blankRecipe());
      setRecipeMode("create");
      setRecipeIssue(null);
    }
    setPhase(previous);
    return true;
  }

  function openCreate() {
    if (CREATE_PHASES.includes(phase)) {
      listPhase.current = phase;
    }
    setCreateSeed(phase === "sprint" ? createSeedForSprint(planningProjectId, openSprint) : null);
    setMessage("");
    setDrawerOpen(false);
    setPhase("create");
  }

  function goDrawer(next) {
    setDrawerOpen(false);
    setMessage("");
    if (next === "home") {
      listPhase.current = "home";
      setPhase("home");
      return;
    }
    if (next === "projects") {
      listPhase.current = "projects";
      setPhase("projects");
      return;
    }
    if (next === "board") {
      openBoard();
      return;
    }
    if (next === "backlog") {
      openBacklog();
      return;
    }
    if (next === "sprints") {
      openSprints();
      return;
    }
    if (next === "schedules") {
      openSchedules();
      return;
    }
    if (next === "calendar") {
      openCalendar();
      return;
    }
    if (next === "gantt") {
      openGantt();
      return;
    }
    if (next === "wbs") {
      openWbs();
      return;
    }
    if (next === "links") {
      openLinks();
      return;
    }
    if (next === "find") {
      openFind();
      return;
    }
    if (next === "create") {
      openCreate();
      return;
    }
    if (next === "settings") {
      openSettings();
      return;
    }
    if (next === "license") {
      openLicense();
      return;
    }
    if (next === "queue") {
      openQueue();
      return;
    }
    if (next === "account") {
      openAccount();
    }
  }

  applyReminderRef.current = applyReminder;
  const tracked = notePhase(historyRef.current, phaseTrack.current, phase, restoringRef.current);
  historyRef.current = tracked.history;
  phaseTrack.current = tracked.previous;
  restoringRef.current = tracked.restoring;
  requestBackRef.current = requestBack;
  canSwipeBackRef.current = signedIn && (!MENU_PHASES.includes(phase) || historyRef.current.length > 0);
  drawerOpenRef.current = drawerOpen;

  return (
    <View style={signedIn ? styles.shell : styles.screen} {...(signedIn ? pageBack.panHandlers : {})}>
      <StatusBar style={signedIn ? "light" : "dark"} />
      {signedIn ? (
        <AppBar
          bellLabel={bellState(notices).label}
          initialsText={initials(account.displayName)}
          menu={MENU_PHASES.includes(phase)}
          onAvatar={() => {
            setDrawerOpen(false);
            openAccount();
          }}
          onBack={requestBack}
          onBell={openNotifications}
          onMenu={() => setDrawerOpen(true)}
          onConnection={toggleForceOffline}
          online={connectionMode(online, forceOffline)}
          title={barTitle()}
          unread={bellState(notices).dot}
        />
      ) : (
        <Text style={styles.title}>Keel</Text>
      )}
      <View style={signedIn ? styles.shellBody : null}>
      {phase === "booting" ? <ActivityIndicator color="#0068B0" /> : null}
      {phase === "locked" ? (
        <View>
          <Text style={styles.message}>Unlock Keel to continue.</Text>
          <PrimaryButton label="Unlock" onPress={promptUnlock} disabled={false} />
        </View>
      ) : null}
      {phase === "signedOut" ? (
        <SignedOut
          address={address}
          username={username}
          password={password}
          busy={busy}
          message={message}
          tone={tone}
          onAddressChange={onAddressChange}
          onUsername={setUsername}
          onPassword={setPassword}
          onCheck={onCheck}
          onSignIn={onSignIn}
          onForgotPassword={onForgotPassword}
          onForgotUsername={onForgotUsername}
        />
      ) : null}
      {phase === "home" && account ? (
        <Home
          account={account}
          busy={busy}
          error={workError}
          cards={
            account.userId && libraryReady
              ? homeCards({
                  widgets: homeWidgets,
                  inbox: inboxView({
                    library,
                    userId: Number(account.userId),
                    today: localToday(),
                    remote: inboxMode === "online" ? remoteIssues || [] : null,
                    offsetMinutes: new Date().getTimezoneOffset(),
                  }),
                  folded: homeFolded,
                  sorts: homeSorts,
                  sqlResults,
                  online: inboxMode === "online",
                })
              : null
          }
          inboxBanner={
            account.userId && libraryReady
              ? inboxView({
                  library,
                  userId: Number(account.userId),
                  today: localToday(),
                  remote: inboxMode === "online" ? remoteIssues || [] : null,
                  offsetMinutes: new Date().getTimezoneOffset(),
                }).banner
              : ""
          }
          needsConnection={
            account.userId && libraryReady
              ? inboxView({
                  library,
                  userId: Number(account.userId),
                  today: localToday(),
                  remote: inboxMode === "online" ? remoteIssues || [] : null,
                  offsetMinutes: new Date().getTimezoneOffset(),
                }).needsConnection
              : ""
          }
          canAddSql={canAddSql}
          missing={missingInbox(homeWidgets || defaultWidgets())}
          form={widgetForm}
          onForm={setWidgetForm}
          onFold={async (card) => {
            const key = card.foldKey;
            const next = homeFolded.includes(key)
              ? homeFolded.filter((item) => item !== key)
              : [...homeFolded, key];
            await rememberFolded(account.userId, next);
          }}
          onSort={(card, column) => {
            setHomeSorts((current) => ({
              ...current,
              [card.foldKey]: nextSort(current[card.foldKey], column),
            }));
          }}
          onDelete={async (card) => {
            if (!card.widget.id) {
              setWorkError("This widget needs a connection.");
              return;
            }
            try {
              await send(account.origin, account.token, "DELETE", `/api/v1/widgets/${card.widget.id}`);
              await refreshWidgets(account);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          onSaveWidget={async (draft) => {
            try {
              const payload = {
                widget_type: draft.widget_type,
                title: draft.title,
                sql: draft.sql,
                row_limit: draft.row_limit ? Number(draft.row_limit) : null,
                refresh_seconds: draft.refresh_seconds ? Number(draft.refresh_seconds) : 0,
              };
              if (draft.id) {
                await send(account.origin, account.token, "PATCH", `/api/v1/widgets/${draft.id}`, {
                  title: draft.title,
                  sql: draft.inbox ? undefined : draft.sql,
                  row_limit: draft.inbox ? undefined : payload.row_limit,
                  refresh_seconds: draft.inbox ? undefined : payload.refresh_seconds,
                });
              } else {
                await send(account.origin, account.token, "POST", "/api/v1/widgets", payload);
              }
              setWidgetForm(null);
              await refreshWidgets(account);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          onRefreshWidget={async (card) => {
            try {
              if (card.inbox) {
                await refreshInbox(account, library);
                return;
              }
              await refreshSqlWidgets(account, [card.widget]);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          onCreate={() => {
            listPhase.current = "home";
            setMessage("");
            setPhase("create");
          }}
          onOpenIssue={(id) => {
            listPhase.current = "home";
            setIssueId(id);
            setPhase("issue");
          }}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onBoard={openBoard}
          onBacklog={() => openBacklog()}
          onSprints={openSprints}
          onSchedules={openSchedules}
          onFind={openFind}
          onCalendar={openCalendar}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              const store = await refreshLibrary(account, library);
              await refreshInbox(account, store || library);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onSettings={() => {
            listPhase.current = "home";
            openSettings();
          }}
          onSignOut={onSignOut}
          onStatus={async (id, status) => {
            if (findIssue(library, id)) {
              const updated = queueUpdate(library, id, { status }, { online: inboxMode === "online" });
              if (updated.error) {
                setWorkError(updated.error);
                return;
              }
              await persistLibrary(account.userId, updated.store);
              scheduleSync(account, updated.store);
              return;
            }
            try {
              await send(account.origin, account.token, "PATCH", `/api/v1/issues/${id}`, { status });
              await refreshInbox(account, library);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          refreshing={refreshing}
        />
      ) : null}
      {phase === "projects" && account ? (
        <Work
          account={account}
          busy={busy}
          error={workError}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onBoard={openBoard}
          onBacklog={() => openBacklog()}
          onSprints={openSprints}
          onSchedules={openSchedules}
          onFind={openFind}
          onCalendar={openCalendar}
          onOpenIssue={(id) => {
            listPhase.current = "projects";
            setIssueId(id);
            setPhase("issue");
          }}
          onOpenProject={(projectId) => {
            openProjectHome(projectId);
          }}
          onProjectSettings={openProjectSettings}
          onCreate={() => {
            listPhase.current = "projects";
            setMessage("");
            setPhase("create");
          }}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              await refreshLibrary(account, library);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onSettings={openSettings}
          onSignOut={onSignOut}
          refreshing={refreshing}
          sections={libraryReady ? workView(library) : null}
        />
      ) : null}
      {phase === "project" && account ? (
        <ProjectHome
          busy={busy}
          error={workError}
          link={settingsLink}
          project={settingsProject}
          refreshing={refreshing}
          onBacklog={() => {
            setBacklogProjectId(settingsProjectId);
            openBacklog({ projectId: settingsProjectId });
          }}
          onBoard={() => {
            setBoardProjectId(settingsProjectId);
            openBoard();
          }}
          onRefresh={() => openProjectHome(settingsProjectId)}
          onSave={saveProjectReadme}
          onNotes={() => openNotes(settingsProjectId, null, "project")}
          onSchedules={() => openSchedules({ projectId: settingsProjectId })}
          onSettings={() => openProjectSettings(settingsProjectId)}
          onSprints={() => openSprints({ projectId: settingsProjectId })}
        />
      ) : null}
      {phase === "notes" && account ? (
        <ProjectNotes
          busy={busy}
          error={workError}
          link={notesLink}
          pageId={notesPageId}
          project={settingsProject}
          refreshing={refreshing}
          tree={notesTree}
          comments={notesComments}
          onAddComment={addNoteComment}
          onAddPage={addNotePage}
          onAddSection={addNoteSection}
          onDeleteComment={deleteNoteComment}
          onDeletePage={deleteNotePage}
          onDeleteSection={deleteNoteSection}
          onOpenPage={showNotePage}
          onRefresh={() => openNotes(settingsProjectId, notesPageId, notesFrom.current)}
          onSavePage={saveNotePage}
        />
      ) : null}
      {phase === "projectSettings" && account ? (
        <ProjectSettings
          busy={busy}
          error={workError}
          link={settingsLink}
          project={settingsProject}
          refreshing={refreshing}
          onDelete={askDeleteProject}
          onSave={saveProjectSettings}
        />
      ) : null}
      {phase === "board" && account ? (
        <Board
          account={account}
          board={boardView({
            library,
            boards: boardMode === "online" ? remoteBoards || [] : null,
            projectId: boardProjectId,
            filter: listFilter,
          })}
          busy={busy}
          error={workError}
          filter={listFilter}
          filterChoices={filterChoices(boardProjectId)}
          onFilter={setListFilter}
          showProject={boardProjectId == null}
          onCreate={() => {
            listPhase.current = "board";
            setMessage("");
            setPhase("create");
          }}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onOpenIssue={(id) => {
            listPhase.current = "board";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={setBoardProjectId}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onBacklog={() => openBacklog()}
          onSprints={openSprints}
          onSchedules={openSchedules}
          onFind={openFind}
          onCalendar={openCalendar}
          onRefresh={() => openBoard({ pull: true })}
          onSettings={() => {
            listPhase.current = "board";
            openSettings();
          }}
          onSignOut={onSignOut}
          onStatus={async (id, status) => {
            if (findIssue(library, id)) {
              const updated = queueUpdate(library, id, { status }, { online: boardMode === "online" });
              if (updated.error) {
                setWorkError(updated.error);
                return;
              }
              await persistLibrary(account.userId, updated.store);
              scheduleSync(account, updated.store);
              return;
            }
            try {
              await send(account.origin, account.token, "PATCH", `/api/v1/issues/${id}`, { status });
              await refreshBoard(account, library);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          refreshing={refreshing}
        />
      ) : null}
      {phase === "backlog" && account ? (
        <Backlog
          account={account}
          backlog={backlogView({
            library,
            projectId: backlogProjectId,
            issues: backlogMode === "online" ? remoteBacklog || [] : null,
            sprints: backlogMode === "online" ? remoteSprints || [] : null,
          })}
          busy={busy}
          error={workError}
          onBoard={openBoard}
          onSprints={openSprints}
          onSchedules={openSchedules}
          onFind={openFind}
          onCalendar={openCalendar}
          onCreate={() => {
            listPhase.current = "backlog";
            setMessage("");
            setPhase("create");
          }}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onOpenIssue={(id) => {
            listPhase.current = "backlog";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={async (id) => {
            setBacklogProjectId(id);
            setRefreshing(true);
            try {
              await refreshBacklog(account, library, id);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
              }
            } finally {
              setRefreshing(false);
            }
          }}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onRefresh={() => openBacklog({ pull: true })}
          onSchedule={async (id, sprint) => {
            if (findIssue(library, id)) {
              const updated = queueUpdate(library, id, { sprint_id: sprint.id }, { online: true, sprint });
              if (updated.error) {
                setWorkError(updated.error);
                return;
              }
              await persistLibrary(account.userId, updated.store);
              scheduleSync(account, updated.store);
              return;
            }
            try {
              await send(account.origin, account.token, "PATCH", `/api/v1/issues/${id}`, { sprint_id: sprint.id });
              scheduleSync(account, libraryRef.current);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWorkError(err.message || FAILED);
            }
          }}
          onSettings={() => {
            listPhase.current = "backlog";
            openSettings();
          }}
          onSignOut={onSignOut}
          refreshing={refreshing}
        />
      ) : null}
      {phase === "sprints" && account ? (
        <Sprints
          account={account}
          busy={busy}
          error={workError}
          onBacklog={() => openBacklog()}
          onBoard={openBoard}
          onFind={openFind}
          onCalendar={openCalendar}
          onCreate={() => {
            listPhase.current = "sprints";
            setMessage("");
            setPhase("create");
          }}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onOpenSprint={(id) => showSprint(planningProjectId, id)}
          onPlan={planSprint}
          onProject={async (id) => {
            setPlanningProjectId(id);
            setRefreshing(true);
            try {
              await refreshPlanning(account, library, id);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
              }
            } finally {
              setRefreshing(false);
            }
          }}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onRefresh={() => openSprints({ pull: true })}
          onSettings={() => {
            listPhase.current = "sprints";
            openSettings();
          }}
          onSignOut={onSignOut}
          planning={planningView({
            library,
            projectId: planningProjectId,
            sprints: planningMode === "online" ? planningSprints || [] : null,
          })}
          refreshing={refreshing}
        />
      ) : null}
      {phase === "sprint" && account ? (
        <SprintScreen
          account={account}
          busy={busy}
          detail={
            openSprint
              ? sprintDetail({
                  library,
                  projectId: planningProjectId,
                  sprint: openSprint,
                  online: planningMode === "online" && Array.isArray(openSprint.issues),
                  filter: openSprint.state === "active" ? listFilter : null,
                })
              : null
          }
          error={workError}
          filter={openSprint && openSprint.state === "active" ? listFilter : null}
          filterChoices={filterChoices(planningProjectId)}
          notice={sprintNotice}
          onFilter={setListFilter}
          onBack={() => {
            listPhase.current = "sprints";
            setPhase("sprints");
          }}
          onComplete={() => {
            Alert.alert(
              "Complete this sprint?",
              "Unfinished issues move to the next planned sprint, or back to the backlog.",
              [
                { text: "Keep it", style: "cancel" },
                { text: "Complete", style: "destructive", onPress: () => completeOpenSprint() },
              ],
            );
          }}
          onOpenIssue={(id) => {
            listPhase.current = "sprint";
            setIssueId(id);
            setPhase("issue");
          }}
          onSave={saveSprint}
          onStart={startOpenSprint}
          refreshing={refreshing}
          onRefresh={() => showSprint(planningProjectId, openSprint && openSprint.id, { pull: true })}
        />
      ) : null}
      {phase === "schedules" && account ? (
        <Schedules
          account={account}
          library={library}
          busy={busy}
          error={workError}
          notice={scheduleNotice}
          onBacklog={() => openBacklog()}
          onBoard={openBoard}
          onCalendar={openCalendar}
          onChange={changeRecipe}
          onCreate={saveRecipe}
          onFind={openFind}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onOpen={(id) => showSchedule(id)}
          onProject={(projectId) => openSchedules(projectId)}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onRefresh={() => openSchedules({ pull: true, projectId: scheduleProjectId })}
          onSettings={() => {
            listPhase.current = "schedules";
            openSettings();
          }}
          onSignOut={onSignOut}
          onSprints={openSprints}
          onSchedules={openSchedules}
          projectId={scheduleProjectId}
          projects={enabledProjects(library).map((project) => ({ id: project.id, key: project.key }))}
          recipe={recipe}
          refreshing={refreshing}
          view={seriesView({
            series: scheduleLink === "online" ? remoteSeries : savedSeries(library, scheduleProjectId),
            saved: savedSeries(library, scheduleProjectId) || [],
            online: scheduleLink === "online",
            known: seriesKnown(library, scheduleProjectId),
          })}
        />
      ) : null}
      {phase === "schedule" && account ? (
        <SeriesScreen
          account={account}
          library={library}
          projectId={(openSeries && openSeries.project_id) || (recipeIssue && recipeIssue.projectId) || scheduleProjectId}
          busy={busy}
          error={workError}
          mode={recipeMode}
          onBack={() => {
            if (recipeIssue) {
              setIssueId(recipeIssue.id);
              setPhase("issue");
              return;
            }
            setRecipe(blankRecipe());
            setRecipeMode("create");
            setPhase("schedules");
          }}
          onBacklog={() => openBacklog()}
          onBoard={openBoard}
          onCalendar={openCalendar}
          onChange={changeRecipe}
          onDelete={() => {
            Alert.alert(DELETE_TITLE, DELETE_BODY, [
              { text: "Keep it", style: "cancel" },
              { text: "Delete", style: "destructive", onPress: () => deleteSchedule() },
            ]);
          }}
          onFind={openFind}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onPause={() => pauseSchedule(openSeries && openSeries.state === "active")}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onSave={saveRecipe}
          canAdd={Boolean(recipeIssue && recipeIssue.type && recipeIssue.type !== "subtask")}
          canRemove={Boolean(recipeIssue && recipeIssue.seriesItemId)}
          onScope={setRecipeScope}
          onSettings={() => {
            listPhase.current = "schedule";
            openSettings();
          }}
          onSignOut={onSignOut}
          onSprints={openSprints}
          onSchedules={openSchedules}
          recipe={recipe}
          reminders={library.reminders}
          reminderNote={reminderNote}
          onReminder={applyReminder}
          scope={recipeScope}
          series={openSeries}
        />
      ) : null}
      {phase === "calendar" && account ? (
        <CalendarScreen
          account={account}
          busy={busy}
          calendar={calendarView({
                  library,
                  remote: calendarLink === "online" ? remoteCalendar || [] : null,
                  completedAt,
                  mode: calendarWhen,
                  view: calendarViewName,
                  focus: calendarFocus,
                  today: localToday(),
                  projectId: calendarProjectId,
                  userId: Number(account.userId),
                  offsetMinutes: new Date().getTimezoneOffset(),
                  filter: listFilter,
                })}
          error={workError}
          filter={listFilter}
          filterChoices={filterChoices(calendarProjectId)}
          onBacklog={() => openBacklog()}
          onBoard={openBoard}
          onFilter={setListFilter}
          showProject={calendarProjectId == null}
          onCreate={() => {
            listPhase.current = "calendar";
            setMessage("");
            setPhase("create");
          }}
          onFind={openFind}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onMode={async (when) => {
            setCalendarWhen(when);
            setRefreshing(true);
            try {
              await refreshCalendar(account, library, calendarProjectId, when);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setCalendarLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onMove={(direction) => {
            setCalendarFocus((current) => moveFocus(calendarViewName, current, localToday(), direction));
          }}
          onOpenIssue={(id) => {
            listPhase.current = "calendar";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={async (projectId) => {
            setCalendarProjectId(projectId);
            setRefreshing(true);
            try {
              await refreshCalendar(account, library, projectId, calendarWhen);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setCalendarLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              const store = await refreshLibrary(account, library);
              await refreshCalendar(account, store || library, calendarProjectId, calendarWhen);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setCalendarLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onSettings={() => {
            listPhase.current = "calendar";
            openSettings();
          }}
          onSignOut={onSignOut}
          onSprints={openSprints}
          onSchedules={openSchedules}
          onView={(next) => {
            setCalendarFocus((current) => focusForView(next, calendarViewName, current, localToday()));
            setCalendarViewName(next);
          }}
          projectId={calendarProjectId}
          refreshing={refreshing}
        />
      ) : null}
      {phase === "gantt" && account ? (
        <GanttScreen
          busy={busy}
          chart={ganttView({
            library,
            remote: ganttLink === "online" ? remoteGantt || [] : null,
            links: ganttLink === "online" ? ganttLinks : [],
            view: ganttViewName,
            focus: ganttFocus,
            today: localToday(),
            projectId: ganttProjectId,
            userId: Number(account.userId),
            filter: listFilter,
          })}
          error={workError}
          filter={listFilter}
          filterChoices={filterChoices(ganttProjectId)}
          onFilter={setListFilter}
          onMove={(direction) => {
            setGanttFocus((current) => ganttMoveFocus(ganttViewName, current, localToday(), direction));
          }}
          onOpenIssue={(id) => {
            listPhase.current = "gantt";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={async (projectId) => {
            setGanttProjectId(projectId);
            setRefreshing(true);
            try {
              await refreshGantt(account, library, projectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setGanttLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              const store = await refreshLibrary(account, library);
              await refreshGantt(account, store || library, ganttProjectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setGanttLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onView={(next) => {
            setGanttFocus((current) => ganttFocusForView(next, ganttViewName, current, localToday()));
            setGanttViewName(next);
          }}
          projectId={ganttProjectId}
          refreshing={refreshing}
          showProject={ganttProjectId == null}
        />
      ) : null}
      {phase === "wbs" && account ? (
        <WbsScreen
          busy={busy}
          chart={wbsView({
            library,
            remote: wbsLink === "online" ? remoteWbs || [] : null,
            projectId: wbsProjectId,
            userId: Number(account.userId),
            filter: listFilter,
            people: library.people || [],
            sprints: wbsSprints,
            layout: wbsLayout,
            breakdown: wbsBreakdown,
            series: wbsLink === "online" ? wbsSeries : null,
            show: wbsFields,
            explicit: wbsExplicit,
          })}
          error={workError}
          filter={listFilter}
          filterChoices={filterChoices(wbsProjectId)}
          onField={(key) => {
            setWbsFields((current) => {
              const base = wbsExplicit ? current : ["type", "status"];
              return base.includes(key) ? base.filter((item) => item !== key) : [...base, key];
            });
            setWbsExplicit(true);
          }}
          onFilter={setListFilter}
          onBreakdown={setWbsBreakdown}
          onLayout={setWbsLayout}
          onOpenIssue={(id) => {
            listPhase.current = "wbs";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={async (projectId) => {
            setWbsProjectId(projectId);
            setRefreshing(true);
            try {
              await refreshWbs(account, library, projectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWbsLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              const store = await refreshLibrary(account, library);
              await refreshWbs(account, store || library, wbsProjectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setWbsLink("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          projectId={wbsProjectId}
          refreshing={refreshing}
          showProject={wbsProjectId == null}
        />
      ) : null}
      {phase === "links" && account ? (
        <LinksScreen
          busy={busy}
          chart={linkMap({
            library,
            remote: linkMode === "online" ? remoteLinks || [] : null,
            links: linkMode === "online" ? linkEdges : [],
            projectId: linkProjectId,
            userId: Number(account.userId),
            filter: listFilter,
          })}
          error={workError}
          filter={listFilter}
          filterChoices={filterChoices(linkProjectId)}
          onFilter={setListFilter}
          onOpenIssue={(id) => {
            listPhase.current = "links";
            setIssueId(id);
            setPhase("issue");
          }}
          onProject={async (projectId) => {
            setLinkProjectId(projectId);
            setRefreshing(true);
            try {
              await refreshLinks(account, library, projectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setLinkMode("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              const store = await refreshLibrary(account, library);
              await refreshLinks(account, store || library, linkProjectId);
            } catch (err) {
              if (err.status === 401) {
                await clearAccount();
                setTone("error");
                setMessage("Sign in.");
                return;
              }
              setLinkMode("offline");
              setWorkError(err.message || FAILED);
            } finally {
              setRefreshing(false);
            }
          }}
          projectId={linkProjectId}
          refreshing={refreshing}
          showProject={linkProjectId == null}
        />
      ) : null}
      {phase === "find" && account ? (
        <FindScreen
          account={account}
          busy={busy}
          error={workError}
          onBacklog={() => openBacklog()}
          onBoard={openBoard}
          onCalendar={openCalendar}
          onCreate={() => {
            listPhase.current = "find";
            setMessage("");
            setPhase("create");
          }}
          onHome={() => {
            listPhase.current = "home";
            setPhase("home");
          }}
          onOpen={(row) => {
            if (row.target === "issue") {
              listPhase.current = "find";
              setIssueId(row.id);
              setPhase("issue");
              return;
            }
            if (row.target === "project") {
              openSprints(row.projectId);
              return;
            }
            if (row.target === "sprint") {
              setPlanningProjectId(row.projectId || null);
              showSprint(row.projectId, row.id);
              return;
            }
            if (row.target === "note") {
              openNotes(row.projectId, row.id, "find");
            }
          }}
          onProjects={() => {
            listPhase.current = "projects";
            setPhase("projects");
          }}
          onSearch={runFind}
          onSettings={() => {
            listPhase.current = "find";
            openSettings();
          }}
          onSignOut={onSignOut}
          onSprints={openSprints}
          onSchedules={openSchedules}
          result={findResult}
        />
      ) : null}
      {phase === "create" && account ? (
        <CreateIssue
          account={account}
          busy={busy}
          library={library}
          seed={createSeed}
          onCancel={() => setPhase(listPhase.current)}
          onFile={async (draft) => {
            const filed = queueCreate(library, draft);
            if (filed.error) {
              return filed.error;
            }
            await persistLibrary(account.userId, filed.store);
            setPhase(listPhase.current);
            scheduleSync(account, filed.store);
            return null;
          }}
        />
      ) : null}
      {phase === "issue" && account && issueId ? (
        <IssueDetail
          account={account}
          issueId={issueId}
          onRegisterBack={(action) => {
            issueBackRef.current = action;
          }}
          onDiscard={async (id) => {
            await persistLibrary(account.userId, discardIssue(library, id));
          }}
          onKeepPhone={async (id) => {
            const next = choosePhone(library, id);
            await persistLibrary(account.userId, next);
            scheduleSync(account, next);
          }}
          onKeepServer={async (id, serverIssue) => {
            await persistLibrary(account.userId, chooseServer(library, id, serverIssue, null));
          }}
          onRecreate={async (id) => {
            const next = queueRecreate(library, id);
            await persistLibrary(account.userId, next);
            scheduleSync(account, next);
          }}
          onEditSeries={(seriesId, page) => showSchedule(seriesId, page)}
          onRepeat={openRepeat}
          holdOffline={forceOffline}
          onRemember={async (issue, page) => {
            await persistLibrary(account.userId, rememberDetail(library, issue.id, issue, page));
          }}
          onUpdate={async (id, changes, options) => {
            const updated = queueUpdate(library, id, changes, options);
            if (updated.error) {
              return updated.error;
            }
            await persistLibrary(account.userId, updated.store);
            scheduleSync(account, updated.store);
            return null;
          }}
          onDelete={async (id) => {
            const removed = queueDelete(library, id);
            if (removed.error) {
              return removed.error;
            }
            await persistLibrary(account.userId, removed.store);
            setPhase(listPhase.current);
            scheduleSync(account, removed.store);
            return null;
          }}
          onComment={async (id, text) => {
            if (!findIssue(library, id)) {
              const body = String(text || "").trim();
              if (!body) {
                return "A comment needs a body.";
              }
              try {
                await send(account.origin, account.token, "POST", `/api/v1/issues/${id}/comments`, { body });
              } catch (err) {
                if (err.status === 401) {
                  await clearAccount();
                  setTone("error");
                  setMessage("Sign in.");
                }
                return err.message || "Could not connect.";
              }
              return null;
            }
            const added = queueComment(library, id, text, account.displayName);
            if (added.error) {
              return added.error;
            }
            await persistLibrary(account.userId, added.store);
            scheduleSync(account, added.store);
            return null;
          }}
          onRemoveComment={async (id, commentId) => {
            const removed = queueRemoveComment(library, id, commentId);
            if (removed.error) {
              return removed.error;
            }
            await persistLibrary(account.userId, removed.store);
            scheduleSync(account, removed.store);
            return null;
          }}
          onAddChild={async (draft) => {
            const filed = queueCreate(library, draft);
            if (filed.error) {
              return filed.error;
            }
            await persistLibrary(account.userId, filed.store);
            scheduleSync(account, filed.store);
            return null;
          }}
          onUnauthorized={async () => {
            await clearAccount();
            setTone("error");
            setMessage("Sign in.");
          }}
          reminderNote={reminderNote}
          onReminder={applyReminder}
          library={library}
        />
      ) : null}
      {phase === "notifications" && account ? (
        <NotificationsScreen
          error={noticeError}
          notices={notices}
          onDelete={deleteNoticeItem}
          onDeleteAll={deleteAllNoticeItems}
          onOpen={openNoticeItem}
        />
      ) : null}
      {phase === "account" && account ? (
        <AccountScreen
          busy={busy}
          error={workError}
          link={accountLink}
          refreshing={refreshing}
          tokenId={account.tokenId}
          view={accountView}
          onRevoke={askRevokeDevice}
          onSavePassword={savePassword}
          onSavePreferences={savePreferences}
          onSaveProfile={saveProfile}
          onSignOut={onSignOut}
          phoneAlert={phoneAlert}
          reminders={library.reminders}
          reminderNote={reminderNote}
          onReminder={applyReminder}
        />
      ) : null}
      {phase === "settings" && account ? (
        <View>
          <Text style={styles.label}>Lock</Text>
          {LOCK_OPTIONS.map((option) => (
            <Pressable
              key={option.id}
              onPress={() => saveLock(option.id)}
              style={styles.choice}
            >
              <Text style={styles.choiceText}>
                {lockSetting === option.id ? "● " : "○ "}
                {option.title}
              </Text>
            </Pressable>
          ))}
          {!hasDeviceLock ? (
            <Text style={styles.message}>
              This phone has no PIN or fingerprint, so Keel opens without asking.
            </Text>
          ) : null}
          <Text style={styles.label}>Saved projects</Text>
          {libraryReady
            ? Object.values(library.projects)
                .sort((left, right) => left.key.localeCompare(right.key))
                .map((project) => (
                  <View key={project.id} style={styles.projectSwitch}>
                    <Text style={styles.choiceText}>
                      {project.key} · {project.name}
                    </Text>
                    <Switch
                      onValueChange={(enabled) => toggleProject(project.id, enabled)}
                      thumbColor={project.enabled ? "#FFFFFF" : "#8AA0B2"}
                      trackColor={{ false: "#D5E2EC", true: "#0068B0" }}
                      value={project.enabled}
                    />
                  </View>
                ))
            : null}
          <Text style={styles.label}>Phone name</Text>
          <TextInput
            autoCapitalize="words"
            editable={!busy}
            onChangeText={setDraftLabel}
            placeholder={deviceLabel()}
            placeholderTextColor="#8AA0B2"
            style={styles.input}
            value={draftLabel}
          />
          <PrimaryButton label="Save name" onPress={saveLabel} disabled={busy} />
          {message ? (
            <Text style={tone === "ok" ? styles.ok : styles.error}>{message}</Text>
          ) : null}
        </View>
      ) : null}
      {phase === "license" ? (
        <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
          <Text selectable style={styles.licenseText}>{LICENSE_TEXT}</Text>
        </ScrollView>
      ) : null}
      {phase === "queue" ? (
        <OfflineQueue
          rows={presentQueue(library)}
          onOpen={(id) => {
            listPhase.current = "queue";
            setIssueId(id);
            setPhase("issue");
          }}
          onRemove={(row) => {
            Alert.alert("Remove this change?", "It will not be sent to the server.", [
              { text: "Keep it", style: "cancel" },
              {
                text: "Remove",
                style: "destructive",
                onPress: () => {
                  if (!account) {
                    return;
                  }
                  const dropped = dropQueueItem(library, row.id);
                  if (dropped.error) {
                    Alert.alert("Could not remove this change", dropped.error);
                    return;
                  }
                  persistLibrary(account.userId, dropped.store);
                },
              },
            ]);
          }}
        />
      ) : null}
      </View>
      {signedIn && TAB_PHASES.includes(phase) ? (
        <TabBar
          phase={phase === "projects" ? "projects" : phase}
          onBoard={() => goDrawer("board")}
          onFind={() => goDrawer("find")}
          onHome={() => goDrawer("home")}
          onProjects={() => goDrawer("projects")}
        />
      ) : null}
      {signedIn && CREATE_PHASES.includes(phase) ? (
        <Pressable
          accessibilityLabel="Create issue"
          accessibilityRole="button"
          onPress={openCreate}
          style={[styles.fab, TAB_PHASES.includes(phase) ? null : styles.fabLow]}
        >
          <Text style={styles.fabText}>+</Text>
        </Pressable>
      ) : null}
      {signedIn && drawerOpen ? (
        <Drawer
          label={account.label}
          name={account.displayName}
          phase={phase}
          waiting={(library.queue || []).length}
          onClose={() => setDrawerOpen(false)}
          onSelect={goDrawer}
          onSignOut={() => {
            setDrawerOpen(false);
            onSignOut();
          }}
        />
      ) : null}
      <Modal
        animationType="fade"
        onRequestClose={() => setSnoozeIssueId(null)}
        transparent
        visible={snoozeIssueId != null}
      >
        <View style={styles.dropdownLayer}>
          <Pressable accessibilityLabel="Close" onPress={() => setSnoozeIssueId(null)} style={styles.dropdownScrim} />
          <View style={styles.calendarSheet}>
            <Text style={styles.sectionHeading}>Snooze overdue</Text>
            <DateTimeField label="Until" value={snoozeUntil} onChange={setSnoozeUntil} />
            <View style={styles.calendarActions}>
              <TextButton label="Cancel" onPress={() => setSnoozeIssueId(null)} disabled={false} />
              <TextButton
                label="Snooze"
                disabled={false}
                onPress={async () => {
                  const failure = await applyReminder({
                    type: "snooze",
                    issueId: snoozeIssueId,
                    until: snoozeUntil,
                  });
                  if (failure) {
                    Alert.alert("Snooze", failure);
                    return;
                  }
                  setSnoozeIssueId(null);
                }}
              />
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}

const TYPE_OPTIONS = [
  { id: "epic", title: "Epic" },
  { id: "story", title: "Story" },
  { id: "subtask", title: "Subtask" },
];
const STATUS_OPTIONS = [
  { id: "todo", title: "To Do" },
  { id: "in_progress", title: "In Progress" },
  { id: "in_review", title: "In Review" },
  { id: "blocked", title: "Blocked" },
  { id: "done", title: "Done" },
  { id: "cancelled", title: "Cancelled" },
];
const PRIORITY_OPTIONS = [
  { id: "p1", title: "P1 — Highest" },
  { id: "p2", title: "P2 — Critical" },
  { id: "p3", title: "P3 — Major" },
  { id: "p4", title: "P4 — Minor" },
  { id: "p5", title: "P5 — Trivial" },
];
const IMPACT_OPTIONS = [
  { id: "", title: "None" },
  { id: "critical", title: "Critical" },
  { id: "high", title: "High" },
  { id: "medium", title: "Medium" },
  { id: "low", title: "Low" },
];
const RISK_ASSESSMENT_OPTIONS = [
  { id: "", title: "None" },
  { id: "critical", title: "Critical" },
  { id: "high", title: "High" },
  { id: "medium", title: "Medium" },
  { id: "low", title: "Low" },
];

function confirmLeaveIssue(onLeave, onStay) {
  const prompt = leaveIssuePrompt();
  Alert.alert(
    prompt.title,
    prompt.message,
    [
      { text: prompt.stay, style: "cancel", onPress: onStay },
      { text: prompt.leave, style: "destructive", onPress: onLeave },
    ],
    { cancelable: true, onDismiss: onStay },
  );
}

function CreateIssue({ account, library, busy, seed, onCancel, onFile }) {
  const projects = Object.values(library.projects || {})
    .filter((project) => project.enabled)
    .sort((left, right) => left.key.localeCompare(right.key));
  const opening = createOpening(projects, seed);
  const openingProject = opening.project;
  const openingLabel = openingProject ? projectLabel(openingProject) : "";
  const [projectId, setProjectId] = useState(openingProject ? String(openingProject.id) : "");
  const [projectQuery, setProjectQuery] = useState(openingLabel);
  const [projectCommitted, setProjectCommitted] = useState(openingLabel);
  const project = projects.find((item) => String(item.id) === projectId) || null;
  const currency = projectCurrency(project);
  const [type, setType] = useState("story");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [definitionOfDone, setDefinitionOfDone] = useState("");
  const [location, setLocation] = useState("");
  const [targetRelease, setTargetRelease] = useState("");
  const [status, setStatus] = useState("todo");
  const [priority, setPriority] = useState("p4");
  const [impact, setImpact] = useState("");
  const [riskAssessment, setRiskAssessment] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [assigneeQuery, setAssigneeQuery] = useState("");
  const [assigneeCommitted, setAssigneeCommitted] = useState("");
  const [approverId, setApproverId] = useState("");
  const [approverQuery, setApproverQuery] = useState("");
  const [approverCommitted, setApproverCommitted] = useState("");
  const [parentIssue, setParentIssue] = useState(null);
  const [parentQuery, setParentQuery] = useState("");
  const [parentCommitted, setParentCommitted] = useState("");
  const [sprintId, setSprintId] = useState(opening.sprintId);
  const [labels, setLabels] = useState("");
  const [estimate, setEstimate] = useState("");
  const [remaining, setRemaining] = useState("");
  const [spent, setSpent] = useState("");
  const [points, setPoints] = useState("");
  const [businessValue, setBusinessValue] = useState("");
  const [plannedValue, setPlannedValue] = useState(formatMoney(0, currency, "edit"));
  const [earnedValue, setEarnedValue] = useState(formatMoney(0, currency, "edit"));
  const [actualCost, setActualCost] = useState(formatMoney(0, currency, "edit"));
  useEffect(() => {
    const zero = formatMoney(0, currency, "edit");
    setPlannedValue((current) => (untouchedCost(current) ? zero : current));
    setEarnedValue((current) => (untouchedCost(current) ? zero : current));
    setActualCost((current) => (untouchedCost(current) ? zero : current));
  }, [currency]);
  const [start, setStart] = useState("");
  const [due, setDue] = useState("");
  const [sprints, setSprints] = useState(openingSprints(openingProject, seed));
  const [issueCatalog, setIssueCatalog] = useState([]);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const filing = useRef(false);
  const filed = useRef(false);
  const clientKey = useRef(newClientKey());

  useEffect(() => {
    setParentIssue(null);
    setParentQuery("");
    setParentCommitted("");
    if (!project) {
      setSprints([]);
      setIssueCatalog([]);
      setSprintId("");
      return undefined;
    }
    setSprintId(defaultSprintId(project, seed));
    let active = true;
    const saved = Object.values(project.issues || {})
      .filter((issue) => Number(issue.id) > 0 && issue.raw)
      .map((issue) => ({
        id: issue.id,
        key: issue.raw.key,
        title: issue.raw.title,
        type: issue.raw.type,
        projectId: project.id,
      }));
    readAll(account.origin, account.token, `/api/v1/projects/${project.id}/sprints`)
      .then((rows) => {
        if (!active) {
          return;
        }
        setSprints(sprintsForCreate(rows, project, seed));
      })
      .catch(() => {
        if (active) {
          setSprints(sprintsForCreate(null, project, seed));
        }
      });
    readAll(account.origin, account.token, `/api/v1/projects/${project.id}/issues`)
      .then((rows) => {
        if (!active) {
          return;
        }
        setIssueCatalog(
          (rows || []).map((row) => ({
            id: row.id,
            key: row.key,
            title: row.title,
            type: row.type,
            projectId: project.id,
          })),
        );
      })
      .catch(() => {
        if (active) {
          setIssueCatalog(saved);
        }
      });
    return () => {
      active = false;
    };
  }, [account.origin, account.token, project && project.id, seed]);

  function chooseProject(option) {
    const next = projects.find((item) => item.id === option.id);
    if (!next) {
      return;
    }
    setProjectId(String(next.id));
    setProjectQuery(option.label);
    setProjectCommitted(option.label);
  }

  function chooseAssignee(option) {
    setAssigneeId(option.id == null ? "" : String(option.id));
    const shown = option.id == null ? "" : option.label;
    setAssigneeQuery(shown);
    setAssigneeCommitted(shown);
  }

  function chooseApprover(option) {
    setApproverId(option.id == null ? "" : String(option.id));
    const shown = option.id == null ? "" : option.label;
    setApproverQuery(shown);
    setApproverCommitted(shown);
  }

  function chooseParent(option) {
    setParentIssue({
      id: option.id,
      type: option.type,
      projectId: option.projectId,
    });
    setParentQuery(option.label);
    setParentCommitted(option.label);
  }

  async function file() {
    if (filing.current || filed.current) {
      return;
    }
    filing.current = true;
    setSubmitting(true);
    let accepted = false;
    try {
      if (!project || lookupDirty(projectCommitted, projectQuery)) {
        setError(LOOKUP_PROJECT);
        return;
      }
      if (lookupDirty(assigneeCommitted, assigneeQuery)) {
        setError(LOOKUP_PERSON);
        return;
      }
      if (lookupDirty(approverCommitted, approverQuery)) {
        setError(LOOKUP_PERSON);
        return;
      }
      if (lookupDirty(parentCommitted, parentQuery)) {
        setError(LOOKUP_ISSUE);
        return;
      }
      const prepared = prepareCreate({
        title,
        projectId: project.id,
        type,
        description,
        definitionOfDone,
        location,
        targetRelease,
        status,
        priority,
        impact,
        riskAssessment,
        assigneeId: assigneeId ? Number(assigneeId) : null,
        approverId: approverId ? Number(approverId) : null,
        parent: parentIssue,
        sprintId: sprintId ? Number(sprintId) : null,
        estimate,
        remaining,
        spent,
        points,
        businessValue,
        plannedValue,
        earnedValue,
        actualCost,
        currency,
        start,
        due,
        labels,
      });
      if (prepared.error) {
        setError(prepared.error);
        return;
      }
      const failure = await onFile({ ...prepared.draft, client_key: clientKey.current });
      if (failure) {
        setError(failure);
        return;
      }
      accepted = true;
      filed.current = true;
    } finally {
      if (!accepted) {
        filing.current = false;
        setSubmitting(false);
      }
    }
  }

  if (!projects.length) {
    return (
      <View>
        <Text style={styles.message}>Save a project before creating an issue.</Text>
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.workContent} keyboardShouldPersistTaps="handled" style={styles.work}>
      <LookupField
        label="Project"
        placeholder="Choose a project"
        query={projectQuery}
        options={suggestProjects(projects, projectQuery)}
        onChangeText={(text) => {
          setProjectQuery(text);
          if (!text.trim()) {
            setProjectId("");
            setProjectCommitted("");
          }
        }}
        onPick={chooseProject}
      />
      <Dropdown label="Type" value={type} options={TYPE_OPTIONS} onChange={setType} />
      <Field label="Title" value={title} onChange={setTitle} />
      <Field label="Description" value={description} onChange={setDescription} multiline />
      <Field
        label="Definition of Done"
        value={definitionOfDone}
        onChange={setDefinitionOfDone}
        multiline
      />
      <Dropdown label="Status" value={status} options={STATUS_OPTIONS} onChange={setStatus} />
      <Dropdown label="Priority" value={priority} options={PRIORITY_OPTIONS} onChange={setPriority} />
      <Dropdown label="Impact" value={impact} options={IMPACT_OPTIONS} onChange={setImpact} />
      <Dropdown label="Risk assessment" value={riskAssessment} options={RISK_ASSESSMENT_OPTIONS} onChange={setRiskAssessment} />
      <LookupField
        label="Assignee"
        placeholder="Unassigned"
        query={assigneeQuery}
        options={suggestPeople(library.people || [], assigneeQuery)}
        onChangeText={(text) => {
          setAssigneeQuery(text);
          if (!text.trim()) {
            setAssigneeId("");
            setAssigneeCommitted("");
          }
        }}
        onPick={chooseAssignee}
      />
      <LookupField
        label="Approver"
        placeholder="None"
        query={approverQuery}
        options={suggestPeople(library.people || [], approverQuery, "None")}
        onChangeText={(text) => {
          setApproverQuery(text);
          if (!text.trim()) {
            setApproverId("");
            setApproverCommitted("");
          }
        }}
        onPick={chooseApprover}
      />
      <LookupField
        label="Parent"
        placeholder="No parent"
        query={parentQuery}
        options={suggestIssues(issueCatalog, parentQuery)}
        onChangeText={(text) => {
          setParentQuery(text);
          if (!text.trim()) {
            setParentIssue(null);
            setParentCommitted("");
          }
        }}
        onPick={chooseParent}
      />
      <Dropdown label="Sprint" value={sprintId} options={assignableSprints(sprints)} onChange={setSprintId} />
      <Field label="Labels" value={labels} onChange={setLabels} placeholder="hull, deck" />
      <Field label="Story points" value={points} onChange={setPoints} placeholder="5" keyboardType="number-pad" />
      <Field label="Business value" value={businessValue} onChange={setBusinessValue} placeholder="8" keyboardType="number-pad" />
      <DateTimeField label="Start" value={start} onChange={setStart} />
      <DateTimeField label="Due" value={due} onChange={setDue} />
      <Field
        label="Location"
        value={location}
        onChange={setLocation}
        placeholder="Where will this happen?"
      />
      <Field
        label="Target Release"
        value={targetRelease}
        onChange={setTargetRelease}
        placeholder="Which release is this for?"
      />
      <Field label="Estimate" value={estimate} onChange={setEstimate} placeholder="1h 30m" />
      <Field label="Remaining" value={remaining} onChange={setRemaining} placeholder="45m" />
      <Field label="Time spent" value={spent} onChange={setSpent} placeholder="30m" />
      <MoneyField label="Planned value (PV)" value={plannedValue} onChange={setPlannedValue} currency={currency} />
      <MoneyField label="Earned value (EV)" value={earnedValue} onChange={setEarnedValue} currency={currency} />
      <MoneyField label="Actual cost (AC)" value={actualCost} onChange={setActualCost} currency={currency} />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <PrimaryButton label="Create issue" onPress={file} disabled={busy || submitting} />
    </ScrollView>
  );
}

function assigneeOpening(issue, library, page) {
  if (!issue.assignee_id) {
    return "";
  }
  const person = (library.people || []).find((item) => item.id === issue.assignee_id);
  if (person && person.display_name) {
    return person.display_name;
  }
  if (page && page.assignee && page.assignee !== "Unassigned") {
    return page.assignee;
  }
  return "";
}

function approverOpening(issue, library, page) {
  if (!issue.approver_id) {
    return "";
  }
  const person = (library.people || []).find((item) => item.id === issue.approver_id);
  if (person && person.display_name) {
    return person.display_name;
  }
  if (page && page.approver && page.approver !== "None") {
    return page.approver;
  }
  return "";
}

function linkRowsFromSearch(payload, excludeId, local) {
  if (!payload) {
    return [];
  }
  if (payload.target) {
    if (payload.target !== "issue" || !payload.issue_id || payload.issue_id === excludeId) {
      return [];
    }
    const known = (local || []).find((item) => item.id === payload.issue_id);
    return [{
      id: payload.issue_id,
      key: (known && known.key) || payload.key || "",
      title: (known && known.title) || payload.key || "",
      type: (known && known.type) || "",
      projectId: payload.project_id || (known && known.projectId) || null,
    }];
  }
  return (payload.issues || [])
    .filter((hit) => hit.id !== excludeId)
    .map((hit) => ({
      id: hit.id,
      key: hit.key,
      title: hit.title,
      type: hit.type || "",
      projectId: null,
    }));
}

function savedIssueCatalog(library, projectId, excludeId) {
  const rows = [];
  for (const project of Object.values((library && library.projects) || {})) {
    if (projectId && project.id !== projectId) {
      continue;
    }
    for (const record of Object.values(project.issues || {})) {
      if (!record.raw || Number(record.id) <= 0 || record.id === excludeId) {
        continue;
      }
      rows.push({
        id: record.id,
        key: record.raw.key,
        title: record.raw.title,
        type: record.raw.type,
        projectId: project.id,
      });
    }
  }
  return rows;
}

function parentLookupLabel(catalog, parentKey) {
  const key = String(parentKey || "").trim();
  if (!key) {
    return "";
  }
  const found = (catalog || []).find(
    (item) => String(item.key || "").toUpperCase() === key.toUpperCase(),
  );
  return found ? issueLabel(found) : key;
}

function storedParentCatalog(project, excludeId) {
  if (!project) {
    return [];
  }
  return Object.values(project.issues || {})
    .filter((item) => Number(item.id) > 0 && item.id !== excludeId && item.raw)
    .map((item) => ({
      id: item.id,
      key: item.raw.key,
      title: item.raw.title,
      type: item.raw.type,
      projectId: project.id,
      parentId: item.raw.parent_id || null,
      raw: item.raw,
    }));
}

function parentRecordFromRow(row, projectId) {
  return {
    id: row.id,
    key: row.key,
    title: row.title,
    type: row.type,
    projectId,
    parentId: row.parent_id || null,
    raw: null,
  };
}

function assumedParentType(issueType) {
  if (issueType === "story") {
    return "epic";
  }
  if (issueType === "subtask") {
    return "story";
  }
  return "";
}

function openingParent(issue, page, project) {
  if (!issue.parent_id) {
    return { record: null, label: "" };
  }
  const stored = project
    ? Object.values(project.issues || {}).find((item) => item.id === issue.parent_id && item.raw)
    : null;
  if (stored) {
    const record = {
      id: stored.id,
      key: stored.raw.key,
      title: stored.raw.title,
      type: stored.raw.type,
      projectId: issue.project_id,
      parentId: stored.raw.parent_id || null,
      raw: stored.raw,
    };
    return { record, label: issueLabel(record) };
  }
  if (page && page.parent && page.parent.id === issue.parent_id) {
    const record = {
      id: page.parent.id,
      key: page.parent.key,
      title: page.parent.title,
      type: assumedParentType(issue.type),
      projectId: issue.project_id,
      parentId: null,
      raw: null,
    };
    return { record, label: issueLabel(record) };
  }
  return {
    record: {
      id: issue.parent_id,
      key: "",
      title: "",
      type: assumedParentType(issue.type),
      projectId: issue.project_id,
      parentId: null,
      raw: null,
    },
    label: "",
  };
}

function EditIssue({ account, issue, library, page, project, onCancel, onSave }) {
  const [type, setType] = useState(issue.type || "story");
  const [title, setTitle] = useState(issue.title || "");
  const [description, setDescription] = useState(issue.description || "");
  const [definitionOfDone, setDefinitionOfDone] = useState(issue.definition_of_done || "");
  const [location, setLocation] = useState(issue.location || "");
  const [targetRelease, setTargetRelease] = useState(issue.target_release || "");
  const [status, setStatus] = useState(issue.status || "todo");
  const [priority, setPriority] = useState(issue.priority || "p4");
  const [impact, setImpact] = useState(issue.impact || "");
  const [riskAssessment, setRiskAssessment] = useState(issue.risk_assessment || "");
  const openedAssignee = assigneeOpening(issue, library, page);
  const [assigneeId, setAssigneeId] = useState(issue.assignee_id ? String(issue.assignee_id) : "");
  const [assigneeQuery, setAssigneeQuery] = useState(openedAssignee);
  const [assigneeCommitted, setAssigneeCommitted] = useState(openedAssignee);
  const openedApprover = approverOpening(issue, library, page);
  const [approverId, setApproverId] = useState(issue.approver_id ? String(issue.approver_id) : "");
  const [approverQuery, setApproverQuery] = useState(openedApprover);
  const [approverCommitted, setApproverCommitted] = useState(openedApprover);
  const openedParent = openingParent(issue, page, project);
  const [parentIssue, setParentIssue] = useState(openedParent.record);
  const [parentQuery, setParentQuery] = useState(openedParent.label);
  const [parentCommitted, setParentCommitted] = useState(openedParent.label);
  const parentEdit = useRef({
    issue: openedParent.record,
    query: openedParent.label,
    committed: openedParent.label,
  });
  parentEdit.current = { issue: parentIssue, query: parentQuery, committed: parentCommitted };
  const [issueCatalog, setIssueCatalog] = useState(() => storedParentCatalog(project, issue.id));
  const [sprintId, setSprintId] = useState(issue.sprint_id ? String(issue.sprint_id) : "");
  const [labels, setLabels] = useState((issue.labels || []).join(", "));
  const [estimate, setEstimate] = useState(
    issue.estimate_minutes === null || issue.estimate_minutes === undefined
      ? ""
      : formatMinutes(issue.estimate_minutes),
  );
  const [remaining, setRemaining] = useState(
    issue.remaining_minutes === null || issue.remaining_minutes === undefined
      ? ""
      : formatMinutes(issue.remaining_minutes),
  );
  const [spent, setSpent] = useState(
    issue.spent_minutes === null || issue.spent_minutes === undefined
      ? ""
      : formatMinutes(issue.spent_minutes),
  );
  const [points, setPoints] = useState(
    issue.story_points === null || issue.story_points === undefined
      ? ""
      : String(issue.story_points),
  );
  const [businessValue, setBusinessValue] = useState(
    issue.business_value === null || issue.business_value === undefined
      ? ""
      : String(issue.business_value),
  );
  const currency = projectCurrency(project);
  const [plannedValue, setPlannedValue] = useState(
    formatMoney(issue.planned_value_cents ?? 0, currency, "edit"),
  );
  const [earnedValue, setEarnedValue] = useState(
    formatMoney(issue.earned_value_cents ?? 0, currency, "edit"),
  );
  const [actualCost, setActualCost] = useState(
    formatMoney(issue.actual_cost_cents ?? 0, currency, "edit"),
  );
  const [start, setStart] = useState(inputWhen(issue.start_at));
  const [due, setDue] = useState(inputWhen(issue.due_at));
  const [sprints, setSprints] = useState(project && project.sprint ? [project.sprint] : []);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!project) {
      return undefined;
    }
    let active = true;
    readAll(account.origin, account.token, `/api/v1/projects/${project.id}/sprints`)
      .then((rows) => {
        if (!active) {
          return;
        }
        const open = (rows || []).filter((row) => row.state === "active" || row.state === "planned");
        const visible = open.length ? open : project.sprint ? [project.sprint] : [];
        if (issue.sprint_id && !visible.some((row) => row.id === issue.sprint_id)) {
          visible.push({
            id: issue.sprint_id,
            name: (page && page.sprintName) || "Current sprint",
            state: "planned",
          });
        }
        setSprints(visible);
        setConnected(true);
      })
      .catch(() => {
        if (active) {
          setConnected(false);
          setSprints(project.sprint ? [project.sprint] : []);
        }
      });
    return () => {
      active = false;
    };
  }, [account.origin, account.token, project && project.id]);

  useEffect(() => {
    const local = storedParentCatalog(project, issue.id);
    if (!project) {
      setIssueCatalog(local);
      return undefined;
    }
    let active = true;
    readAll(account.origin, account.token, `/api/v1/projects/${project.id}/issues`)
      .then((rows) => {
        if (!active) {
          return;
        }
        const remote = (rows || [])
          .filter((row) => Number(row.id) > 0 && row.id !== issue.id)
          .map((row) => parentRecordFromRow(row, project.id));
        const catalog = remote.length ? remote : local;
        setIssueCatalog(catalog);
        const edit = parentEdit.current;
        if (!edit.issue || edit.query !== edit.committed) {
          return;
        }
        const found = catalog.find((item) => item.id === edit.issue.id);
        if (!found || !found.key) {
          return;
        }
        const label = issueLabel(found);
        setParentIssue({ ...found, raw: found.raw || edit.issue.raw || null });
        setParentQuery(label);
        setParentCommitted(label);
      })
      .catch(() => {
        if (active) {
          setIssueCatalog(local);
        }
      });
    return () => {
      active = false;
    };
  }, [account.origin, account.token, project && project.id, issue.id]);

  const people = [...(library.people || [])];
  if (issue.assignee_id && !people.some((person) => person.id === issue.assignee_id)) {
    people.push({
      id: issue.assignee_id,
      display_name: page && page.assignee ? page.assignee : "Assignee",
    });
  }

  function ancestorIds(selectedId) {
    const ids = [];
    let current = selectedId;
    const seen = new Set();
    while (current && !seen.has(current)) {
      seen.add(current);
      ids.push(current);
      const stored = Object.values((project && project.issues) || {}).find((item) => item.id === current);
      if (stored && stored.raw) {
        current = stored.raw.parent_id || null;
        continue;
      }
      const listed = issueCatalog.find((item) => item.id === current);
      current = listed ? listed.parentId || null : null;
    }
    return ids;
  }

  function chooseParent(option) {
    const chosen = issueCatalog.find((item) => item.id === option.id) || {
      id: option.id,
      key: "",
      title: "",
      type: option.type,
      projectId: option.projectId,
      parentId: null,
      raw: null,
    };
    setParentIssue(chosen);
    setParentQuery(option.label);
    setParentCommitted(option.label);
  }

  function chooseAssignee(option) {
    setAssigneeId(option.id == null ? "" : String(option.id));
    const shown = option.id == null ? "" : option.label;
    setAssigneeQuery(shown);
    setAssigneeCommitted(shown);
  }

  function chooseApprover(option) {
    setApproverId(option.id == null ? "" : String(option.id));
    const shown = option.id == null ? "" : option.label;
    setApproverQuery(shown);
    setApproverCommitted(shown);
  }

  async function save() {
    if (lookupDirty(assigneeCommitted, assigneeQuery)) {
      setError(LOOKUP_PERSON);
      return;
    }
    if (lookupDirty(approverCommitted, approverQuery)) {
      setError(LOOKUP_PERSON);
      return;
    }
    if (lookupDirty(parentCommitted, parentQuery)) {
      setError(LOOKUP_ISSUE);
      return;
    }
    const parent = parentIssue;
    const childTypes = project
      ? Object.values(project.issues)
          .filter((item) => item.raw && item.raw.parent_id === issue.id)
          .map((item) => item.raw.type)
      : [];
    const prepared = prepareUpdate({
      issue,
      title,
      projectId: issue.project_id,
      type,
      description,
      definitionOfDone,
      location,
      targetRelease,
      status,
      priority,
      impact,
      riskAssessment,
      assigneeId: assigneeId ? Number(assigneeId) : null,
      approverId: approverId ? Number(approverId) : null,
      parent: parent
        ? { id: parent.id, type: parent.type, projectId: issue.project_id }
        : null,
      ancestorIds: parent ? ancestorIds(parent.id) : [],
      childTypes,
      sprintId: sprintId ? Number(sprintId) : null,
      activeSprintId: project && project.sprint ? project.sprint.id : null,
      online: connected,
      estimate,
      remaining,
      spent,
      points,
      businessValue,
      plannedValue,
      earnedValue,
      actualCost,
      currency,
      start,
      due,
      labels,
    });
    if (prepared.error) {
      setError(prepared.error);
      return;
    }
    if (!Object.keys(prepared.changes).length) {
      onCancel();
      return;
    }
    const chosen = sprints.find((item) => String(item.id) === sprintId) || null;
    const failure = await onSave(prepared.changes, {
      online: connected,
      sprint: chosen,
      parent: parent
        ? (parent.raw
          ? { ...parent.raw, id: parent.id }
          : {
              id: parent.id,
              key: parent.key,
              title: parent.title,
              type: parent.type,
              project_id: issue.project_id,
              parent_id: parent.parentId || null,
            })
        : null,
    });
    if (failure) {
      setError(failure);
    }
  }

  const showUnscheduled = connected || !issue.sprint_id;

  return (
    <View>
      <Text style={styles.sectionHeading}>Edit {issue.key || "New"}</Text>
      <Text style={styles.label}>Type</Text>
      {TYPE_OPTIONS.map((item) => (
        <Choice key={item.id} selected={type === item.id} title={item.title} onPress={() => setType(item.id)} />
      ))}
      <Field label="Title" value={title} onChange={setTitle} />
      <Field label="Description" value={description} onChange={setDescription} multiline />
      <Field
        label="Definition of Done"
        value={definitionOfDone}
        onChange={setDefinitionOfDone}
        multiline
      />
      <Text style={styles.label}>Status</Text>
      {STATUS_OPTIONS.map((item) => (
        <Choice key={item.id} selected={status === item.id} title={item.title} onPress={() => setStatus(item.id)} />
      ))}
      <Text style={styles.label}>Priority</Text>
      {PRIORITY_OPTIONS.map((item) => (
        <Choice key={item.id} selected={priority === item.id} title={item.title} onPress={() => setPriority(item.id)} />
      ))}
      <Text style={styles.label}>Impact</Text>
      {IMPACT_OPTIONS.map((item) => (
        <Choice key={item.id || "none"} selected={impact === item.id} title={item.title} onPress={() => setImpact(item.id)} />
      ))}
      <Text style={styles.label}>Risk assessment</Text>
      {RISK_ASSESSMENT_OPTIONS.map((item) => (
        <Choice key={item.id || "none"} selected={riskAssessment === item.id} title={item.title} onPress={() => setRiskAssessment(item.id)} />
      ))}
      <LookupField
        label="Assignee"
        placeholder="Unassigned"
        query={assigneeQuery}
        options={suggestPeople(people, assigneeQuery)}
        onChangeText={(text) => {
          setAssigneeQuery(text);
          if (!text.trim()) {
            setAssigneeId("");
            setAssigneeCommitted("");
          }
        }}
        onPick={chooseAssignee}
      />
      <LookupField
        label="Approver"
        placeholder="None"
        query={approverQuery}
        options={suggestPeople(people, approverQuery, "None")}
        onChangeText={(text) => {
          setApproverQuery(text);
          if (!text.trim()) {
            setApproverId("");
            setApproverCommitted("");
          }
        }}
        onPick={chooseApprover}
      />
      <LookupField
        label="Parent"
        placeholder="No parent"
        query={parentQuery}
        options={suggestIssues(issueCatalog, parentQuery)}
        onChangeText={(text) => {
          setParentQuery(text);
          if (!text.trim()) {
            setParentIssue(null);
            setParentCommitted("");
          }
        }}
        onPick={chooseParent}
      />
      <Text style={styles.label}>Sprint</Text>
      {showUnscheduled ? (
        <Choice selected={sprintId === ""} title="Unscheduled" onPress={() => setSprintId("")} />
      ) : null}
      {sprints.map((sprint) => (
        <Choice
          key={sprint.id}
          selected={sprintId === String(sprint.id)}
          title={sprint.name}
          onPress={() => setSprintId(String(sprint.id))}
        />
      ))}
      <Field label="Labels" value={labels} onChange={setLabels} placeholder="hull, deck" />
      <Field label="Story points" value={points} onChange={setPoints} placeholder="5" keyboardType="number-pad" />
      <Field label="Business value" value={businessValue} onChange={setBusinessValue} placeholder="8" keyboardType="number-pad" />
      <DateTimeField label="Start" value={start} onChange={setStart} />
      <DateTimeField label="Due" value={due} onChange={setDue} />
      <Field
        label="Location"
        value={location}
        onChange={setLocation}
        placeholder="Where will this happen?"
      />
      <Field
        label="Target Release"
        value={targetRelease}
        onChange={setTargetRelease}
        placeholder="Which release is this for?"
      />
      <Field label="Estimate" value={estimate} onChange={setEstimate} placeholder="1h 30m" />
      <Field label="Remaining" value={remaining} onChange={setRemaining} placeholder="45m" />
      <Field label="Time spent" value={spent} onChange={setSpent} placeholder="30m" />
      <MoneyField label="Planned value (PV)" value={plannedValue} onChange={setPlannedValue} currency={currency} />
      <MoneyField label="Earned value (EV)" value={earnedValue} onChange={setEarnedValue} currency={currency} />
      <MoneyField label="Actual cost (AC)" value={actualCost} onChange={setActualCost} currency={currency} />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <PrimaryButton label="Save" onPress={save} disabled={false} />
    </View>
  );
}

function Choice({ title, selected, onPress }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.choice}>
      <Text style={styles.choiceText}>
        {selected ? "● " : "○ "}
        {title}
      </Text>
    </Pressable>
  );
}

function localToday() {
  const now = new Date();
  const pad = (part) => String(part).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function OptionRow({ label, options, value, onChange }) {
  return (
    <View>
      <Text style={styles.label}>{label}</Text>
      <View style={styles.toolbarActions}>
        {options.map(([id, title]) => (
          <TextButton
            key={id}
            label={value === id ? `● ${title}` : title}
            onPress={() => onChange(id)}
            disabled={false}
          />
        ))}
      </View>
    </View>
  );
}

function RecipeFields({
  account,
  library,
  projectId,
  draft,
  onChange,
  showIdentity,
  showType,
  showPeople,
  showScope,
  showItems,
  scope,
  onScope,
}) {
  const [issueCatalog, setIssueCatalog] = useState(() => savedIssueCatalog(library, projectId, null));
  const [assigneeQuery, setAssigneeQuery] = useState(draft.assignee || "");
  const [assigneeCommitted, setAssigneeCommitted] = useState(draft.assignee || "");
  const [parentQuery, setParentQuery] = useState(draft.parentKey || "");
  const [parentCommitted, setParentCommitted] = useState(draft.parentKey || "");
  const people = library && library.people ? library.people : [];

  useEffect(() => {
    const local = savedIssueCatalog(library, projectId, null);
    if (!account || !projectId) {
      setIssueCatalog(local);
      return undefined;
    }
    let active = true;
    readAll(account.origin, account.token, `/api/v1/projects/${projectId}/issues`)
      .then((rows) => {
        if (!active) {
          return;
        }
        const remote = (rows || [])
          .filter((row) => Number(row.id) > 0)
          .map((row) => parentRecordFromRow(row, projectId));
        setIssueCatalog(remote.length ? remote : local);
      })
      .catch(() => {
        if (active) {
          setIssueCatalog(local);
        }
      });
    return () => {
      active = false;
    };
  }, [account && account.origin, account && account.token, projectId, library]);

  const assigneeShown = assigneeQuery === assigneeCommitted ? (draft.assignee || assigneeQuery) : assigneeQuery;
  const parentShown = parentQuery === parentCommitted
    ? (parentLookupLabel(issueCatalog, draft.parentKey) || parentQuery)
    : parentQuery;
  function updateItem(index, patch) {
    onChange({
      items: (draft.items || []).map((item, itemIndex) => (
        itemIndex === index ? { ...item, ...patch } : item
      )),
    });
  }
  function removeItem(index) {
    const removed = (draft.items || [])[index];
    onChange({
      items: (draft.items || [])
        .filter((_, itemIndex) => itemIndex !== index)
        .map((item) => (
          removed && item.parentKey === removed.key
            ? { ...item, parentKey: removed.parentKey || "" }
            : item
        )),
    });
  }
  return (
    <View>
      {showScope ? (
        <OptionRow label="Apply to" options={SCOPES} value={scope} onChange={onScope} />
      ) : null}
      {showIdentity ? (
        <View>
          <Field label="Title" value={draft.title} onChange={(title) => onChange({ title })} />
          <Field label="Default description" value={draft.description} onChange={(description) => onChange({ description })} />
          {showType ? (
            <OptionRow
              label="Type"
              options={[["epic", "Epic"], ["story", "Story"], ["subtask", "Subtask"]]}
              value={draft.type}
              onChange={(type) => onChange({ type })}
            />
          ) : null}
          <OptionRow label="Priority" options={PRIORITIES} value={draft.priority} onChange={(priority) => onChange({ priority })} />
          <Field label="Labels" value={draft.labels} onChange={(labels) => onChange({ labels })} placeholder="hull, deck" />
        </View>
      ) : null}
      {showPeople ? (
        <View>
          <LookupField
            label="Assignee"
            placeholder="Unassigned"
            query={assigneeShown}
            options={suggestPeople(people, assigneeShown)}
            onChangeText={(text) => {
              setAssigneeQuery(text);
              if (!text.trim()) {
                setAssigneeCommitted("");
                onChange({ assignee: "", assigneeQuery: "", assigneeCommitted: "" });
                return;
              }
              onChange({ assignee: draft.assignee || "", assigneeQuery: text, assigneeCommitted });
            }}
            onPick={(option) => {
              const shown = option.id == null ? "" : option.label;
              setAssigneeQuery(shown);
              setAssigneeCommitted(shown);
              onChange({ assignee: shown, assigneeQuery: shown, assigneeCommitted: shown });
            }}
          />
          <LookupField
            label="Parent"
            placeholder="No parent"
            query={parentShown}
            options={suggestIssues(issueCatalog, parentShown)}
            onChangeText={(text) => {
              setParentQuery(text);
              if (!text.trim()) {
                setParentCommitted("");
                onChange({ parentKey: "", parentQuery: "", parentCommitted: "" });
                return;
              }
              onChange({ parentQuery: text, parentCommitted });
            }}
            onPick={(option) => {
              const chosen = issueCatalog.find((item) => item.id === option.id);
              setParentQuery(option.label);
              setParentCommitted(option.label);
              onChange({
                parentKey: chosen && chosen.key ? chosen.key : "",
                parentQuery: option.label,
                parentCommitted: option.label,
              });
            }}
          />
        </View>
      ) : null}
      {showItems ? (
        <View>
          <Text style={styles.sectionHeading}>Items under this issue</Text>
          <Text style={styles.message}>A story can hold subtasks. A subtask is as deep as a schedule goes. Saving here changes future occurrences. Issues that already exist stay as they are.</Text>
          {(draft.items || []).map((item, index) => {
            const choices = parentChoices(draft.items, item, draft.type || "story");
            const child = childTypeOf(item.type);
            return (
            <View key={item.key || String(index)}>
              <Field label="Item title" value={item.title} onChange={(title) => updateItem(index, { title })} />
              <OptionRow
                label="Item type"
                options={[["story", "Story"], ["subtask", "Subtask"]]}
                value={item.type}
                onChange={(type) => {
                  const next = { ...item, type };
                  const nextChoices = parentChoices(draft.items, next, draft.type || "story");
                  const still = nextChoices.some((choice) => choice.key === (item.parentKey || ""));
                  updateItem(index, still ? { type } : {
                    type,
                    parentKey: nextChoices[0] ? nextChoices[0].key : "",
                  });
                }}
              />
              <OptionRow
                label="Parent in the schedule"
                options={choices.map((choice) => [choice.key, choice.label])}
                value={item.parentKey || ""}
                onChange={(parentKey) => updateItem(index, { parentKey })}
              />
              <Field label="Item description" value={item.description} onChange={(description) => updateItem(index, { description })} />
              <OptionRow label="Item priority" options={PRIORITIES} value={item.priority} onChange={(priority) => updateItem(index, { priority })} />
              <Field label="Item labels" value={item.labels} onChange={(labels) => updateItem(index, { labels })} />
              <Field label="Item assignee" value={item.assignee} onChange={(assignee) => updateItem(index, { assignee, assigneeId: null })} placeholder="Unassigned" />
              <Field label="Start offset (days before)" value={item.startOffset} onChange={(startOffset) => updateItem(index, { startOffset })} />
              <Field label="Start time" value={item.startTime} onChange={(startTime) => updateItem(index, { startTime })} placeholder="09:00" />
              <Field label="Due offset (days after)" value={item.dueOffset} onChange={(dueOffset) => updateItem(index, { dueOffset })} />
              <Field label="Due time" value={item.dueTime} onChange={(dueTime) => updateItem(index, { dueTime })} placeholder="17:00" />
              <TextButton label="Remove item" onPress={() => removeItem(index)} disabled={false} />
              {child ? (
                <TextButton
                  label={`Add ${child}`}
                  onPress={() => onChange({
                    items: [...(draft.items || []), blankItem(item.key, child)],
                  })}
                  disabled={false}
                />
              ) : null}
            </View>
            );
          })}
          {childTypeOf(draft.type) ? (
            <TextButton
              label={`Add ${childTypeOf(draft.type)}`}
              onPress={() => onChange({
                items: [...(draft.items || []), blankItem("", childTypeOf(draft.type))],
              })}
              disabled={false}
            />
          ) : null}
        </View>
      ) : null}
      <OptionRow label="When to create the next copy" options={SPAWNS} value={draft.spawnMode} onChange={(spawnMode) => onChange({ spawnMode })} />
      <OptionRow label="Put copies in the sprint overlapping" options={BASES} value={draft.sprintBasis} onChange={(sprintBasis) => onChange({ sprintBasis })} />
      <Field label="Look-ahead" value={draft.lookAhead} onChange={(lookAhead) => onChange({ lookAhead })} />
      <Text style={styles.message}>Leave start or due blank and copies are created without that date.</Text>
      <Field label="Start offset (days before)" value={draft.startOffset} onChange={(startOffset) => onChange({ startOffset })} />
      <Field label="Start time" value={draft.startTime} onChange={(startTime) => onChange({ startTime })} placeholder="09:00" />
      <Field label="Due offset (days after)" value={draft.dueOffset} onChange={(dueOffset) => onChange({ dueOffset })} />
      <Field label="Due time" value={draft.dueTime} onChange={(dueTime) => onChange({ dueTime })} placeholder="17:00" />
      <OptionRow label="Repeat" options={FREQS} value={draft.freq} onChange={(freq) => onChange({ freq })} />
      <Field label="Every" value={draft.interval} onChange={(interval) => onChange({ interval })} />
      <Field label="Starts" value={draft.startsOn} onChange={(startsOn) => onChange({ startsOn })} placeholder="YYYY-MM-DD" />
      <Text style={styles.label}>Weekdays</Text>
      <View style={styles.toolbarActions}>
        {WEEKDAYS.map((name, index) => (
          <TextButton
            key={name}
            label={draft.weekdays.includes(index) ? `● ${name}` : name}
            onPress={() => onChange({
              weekdays: draft.weekdays.includes(index)
                ? draft.weekdays.filter((day) => day !== index)
                : [...draft.weekdays, index],
            })}
            disabled={false}
          />
        ))}
      </View>
      <Field label="Day of month" value={draft.monthDay} onChange={(monthDay) => onChange({ monthDay })} />
      <OptionRow
        label="Month"
        options={[["", "From start date"], ...MONTHS.map((name, index) => [String(index + 1), name])]}
        value={draft.month}
        onChange={(month) => onChange({ month })}
      />
      <Field label="Nth weekday (1–4 or -1 for last)" value={draft.nthWeek} onChange={(nthWeek) => onChange({ nthWeek })} />
      <OptionRow
        label="Ends"
        options={[["never", "Never"], ["on", "On a date"], ["count", "After a count"]]}
        value={draft.endMode}
        onChange={(endMode) => onChange({ endMode })}
      />
      {draft.endMode === "on" ? (
        <Field label="End date" value={draft.endsOn} onChange={(endsOn) => onChange({ endsOn })} placeholder="YYYY-MM-DD" />
      ) : null}
      {draft.endMode === "count" ? (
        <Field label="Occurrence count" value={draft.occurrenceCount} onChange={(occurrenceCount) => onChange({ occurrenceCount })} />
      ) : null}
    </View>
  );
}

function Schedules({
  account,
  library,
  view,
  projects,
  projectId,
  recipe,
  busy,
  error,
  notice,
  refreshing,
  onRefresh,
  onProject,
  onOpen,
  onCreate,
  onChange,
  onHome,
  onProjects,
  onBoard,
  onBacklog,
  onSprints,
  onCalendar,
  onFind,
  onSettings,
  onSignOut,
}) {
  const [formError, setFormError] = useState("");
  const showCreate = Boolean(view && view.canCreate && projectId);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      <View style={styles.toolbarActions}>
        {projects.map((project) => (
          <TextButton
            key={project.id}
            label={projectId === project.id ? `● ${project.key}` : project.key}
            onPress={() => onProject(project.id)}
            disabled={busy}
          />
        ))}
      </View>
      {view === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {notice ? <Text style={styles.message}>{notice}</Text> : null}
      {view && view.banner ? <Text style={styles.message}>{view.banner}</Text> : null}
      {view && view.empty ? <Text style={styles.message}>{view.empty}</Text> : null}
      {view
        ? view.rows.map((row) => (
            <Pressable key={row.id} accessibilityRole="button" onPress={() => onOpen(row.id)} style={styles.issue}>
              <Text style={styles.issueKey}>{row.title}</Text>
              <Text style={styles.issueTitle}>{row.summary}</Text>
              <Text style={styles.issueStatus}>{row.typeLabel} · {row.stateLabel}</Text>
              {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
              {row.error ? <Text style={styles.error}>{row.error}</Text> : null}
            </Pressable>
          ))
        : null}
      {showCreate ? (
        <View style={styles.project}>
          <Text style={styles.projectName}>New series</Text>
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          <RecipeFields
            account={account}
            library={library}
            projectId={projectId}
            draft={recipe}
            onChange={onChange}
            showIdentity
            showType
            showPeople
            showItems
          />
          <PrimaryButton
            label="Create series"
            disabled={busy}
            onPress={async () => {
              const failure = await onCreate();
              setFormError(failure || "");
            }}
          />
        </View>
      ) : null}
    </ScrollView>
  );
}

function SeriesScreen({
  account,
  library,
  projectId,
  series,
  recipe,
  mode,
  scope,
  busy,
  error,
  canAdd,
  canRemove,
  onChange,
  onScope,
  onSave,
  onPause,
  onDelete,
  onBack,
  onHome,
  onProjects,
  onBoard,
  onBacklog,
  onSprints,
  onCalendar,
  onFind,
  onSettings,
  onSignOut,
  reminders,
  reminderNote,
  onReminder,
}) {
  const [formError, setFormError] = useState("");
  const pending = mode === "pending";
  const ready = mode === "repeat" || pending || series;
  const title = mode === "repeat" ? "Make this repeating" : mode === "occurrence" ? "Edit series" : (series && series.title) || "Schedule";
  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>

      <Text style={styles.sectionHeading}>{title}</Text>
      {series ? (
        <Text style={styles.message}>{series.cadence_summary}. {series.state === "paused" ? "Paused" : "Active"}.</Text>
      ) : null}
      {pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
      {mode === "edit" && series ? (
        <View style={styles.toolbarActions}>
          <TextButton
            label={series.state === "active" ? "Pause" : "Resume"}
            onPress={onPause}
            disabled={busy}
          />
          <TextButton label="Delete" onPress={onDelete} disabled={busy} />
        </View>
      ) : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {formError ? <Text style={styles.error}>{formError}</Text> : null}
      {ready ? null : <ActivityIndicator color="#0068B0" />}
      {ready && recipe && !pending ? (
        <RecipeFields
          account={account}
          library={library}
          projectId={projectId}
          draft={recipe}
          onChange={onChange}
          onScope={onScope}
          scope={scope}
          showIdentity={mode !== "repeat"}
          showType={mode === "create" || mode === "edit"}
          showPeople={mode === "create" || mode === "edit"}
          showItems={mode === "create" || mode === "edit"}
          showScope={mode === "occurrence"}
        />
      ) : null}
      {mode === "occurrence" && recipe ? (
        <View>
          <Text style={styles.message}>This occurrence changes only this copy and does not come back. This and all future, and the entire series, change the recipe and open copies. Closed copies stay as they are.</Text>
          {canAdd ? (
            <View>
              <Field label="New item title" value={recipe.addTitle || ""} onChange={(addTitle) => onChange({ addTitle })} />
              <TextButton label="Add item under this issue" onPress={() => onSave("add")} disabled={busy} />
            </View>
          ) : null}
          {canRemove ? (
            <TextButton label="Remove this item" onPress={() => onSave("remove")} disabled={busy} />
          ) : null}
        </View>
      ) : null}
      {ready && !pending ? (
      <PrimaryButton
        label={mode === "repeat" ? "Make this repeating" : "Save recipe"}
        disabled={busy}
        onPress={async () => {
          const failure = await onSave();
          setFormError(failure || "");
        }}
      />
      ) : null}
      {series && series.id ? (
        <ReminderEditor
          busy={busy}
          canReset={resolveRule({ id: 0, series_id: series.id }, bag({ reminders })).source === "series"}
          conflict={reminderConflict(bag({ reminders }), "series", { seriesId: series.id })}
          hint="Each occurrence uses its own start and due. A missing date skips that reminder."
          note={reminderNote}
          onChoosePhone={() => {
            const conflict = reminderConflict(bag({ reminders }), "series", { seriesId: series.id });
            if (conflict) {
              onReminder({ type: "choose-phone", queueId: conflict.id });
            }
          }}
          onChooseServer={() => {
            const conflict = reminderConflict(bag({ reminders }), "series", { seriesId: series.id });
            if (conflict) {
              onReminder({ type: "choose-server", queueId: conflict.id });
            }
          }}
          onReset={() => onReminder({ type: "reset", scope: "series", ids: { seriesId: series.id } })}
          onSave={async (form) => {
            const built = bodyFromForm(form);
            if (built.error) {
              return built.error;
            }
            return onReminder({
              type: "save",
              scope: "series",
              ids: { seriesId: series.id },
              body: built.body,
            });
          }}
          rule={(resolveRule({ id: 0, series_id: series.id }, bag({ reminders })).rule)}
          source={resolveRule({ id: 0, series_id: series.id }, bag({ reminders })).source}
          title="Reminders"
        />
      ) : null}
    </ScrollView>
  );
}

function CalendarIssue({ issue, onPress }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.issue}>
      <Text style={[styles.issueKey, { color: issue.color }]}>{issue.key || "New"}</Text>
      <Text style={styles.issueTitle}>{issue.title}</Text>
      <Text style={styles.issueStatus}>{issue.statusLabel}</Text>
      {issue.time ? <Text style={styles.issueStatus}>{issue.time}</Text> : null}
      {issue.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
    </Pressable>
  );
}

function CalendarScreen({
  account,
  calendar,
  busy,
  error,
  filter,
  filterChoices,
  showProject,
  onFilter,
  refreshing,
  onRefresh,
  projectId,
  onView,
  onMode,
  onMove,
  onProject,
  onOpenIssue,
  onCreate,
  onHome,
  onProjects,
  onBoard,
  onBacklog,
  onSprints,
  onSchedules,
  onFind,
  onSettings,
  onSignOut,
}) {
  const selected = (current, value, label) => (current === value ? `● ${label}` : label);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      <View style={styles.toolbarActions}>
        <TextButton label={selected(calendar && calendar.view, "month", "Month")} onPress={() => onView("month")} disabled={busy} />
        <TextButton label={selected(calendar && calendar.view, "week", "Week")} onPress={() => onView("week")} disabled={busy} />
        <TextButton label={selected(calendar && calendar.view, "day", "Day")} onPress={() => onView("day")} disabled={busy} />
      </View>
      <View style={styles.toolbarActions}>
        <TextButton label={selected(calendar && calendar.mode, "start", "Start to due")} onPress={() => onMode("start")} disabled={busy} />
        <TextButton label={selected(calendar && calendar.mode, "completed", "Completed")} onPress={() => onMode("completed")} disabled={busy} />
        <TextButton label={selected(calendar && calendar.mode, "created", "Created")} onPress={() => onMode("created")} disabled={busy} />
      </View>
      <View style={styles.toolbarActions}>
        <TextButton label="Previous" onPress={() => onMove(-1)} disabled={busy} />
        <TextButton label="Today" onPress={() => onMove("today")} disabled={busy} />
        <TextButton label="Next" onPress={() => onMove(1)} disabled={busy} />
      </View>
      {calendar ? (
        <View style={styles.toolbarActions}>
          <TextButton label={projectId == null ? "● Mine" : "Mine"} onPress={() => onProject(null)} disabled={busy} />
          {calendar.projects.map((project) => (
            <TextButton
              key={project.id}
              label={projectId === project.id ? `● ${project.key}` : project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <FilterBar filter={filter} choices={filterChoices} showProject={showProject} onChange={onFilter} />
      <Text style={styles.projectName}>{calendar ? calendar.label : ""}</Text>
      {calendar === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {calendar && calendar.banner ? <Text style={styles.message}>{calendar.banner}</Text> : null}
      {calendar && calendar.empty ? <Text style={styles.message}>{calendar.empty}</Text> : null}
      {calendar && calendar.view === "month" ? (
        <View>
          <View style={styles.calendarWeek}>
            {calendar.weekdays.map((name) => (
              <Text key={name} style={styles.calendarWeekday}>{name}</Text>
            ))}
          </View>
          {calendar.weeks.map((week) => (
            <View key={week.days[0].date} style={styles.calendarWeek}>
              {week.days.map((day) => (
                <View
                  key={day.date}
                  style={[styles.calendarDay, !day.inMonth && styles.calendarMuted, day.isToday && styles.calendarToday]}
                >
                  <Text style={styles.calendarDate}>{day.number}</Text>
                  {day.issues.map((issue) => (
                    <Pressable key={issue.id} accessibilityRole="button" onPress={() => onOpenIssue(issue.id)}>
                      <Text numberOfLines={1} style={[styles.calendarChip, { color: issue.color }]}>{issue.key || "New"}</Text>
                      <Text numberOfLines={1} style={styles.calendarStatus}>{issue.statusLabel}</Text>
                    </Pressable>
                  ))}
                </View>
              ))}
            </View>
          ))}
        </View>
      ) : null}
      {calendar && calendar.view !== "month"
        ? calendar.days.map((day) => (
            <View key={day.date} style={styles.project}>
              {calendar.view === "week" ? <Text style={styles.projectName}>{day.heading}</Text> : null}
              {day.issues.length
                ? day.issues.map((issue) => (
                    <CalendarIssue key={issue.id} issue={issue} onPress={() => onOpenIssue(issue.id)} />
                  ))
                : null}
            </View>
          ))
        : null}
    </ScrollView>
  );
}

function ganttColumnWidth(view) {
  if (view === "year") {
    return 56;
  }
  if (view === "quarter") {
    return 48;
  }
  return 28;
}

function GanttTip({ direction, left, top }) {
  const base = {
    position: "absolute",
    width: 0,
    height: 0,
    borderStyle: "solid",
  };
  if (direction === "left") {
    return (
      <View
        style={{
          ...base,
          left,
          top: top - 4,
          borderTopWidth: 4,
          borderBottomWidth: 4,
          borderRightWidth: 8,
          borderTopColor: "transparent",
          borderBottomColor: "transparent",
          borderRightColor: "#0062AB",
        }}
      />
    );
  }
  if (direction === "down") {
    return (
      <View
        style={{
          ...base,
          left: left - 4,
          top,
          borderLeftWidth: 4,
          borderRightWidth: 4,
          borderTopWidth: 8,
          borderLeftColor: "transparent",
          borderRightColor: "transparent",
          borderTopColor: "#0062AB",
        }}
      />
    );
  }
  if (direction === "up") {
    return (
      <View
        style={{
          ...base,
          left: left - 4,
          top: top - 8,
          borderLeftWidth: 4,
          borderRightWidth: 4,
          borderBottomWidth: 8,
          borderLeftColor: "transparent",
          borderRightColor: "transparent",
          borderBottomColor: "#0062AB",
        }}
      />
    );
  }
  return (
    <View
      style={{
        ...base,
        left: left - 8,
        top: top - 4,
        borderTopWidth: 4,
        borderBottomWidth: 4,
        borderLeftWidth: 8,
        borderTopColor: "transparent",
        borderBottomColor: "transparent",
        borderLeftColor: "#0062AB",
      }}
    />
  );
}

function WbsBranch({ nodes, onOpen }) {
  return (
    <View style={styles.wbsRow}>
      {nodes.map((node) => (
        <View key={node.id} style={styles.wbsBranch}>
          <Pressable
            accessibilityRole="button"
            disabled={node.issueId == null}
            onPress={() => onOpen(node.issueId)}
            style={styles.wbsNode}
          >
            <Text style={styles.wbsCode}>{node.code}</Text>
            {node.key ? <Text style={styles.wbsKey}>{node.key}</Text> : null}
            {node.title ? <Text style={styles.wbsTitle}>{node.title}</Text> : null}
            {node.facts.map((fact) => (
              <Text key={fact.label} style={styles.wbsFact}>{fact.label} {fact.value}</Text>
            ))}
            {node.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
          </Pressable>
          {node.children.length ? <WbsBranch nodes={node.children} onOpen={onOpen} /> : null}
        </View>
      ))}
    </View>
  );
}

function LinkLine({ edge }) {
  const dx = edge.x2 - edge.x1;
  const dy = edge.y2 - edge.y1;
  const length = Math.max(Math.hypot(dx, dy), 1);
  const angle = Math.atan2(dy, dx) * (180 / Math.PI);
  const color = edge.kind === "parent" ? "#5C6B76" : "#0068B0";
  return (
    <View pointerEvents="none">
      <View
        style={{
          position: "absolute",
          left: (edge.x1 + edge.x2) / 2 - length / 2,
          top: (edge.y1 + edge.y2) / 2 - 1,
          width: length,
          height: edge.kind === "relates_to" ? 0 : 2,
          backgroundColor: edge.kind === "relates_to" ? "transparent" : color,
          borderTopWidth: edge.kind === "relates_to" ? 2 : 0,
          borderStyle: edge.kind === "relates_to" ? "dashed" : "solid",
          borderTopColor: color,
          transform: [{ rotate: `${angle}deg` }],
        }}
      />
      {edge.kind === "blocks" ? (
        <View
          style={{
            position: "absolute",
            left: edge.x2 - 4,
            top: edge.y2 - 4,
            width: 8,
            height: 8,
            borderRadius: 4,
            backgroundColor: color,
          }}
        />
      ) : null}
    </View>
  );
}

function LinksScreen({
  chart,
  busy,
  error,
  filter,
  filterChoices,
  showProject,
  onFilter,
  refreshing,
  onRefresh,
  projectId,
  onProject,
  onOpenIssue,
}) {
  const typeColor = { epic: "#0068B0", story: "#0F7A73", subtask: "#B86A00" };
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >
      {chart ? (
        <View style={styles.toolbarActions}>
          <TextButton label={projectId == null ? "● Mine" : "Mine"} onPress={() => onProject(null)} disabled={busy} />
          {chart.projects.map((project) => (
            <TextButton
              key={project.id}
              label={projectId === project.id ? `● ${project.key}` : project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <FilterBar filter={filter} choices={filterChoices} showProject={showProject} onChange={onFilter} />
      {chart ? <Text style={styles.message}>{chart.intro}</Text> : null}
      {chart === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {chart && chart.banner ? <Text style={styles.message}>{chart.banner}</Text> : null}
      {chart && chart.empty ? <Text style={styles.message}>{chart.empty}</Text> : null}
      {chart && chart.lonely ? <Text style={styles.message}>{chart.lonely}</Text> : null}
      {chart && chart.nodes.length ? (
        <ScrollView horizontal showsHorizontalScrollIndicator>
          <View style={{ width: chart.width, height: chart.height }}>
            {chart.edges.map((edge) => (
              <LinkLine key={`${edge.kind}-${edge.text}`} edge={edge} />
            ))}
            {chart.nodes.map((node) => (
              <Pressable
                accessibilityRole="button"
                key={node.id}
                onPress={() => onOpenIssue(node.id)}
                style={{
                  position: "absolute",
                  left: node.x,
                  top: node.y,
                  width: chart.nodeWidth,
                  height: chart.nodeHeight,
                  backgroundColor: "#FFFFFF",
                  borderColor: typeColor[node.type] || "#0068B0",
                  borderWidth: 1.5,
                  borderRadius: 6,
                  paddingHorizontal: 10,
                  paddingVertical: 8,
                }}
              >
                <Text style={styles.issueKey}>{node.key}</Text>
                <Text style={styles.issueTitle}>{node.shortTitle}</Text>
              </Pressable>
            ))}
          </View>
        </ScrollView>
      ) : null}
      {chart && chart.edges.length ? chart.edges.map((edge) => (
        <Text key={`line-${edge.kind}-${edge.text}`} style={styles.message}>{edge.text}</Text>
      )) : null}
    </ScrollView>
  );
}

function WbsScreen({
  chart,
  busy,
  error,
  filter,
  filterChoices,
  showProject,
  onFilter,
  onField,
  onBreakdown,
  onLayout,
  refreshing,
  onRefresh,
  projectId,
  onProject,
  onOpenIssue,
}) {
  const selected = (current, value, label) => (current === value ? `● ${label}` : label);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >
      {chart ? (
        <View style={styles.toolbarActions}>
          {chart.modes.map((mode) => (
            <TextButton
              key={mode.key}
              label={selected(chart.breakdown, mode.key, mode.label)}
              onPress={() => onBreakdown(mode.key)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <View style={styles.toolbarActions}>
        <TextButton label={selected(chart && chart.layout, "outline", "Outline")} onPress={() => onLayout("outline")} disabled={busy} />
        <TextButton label={selected(chart && chart.layout, "chart", "Chart")} onPress={() => onLayout("chart")} disabled={busy} />
      </View>
      {chart ? (
        <View style={styles.toolbarActions}>
          <TextButton label={projectId == null ? "● Mine" : "Mine"} onPress={() => onProject(null)} disabled={busy} />
          {chart.projects.map((project) => (
            <TextButton
              key={project.id}
              label={projectId === project.id ? `● ${project.key}` : project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <FilterBar filter={filter} choices={filterChoices} showProject={showProject} onChange={onFilter} />
      {chart ? (
        <View style={styles.toolbarActions}>
          {chart.fields.map((field) => (
            <TextButton
              key={field.key}
              label={field.on ? `● ${field.label}` : field.label}
              onPress={() => onField(field.key)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      {chart ? <Text style={styles.message}>{chart.intro}</Text> : null}
      {chart === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {chart && chart.banner ? <Text style={styles.message}>{chart.banner}</Text> : null}
      {chart && chart.empty ? <Text style={styles.message}>{chart.empty}</Text> : null}
      {chart && chart.layout === "outline" ? chart.rows.map((row) => (
        <Pressable
          accessibilityRole="button"
          disabled={row.issueId == null}
          key={row.id}
          onPress={() => onOpenIssue(row.issueId)}
          style={[styles.wbsLine, { marginLeft: Math.min(row.depth, 6) * 14 }]}
        >
          <Text style={styles.wbsCode}>{row.code}</Text>
          {row.key ? <Text style={styles.wbsKey}>{row.key}</Text> : null}
          {row.title ? <Text style={styles.wbsTitle}>{row.title}</Text> : null}
          {row.facts.map((fact) => (
            <Text key={fact.label} style={styles.wbsFact}>{fact.label} {fact.value}</Text>
          ))}
          {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
        </Pressable>
      )) : null}
      {chart && chart.layout === "chart" ? (
        <ScrollView horizontal showsHorizontalScrollIndicator>
          <WbsBranch nodes={chart.nodes} onOpen={onOpenIssue} />
        </ScrollView>
      ) : null}
    </ScrollView>
  );
}

function GanttScreen({
  chart,
  busy,
  error,
  filter,
  filterChoices,
  showProject,
  onFilter,
  refreshing,
  onRefresh,
  projectId,
  onView,
  onMove,
  onProject,
  onOpenIssue,
}) {
  const selected = (current, value, label) => (current === value ? `● ${label}` : label);
  const colW = ganttColumnWidth(chart && chart.view);
  const rowH = 48;
  const trackW = chart ? chart.columns.length * colW : 0;
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >
      <View style={styles.toolbarActions}>
        <TextButton label={selected(chart && chart.view, "month", "Month")} onPress={() => onView("month")} disabled={busy} />
        <TextButton label={selected(chart && chart.view, "quarter", "Quarter")} onPress={() => onView("quarter")} disabled={busy} />
        <TextButton label={selected(chart && chart.view, "year", "Year")} onPress={() => onView("year")} disabled={busy} />
      </View>
      <View style={styles.toolbarActions}>
        <TextButton label="Previous" onPress={() => onMove(-1)} disabled={busy} />
        <TextButton label="Today" onPress={() => onMove("today")} disabled={busy} />
        <TextButton label="Next" onPress={() => onMove(1)} disabled={busy} />
      </View>
      {chart ? (
        <View style={styles.toolbarActions}>
          <TextButton label={projectId == null ? "● Mine" : "Mine"} onPress={() => onProject(null)} disabled={busy} />
          {chart.projects.map((project) => (
            <TextButton
              key={project.id}
              label={projectId === project.id ? `● ${project.key}` : project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <FilterBar filter={filter} choices={filterChoices} showProject={showProject} onChange={onFilter} />
      <Text style={styles.projectName}>{chart ? chart.label : ""}</Text>
      {chart === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {chart && chart.banner ? <Text style={styles.message}>{chart.banner}</Text> : null}
      {chart && chart.empty ? <Text style={styles.message}>{chart.empty}</Text> : null}
      {chart && chart.legend ? <Text style={styles.ganttLegend}>{chart.legend}</Text> : null}
      {chart ? (
        <View style={styles.ganttChart}>
          <View style={styles.ganttLabels}>
            <View style={styles.ganttLabelHead} />
            {chart.rows.map((row) => (
              <Pressable
                accessibilityRole="button"
                key={row.id}
                onPress={() => onOpenIssue(row.id)}
                style={[styles.ganttLabel, { paddingLeft: 8 + Math.min(row.depth, 3) * 12 }]}
              >
                <Text numberOfLines={1} style={[styles.ganttKey, { color: row.color }]}>{row.key || "New"}</Text>
                <Text numberOfLines={1} style={styles.ganttTitle}>{row.title}</Text>
                <Text numberOfLines={1} style={styles.ganttStatus}>{row.statusLabel}</Text>
                {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
              </Pressable>
            ))}
          </View>
          <ScrollView horizontal showsHorizontalScrollIndicator>
            <View>
              <View style={[styles.ganttHead, { width: trackW }]}>
                {chart.columns.map((column, index) => (
                  <View
                    key={`${column.mark}-${index}`}
                    style={[styles.ganttHeadCell, { width: colW }, column.isToday && styles.calendarToday]}
                  >
                    <Text numberOfLines={1} style={styles.ganttHeadMark}>{column.mark}</Text>
                    {column.dow ? <Text style={styles.ganttHeadDow}>{column.dow}</Text> : null}
                  </View>
                ))}
              </View>
              <View style={{ width: trackW, height: chart.rows.length * rowH }}>
                {chart.rows.map((row) => (
                  <View key={row.id} style={[styles.ganttTrack, { width: trackW, height: rowH }]}>
                    {chart.todayColumn ? (
                      <View
                        style={[
                          styles.ganttToday,
                          { left: (chart.todayColumn - 1) * colW, width: colW, height: rowH },
                        ]}
                      />
                    ) : null}
                    <Pressable
                      accessibilityLabel={`${row.key} ${row.title}`}
                      accessibilityRole="button"
                      onPress={() => onOpenIssue(row.id)}
                      style={[
                        styles.ganttBar,
                        {
                          backgroundColor: row.color,
                          left: row.point
                            ? (row.column - 1) * colW + (colW - 16) / 2
                            : (row.column - 1) * colW + 2,
                          width: row.point ? 16 : Math.max(row.length * colW - 4, 8),
                          borderTopLeftRadius: row.point || row.continuesBefore ? (row.point ? 8 : 0) : 8,
                          borderBottomLeftRadius: row.point || row.continuesBefore ? (row.point ? 8 : 0) : 8,
                          borderTopRightRadius: row.point || row.continuesAfter ? (row.point ? 8 : 0) : 8,
                          borderBottomRightRadius: row.point || row.continuesAfter ? (row.point ? 8 : 0) : 8,
                        },
                      ]}
                    />
                  </View>
                ))}
                <View pointerEvents="none" style={styles.ganttLinks}>
                  {chart.links.map((link) => (
                    <View key={link.text}>
                      {link.segments.map((segment, index) => (
                        segment.axis === "x" ? (
                          <View
                            key={`${link.text}-x-${index}`}
                            style={[
                              styles.ganttSegmentX,
                              link.kind === "relates_to" && styles.ganttSegmentDashed,
                              {
                                left: segment.x * colW,
                                top: segment.y * rowH - 1,
                                width: Math.max(segment.length * colW, 2),
                              },
                            ]}
                          />
                        ) : (
                          <View
                            key={`${link.text}-y-${index}`}
                            style={[
                              styles.ganttSegmentY,
                              link.kind === "relates_to" && styles.ganttSegmentDashedY,
                              {
                                left: segment.x * colW - 1,
                                top: segment.y * rowH,
                                height: Math.max(segment.length * rowH, 2),
                              },
                            ]}
                          />
                        )
                      ))}
                      {link.tip ? (
                        <GanttTip
                          direction={link.tip}
                          left={link.tipX * colW}
                          top={link.tipY * rowH}
                        />
                      ) : null}
                    </View>
                  ))}
                </View>
              </View>
            </View>
          </ScrollView>
        </View>
      ) : null}
      {chart && chart.links.length ? (
        <View>
          {chart.links.map((link) => (
            <Text key={link.text} style={styles.ganttLinkText}>{link.text}</Text>
          ))}
        </View>
      ) : null}
    </ScrollView>
  );
}

function sortMark(sort, column) {
  if (!sort || sort.column !== column) {
    return "";
  }
  return sort.direction === "desc" ? " ↓" : " ↑";
}

function ChartView({ chart }) {
  if (!chart || !chart.labels || !chart.labels.length) {
    return <Text style={styles.message}>No rows.</Text>;
  }
  if (chart.kind === "sql_pie") {
    const slices = pieSlices(chart);
    return (
      <View style={styles.chartBlock}>
        <View style={styles.pieRow}>
          {Array.from({ length: 36 }, (_, index) => {
            const at = (index + 0.5) / 36;
            const slice = slices.find((item) => at >= item.start && at < item.start + item.portion) || slices[slices.length - 1];
            const angle = (index / 36) * 2 * Math.PI - Math.PI / 2;
            return (
              <View
                key={`pie-${index}`}
                style={[
                  styles.pieDot,
                  {
                    backgroundColor: slice ? slice.color : "#EBF0F3",
                    transform: [
                      { translateX: Math.cos(angle) * 52 },
                      { translateY: Math.sin(angle) * 52 },
                    ],
                  },
                ]}
              />
            );
          })}
        </View>
        {slices.map((slice) => (
          <Text key={slice.label + slice.color} style={styles.chartLegend}>
            {slice.label}: {slice.value}
          </Text>
        ))}
      </View>
    );
  }
  const peak = Math.max(1, ...chart.series.flatMap((series) => series.values));
  if (chart.kind === "sql_bar") {
    return (
      <View style={styles.chartBlock}>
        <View style={styles.barRow}>
          {chart.labels.map((label, group) => (
            <View key={`${label}-${group}`} style={styles.barGroup}>
              <View style={styles.barStack}>
                {chart.series.map((series, index) => (
                  <View
                    key={series.name}
                    style={[
                      styles.bar,
                      {
                        height: Math.max(2, (series.values[group] / peak) * 96),
                        backgroundColor: chart.colors[index % chart.colors.length],
                      },
                    ]}
                  />
                ))}
              </View>
              <Text style={styles.chartTick} numberOfLines={1}>{label}</Text>
            </View>
          ))}
        </View>
        {chart.series.map((series, index) => (
          <Text key={series.name} style={styles.chartLegend}>
            {series.name}
          </Text>
        ))}
      </View>
    );
  }
  return (
    <View style={styles.chartBlock}>
      {chart.series.map((series, seriesIndex) => (
        <View key={series.name} style={styles.lineBlock}>
          <Text style={styles.chartLegend}>{series.name}</Text>
          <View style={styles.lineRow}>
            {series.values.map((value, index) => (
              <View key={`${series.name}-${index}`} style={styles.linePoint}>
                <View
                  style={[
                    styles.lineDot,
                    {
                      marginBottom: (value / peak) * 72,
                      backgroundColor: chart.colors[seriesIndex % chart.colors.length],
                    },
                  ]}
                />
                <Text style={styles.chartTick} numberOfLines={1}>{chart.labels[index]}</Text>
              </View>
            ))}
          </View>
        </View>
      ))}
    </View>
  );
}

function blankWidgetForm(canAddSql, missing) {
  const first = missing && missing[0];
  return {
    id: null,
    inbox: !canAddSql,
    widget_type: canAddSql ? SQL_TABLE : first ? first.key : "",
    title: canAddSql ? "" : first ? first.title : "",
    sql: "",
    row_limit: "",
    refresh_seconds: "0",
  };
}

function Home({
  account,
  cards,
  inboxBanner,
  needsConnection,
  busy,
  error,
  refreshing,
  onRefresh,
  onOpenIssue,
  onStatus,
  onCreate,
  onProjects,
  onBoard,
  onBacklog,
  onSprints,
  onSchedules,
  onFind,
  onCalendar,
  onSettings,
  onSignOut,
  canAddSql,
  missing,
  form,
  onForm,
  onFold,
  onSort,
  onDelete,
  onSaveWidget,
  onRefreshWidget,
}) {
  const [openStatus, setOpenStatus] = useState(null);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      {cards === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {inboxBanner ? <Text style={styles.message}>{inboxBanner}</Text> : null}
      {cards ? (
        <View style={styles.toolbarActions}>
          <TextButton
            label="Add Widget"
            onPress={() => onForm(blankWidgetForm(canAddSql, missing))}
            disabled={busy || (!canAddSql && !(missing && missing.length))}
          />
        </View>
      ) : null}
      {form ? (
        <View style={styles.project}>
          <Text style={styles.projectName}>{form.id ? "Edit widget" : "Add Widget"}</Text>
          {!form.id ? (
            <View>
              <Text style={styles.label}>Type</Text>
              <View style={styles.toolbarActions}>
                {canAddSql ? CHART_CHOICES.map(([key, title]) => (
                  <TextButton
                    key={key}
                    label={form.widget_type === key ? `● ${title}` : title}
                    onPress={() => onForm({ ...form, inbox: false, widget_type: key, title: form.inbox ? "" : form.title })}
                    disabled={busy}
                  />
                )) : null}
                {(missing || []).map((item) => (
                  <TextButton
                    key={item.key}
                    label={form.widget_type === item.key ? `● ${item.title}` : item.title}
                    onPress={() => onForm({ ...form, inbox: true, widget_type: item.key, title: item.title, sql: "" })}
                    disabled={busy}
                  />
                ))}
              </View>
            </View>
          ) : null}
          <Field label="Title" value={form.title} onChange={(title) => onForm({ ...form, title })} />
          {!form.inbox ? (
            <View>
              <Field label="SQL" value={form.sql} onChange={(sql) => onForm({ ...form, sql })} multiline />
              <Field label="Row limit" value={String(form.row_limit || "")} onChange={(row_limit) => onForm({ ...form, row_limit })} keyboardType="number-pad" />
              <Field label="Auto-refresh seconds" value={String(form.refresh_seconds || "0")} onChange={(refresh_seconds) => onForm({ ...form, refresh_seconds })} keyboardType="number-pad" />
            </View>
          ) : null}
          <View style={styles.toolbarActions}>
            <TextButton label="Save" onPress={() => onSaveWidget(form)} disabled={busy} />
            <TextButton label="Cancel" onPress={() => onForm(null)} disabled={busy} />
          </View>
        </View>
      ) : null}
      {cards && !cards.length ? <Text style={styles.message}>{NO_WIDGETS}</Text> : null}
      {cards
        ? cards.map((card) => (
            <View key={card.widget.id || card.widget.widget_type} style={styles.project}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`${card.collapsed ? "Expand" : "Minimize"} ${card.widget.title}`}
                onPress={() => onFold(card)}
              >
                <Text style={styles.projectName}>
                  {card.collapsed ? "▸" : "▾"} {card.widget.title} {card.count}
                </Text>
              </Pressable>
              {card.collapsed ? null : (
                <View>
                  <View style={styles.toolbarActions}>
                    <TextButton
                      label="Edit"
                      onPress={() => onForm({
                        id: card.widget.id,
                        inbox: card.inbox,
                        widget_type: card.widget.widget_type,
                        title: card.widget.title,
                        sql: card.widget.sql || "",
                        row_limit: card.widget.row_limit == null ? "" : String(card.widget.row_limit),
                        refresh_seconds: String(card.widget.refresh_seconds || 0),
                      })}
                      disabled={busy || !card.widget.id}
                    />
                    <TextButton label="Refresh" onPress={() => onRefreshWidget(card)} disabled={busy} />
                    <TextButton label="Delete" onPress={() => onDelete(card)} disabled={busy} />
                  </View>
                  {card.needsConnection && card.inbox ? <Text style={styles.message}>{needsConnection}</Text> : null}
                  {card.error ? <Text style={styles.error}>{card.error}</Text> : null}
                  {card.chart ? null : (
                  <View style={styles.toolbarActions}>
                    {(card.inbox ? card.columns : (card.columns || []).map((column, index) => [index, column])).map((entry) => {
                      const column = card.inbox ? entry[0] : entry[0];
                      const label = card.inbox ? entry[1] : entry[1];
                      return (
                        <TextButton
                          key={String(column)}
                          label={`${label}${sortMark(card.sort, column)}`}
                          onPress={() => onSort(card, column)}
                          disabled={busy}
                        />
                      );
                    })}
                  </View>
                  )}
                  {card.chart && card.drawn ? <ChartView chart={card.drawn} /> : null}
                  {card.inbox
                    ? card.rows.map((row) => (
                        <View key={`${card.foldKey}-${row.id}`} style={styles.issue}>
                          <Pressable
                            accessibilityRole="button"
                            onPress={() => onOpenIssue(row.id)}
                          >
                            <Text style={styles.issueKey}>
                              {row.key || "New"}
                              {row.typeLabel ? ` · ${row.typeLabel}` : ""}
                              {row.priorityLabel ? ` · ${row.priorityLabel}` : ""}
                            </Text>
                            <Text style={styles.issueTitle}>{row.title}</Text>
                            <Text style={styles.issueStatus}>
                              {[row.projectKey, row.startOn, card.extra === "due" ? row.dueOn : "", card.extra === "sprint" ? row.sprintName : "", card.extra === "occurrence" ? row.occurrenceOn : "", card.extra === "completed" ? row.completedOn : ""]
                                .filter(Boolean)
                                .join(" · ")}
                            </Text>
                            {row.blockers ? (
                              <Text style={styles.issueStatus}>Blocked by {row.blockers}</Text>
                            ) : null}
                            {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
                          </Pressable>
                          <TextButton
                            label={row.statusLabel}
                            onPress={() => setOpenStatus(openStatus === `${card.foldKey}-${row.id}` ? null : `${card.foldKey}-${row.id}`)}
                            disabled={busy}
                          />
                          {openStatus === `${card.foldKey}-${row.id}`
                            ? STATUS_OPTIONS.map((option) => (
                                <Choice
                                  key={option.id}
                                  selected={row.status === option.id}
                                  title={option.title}
                                  onPress={() => {
                                    setOpenStatus(null);
                                    if (option.id !== row.status) {
                                      onStatus(row.id, option.id);
                                    }
                                  }}
                                />
                              ))
                            : null}
                        </View>
                      ))
                    : card.chart
                    ? null
                    : card.rows.map((row, rowIndex) => (
                        <View key={`${card.foldKey}-sql-${rowIndex}`} style={styles.issue}>
                          <Text style={styles.issueTitle}>
                            {(card.columns || []).map((column, index) => `${column}: ${row[index] == null ? "" : String(row[index])}`).join(" · ")}
                          </Text>
                        </View>
                      ))}
                  {card.inbox && !card.rows.length ? <Text style={styles.message}>No rows.</Text> : null}
                  {!card.inbox && !card.error && !card.rows.length ? <Text style={styles.message}>No rows.</Text> : null}
                  {card.omitted ? <Text style={styles.message}>Some rows are hidden.</Text> : null}
                  {card.truncated ? <Text style={styles.message}>The listing was cut to the row limit.</Text> : null}
                </View>
              )}
            </View>
          ))
        : null}
    </ScrollView>
  );
}

function FindScreen({
  account,
  result,
  busy,
  error,
  onSearch,
  onOpen,
  onHome,
  onProjects,
  onBoard,
  onBacklog,
  onSprints,
  onSchedules,
  onCalendar,
  onCreate,
  onSettings,
  onSignOut,
}) {
  const [query, setQuery] = useState("");
  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>

      <TextInput
        style={styles.input}
        value={query}
        onChangeText={setQuery}
        placeholder="Issue key or words"
        autoCapitalize="none"
        autoCorrect={false}
        onSubmitEditing={() => onSearch(query)}
      />
      <PrimaryButton label="Search" disabled={busy} onPress={() => onSearch(query)} />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {result && result.prompt ? <Text style={styles.message}>{result.prompt}</Text> : null}
      {result && result.banner ? <Text style={styles.message}>{result.banner}</Text> : null}
      {result
        ? result.sections.filter((section) => !section.needsConnection || section.rows.length).map((section) => (
            <View key={section.key} style={styles.project}>
              <Text style={styles.projectName}>{section.label}</Text>
              {section.empty ? <Text style={styles.message}>{section.empty}</Text> : null}
              {section.rows.map((row, index) => (
                <Pressable
                  key={`${section.key}-${row.id || index}`}
                  accessibilityRole={row.target === "user" ? "text" : "button"}
                  onPress={row.target === "user" ? undefined : () => onOpen(row)}
                  style={styles.issue}
                >
                  <Text style={styles.issueKey}>{row.title}</Text>
                  {row.detail ? <Text style={styles.issueTitle}>{row.detail}</Text> : null}
                  {row.meta ? <Text style={styles.issueStatus}>{row.meta}</Text> : null}
                  {row.snippet ? <Text style={styles.issueStatus}>{row.snippet}</Text> : null}
                </Pressable>
              ))}
              {section.more ? <Text style={styles.message}>{section.more}</Text> : null}
            </View>
          ))
        : null}
    </ScrollView>
  );
}

function Sprints({
  account,
  planning,
  busy,
  error,
  refreshing,
  onRefresh,
  onOpenSprint,
  onPlan,
  onProject,
  onCreate,
  onHome,
  onProjects,
  onBoard,
  onBacklog,
  onFind,
  onCalendar,
  onSettings,
  onSignOut,
}) {
  const [name, setName] = useState("");
  const [goal, setGoal] = useState("");
  const [startsOn, setStartsOn] = useState("");
  const [endsOn, setEndsOn] = useState("");
  const [formError, setFormError] = useState("");
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      <Text style={styles.sectionHeading}>{planning ? planning.title : "Sprints"}</Text>
      {planning ? (
        <View style={styles.toolbarActions}>
          {planning.projects.map((project) => (
            <TextButton key={project.id} label={project.key} onPress={() => onProject(project.id)} disabled={busy} />
          ))}
        </View>
      ) : null}
      {planning === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {planning && planning.banner ? <Text style={styles.message}>{planning.banner}</Text> : null}
      {planning
        ? planning.sections.map((section) => (
            <View key={section.key} style={styles.project}>
              <Text style={styles.projectName}>{section.label}</Text>
              {section.needsConnection ? <Text style={styles.message}>{NEEDS_CONNECTION}</Text> : null}
              {section.empty ? <Text style={styles.message}>{section.empty}</Text> : null}
              {section.sprints.map((sprint) => (
                <Pressable key={sprint.id} accessibilityRole="button" onPress={() => onOpenSprint(sprint.id)} style={styles.issue}>
                  <Text style={styles.issueKey}>{sprint.name}</Text>
                  {sprint.goal ? <Text style={styles.issueTitle}>{sprint.goal}</Text> : null}
                  {sprint.starts || sprint.ends ? (
                    <Text style={styles.issueStatus}>
                      {sprint.starts || "No start"} · {sprint.ends || "No end"}
                    </Text>
                  ) : null}
                </Pressable>
              ))}
            </View>
          ))
        : null}
      {planning && planning.canPlan ? (
        <View style={styles.project}>
          <Text style={styles.projectName}>Plan a sprint</Text>
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          <Text style={styles.label}>Name</Text>
          <TextInput style={styles.input} value={name} onChangeText={setName} maxLength={200} />
          <Text style={styles.label}>Goal</Text>
          <TextInput style={styles.input} value={goal} onChangeText={setGoal} />
          <Text style={styles.label}>Starts</Text>
          <TextInput style={styles.input} value={startsOn} onChangeText={setStartsOn} placeholder="YYYY-MM-DD" />
          <Text style={styles.label}>Ends</Text>
          <TextInput style={styles.input} value={endsOn} onChangeText={setEndsOn} placeholder="YYYY-MM-DD" />
          <PrimaryButton
            label="Create sprint"
            disabled={busy}
            onPress={async () => {
              const failure = await onPlan({ name, goal, startsOn, endsOn });
              setFormError(failure || "");
              if (!failure) {
                setName("");
                setGoal("");
                setStartsOn("");
                setEndsOn("");
              }
            }}
          />
        </View>
      ) : null}
    </ScrollView>
  );
}

function SprintScreen({
  account,
  detail,
  busy,
  error,
  filter,
  filterChoices,
  onFilter,
  notice,
  refreshing,
  onRefresh,
  onBack,
  onOpenIssue,
  onStart,
  onComplete,
  onSave,
}) {
  const [name, setName] = useState(detail ? detail.name : "");
  const [goal, setGoal] = useState(detail ? detail.goal : "");
  const [startsOn, setStartsOn] = useState(detail ? detail.starts : "");
  const [endsOn, setEndsOn] = useState(detail ? detail.ends : "");
  const [formError, setFormError] = useState("");
  useEffect(() => {
    setName(detail ? detail.name : "");
    setGoal(detail ? detail.goal : "");
    setStartsOn(detail ? detail.starts : "");
    setEndsOn(detail ? detail.ends : "");
    setFormError("");
  }, [detail && detail.id, detail && detail.name, detail && detail.goal, detail && detail.starts, detail && detail.ends]);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      {detail === null && refreshing ? <ActivityIndicator color="#0068B0" /> : null}
      {detail === null && !refreshing ? <Text style={styles.message}>{NEEDS_CONNECTION}</Text> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {notice ? <Text style={styles.message}>{notice}</Text> : null}
      {detail ? (
        <View>
          <Text style={styles.message}>
            {detail.stateLabel}
            {detail.goal ? ` — ${detail.goal}` : ""}
          </Text>
          {detail.starts || detail.ends ? (
            <Text style={styles.message}>
              Starts {detail.starts || "none"} · Ends {detail.ends || "none"}
            </Text>
          ) : null}
          {detail.canStart ? <PrimaryButton label="Start sprint" onPress={onStart} disabled={busy} /> : null}
          {detail.canComplete ? <PrimaryButton label="Complete sprint" onPress={onComplete} disabled={busy} /> : null}
          <FilterBar filter={filter} choices={filterChoices} showProject={false} onChange={onFilter} />
          {detail.empty ? <Text style={styles.message}>{detail.empty}</Text> : null}
          {detail.rows.map((row) => (
            <Pressable key={row.id} accessibilityRole="button" onPress={() => onOpenIssue(row.id)} style={styles.issue}>
              <Text style={styles.issueKey}>{row.key || "New"}</Text>
              <Text style={styles.issueTitle}>{row.title}</Text>
              <Text style={styles.issueStatus}>
                {row.typeLabel} · {row.priority} · {row.assignee}
              </Text>
              <StatusChip label={row.statusLabel} status={row.status} />
              {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
            </Pressable>
          ))}
          {detail.editable ? (
            <View style={styles.project}>
              <Text style={styles.projectName}>Sprint settings</Text>
              {formError ? <Text style={styles.error}>{formError}</Text> : null}
              <Text style={styles.label}>Name</Text>
              <TextInput style={styles.input} value={name} onChangeText={setName} maxLength={200} />
              <Text style={styles.label}>Goal</Text>
              <TextInput style={styles.input} value={goal} onChangeText={setGoal} />
              <Text style={styles.label}>Starts</Text>
              <TextInput style={styles.input} value={startsOn} onChangeText={setStartsOn} placeholder="YYYY-MM-DD" />
              <Text style={styles.label}>Ends</Text>
              <TextInput style={styles.input} value={endsOn} onChangeText={setEndsOn} placeholder="YYYY-MM-DD" />
              <PrimaryButton
                label="Save"
                disabled={busy}
                onPress={async () => {
                  const failure = await onSave({ name, goal, startsOn, endsOn });
                  setFormError(failure || "");
                }}
              />
            </View>
          ) : null}
        </View>
      ) : null}
    </ScrollView>
  );
}

function Backlog({
  account,
  backlog,
  busy,
  error,
  refreshing,
  onRefresh,
  onOpenIssue,
  onSchedule,
  onProject,
  onCreate,
  onHome,
  onProjects,
  onBoard,
  onSprints,
  onSchedules,
  onFind,
  onCalendar,
  onSettings,
  onSignOut,
}) {
  const [openSchedule, setOpenSchedule] = useState(null);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      <Text style={styles.sectionHeading}>{backlog ? backlog.title : "Backlog"}</Text>
      {backlog ? (
        <View style={styles.toolbarActions}>
          {backlog.projects.map((project) => (
            <TextButton
              key={project.id}
              label={project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      {backlog === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {backlog && backlog.banner ? <Text style={styles.message}>{backlog.banner}</Text> : null}
      {backlog && backlog.empty ? <Text style={styles.message}>{backlog.empty}</Text> : null}
      {backlog && backlog.noSprint ? <Text style={styles.message}>{backlog.noSprint}</Text> : null}
      {backlog
        ? backlog.rows.map((row) => (
            <View key={row.id} style={styles.issue}>
              <Pressable accessibilityRole="button" onPress={() => onOpenIssue(row.id)}>
                <Text style={styles.issueKey}>{row.key || "New"}</Text>
                <Text style={styles.issueTitle}>{row.title}</Text>
                <Text style={styles.issueStatus}>
                  {row.typeLabel} · {row.priority} · {row.statusLabel} · {row.assignee}
                </Text>
                {row.start ? <Text style={styles.issueStatus}>Start {row.start}</Text> : null}
                {row.due ? <Text style={styles.issueStatus}>Due {row.due}</Text> : null}
                {row.blockers ? (
                  <Text style={styles.issueStatus}>
                    {row.blockers} blocker{row.blockers === 1 ? "" : "s"}
                  </Text>
                ) : null}
                {row.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
              </Pressable>
              {backlog.sprints.length ? (
                <TextButton
                  label="Schedule"
                  onPress={() => setOpenSchedule(openSchedule === row.id ? null : row.id)}
                  disabled={busy}
                />
              ) : null}
              {openSchedule === row.id
                ? backlog.sprints.map((sprint) => (
                    <Choice
                      key={sprint.id}
                      selected={false}
                      title={sprint.label}
                      onPress={() => {
                        setOpenSchedule(null);
                        onSchedule(row.id, sprint);
                      }}
                    />
                  ))
                : null}
            </View>
          ))
        : null}
    </ScrollView>
  );
}

function FilterBar({ filter, choices, showProject, onChange }) {
  const [open, setOpen] = useState("");
  if (!filter) {
    return null;
  }
  const menus = filterMenus(filter, choices || {}, showProject);
  const current = menus.find((menu) => menu.id === open);
  return (
    <View>
      <View style={styles.toolbarActions}>
        {menus.map((menu) => (
          <TextButton
            key={menu.id}
            label={open === menu.id ? `● ${menu.title}: ${menu.summary}` : `${menu.title}: ${menu.summary}`}
            onPress={() => setOpen(open === menu.id ? "" : menu.id)}
            disabled={false}
          />
        ))}
      </View>
      <Text style={styles.label}>Start from</Text>
      <TextInput
        style={styles.input}
        value={filter.startFrom || ""}
        onChangeText={(startFrom) => onChange({ ...filter, startFrom })}
        placeholder="YYYY-MM-DD"
        autoCapitalize="none"
      />
      <Text style={styles.label}>Start to</Text>
      <TextInput
        style={styles.input}
        value={filter.startTo || ""}
        onChangeText={(startTo) => onChange({ ...filter, startTo })}
        placeholder="YYYY-MM-DD"
        autoCapitalize="none"
      />
      <Text style={styles.label}>Due from</Text>
      <TextInput
        style={styles.input}
        value={filter.dueFrom || ""}
        onChangeText={(dueFrom) => onChange({ ...filter, dueFrom })}
        placeholder="YYYY-MM-DD"
        autoCapitalize="none"
      />
      <Text style={styles.label}>Due to</Text>
      <TextInput
        style={styles.input}
        value={filter.dueTo || ""}
        onChangeText={(dueTo) => onChange({ ...filter, dueTo })}
        placeholder="YYYY-MM-DD"
        autoCapitalize="none"
      />
      <View style={styles.toolbarActions}>
        <TextButton
          label="Reset all"
          onPress={() => {
            onChange(blankFilter());
            setOpen("");
          }}
          disabled={false}
        />
      </View>
      {current ? (
        <View style={styles.toolbarActions}>
          {current.options.map(([value, label]) => (
            <TextButton
              key={value}
              label={(filter[current.id] || []).includes(value) ? `● ${label}` : label}
              onPress={() => onChange(toggleChoice(filter, current.id, value))}
              disabled={false}
            />
          ))}
        </View>
      ) : null}
    </View>
  );
}

function Board({
  account,
  board,
  busy,
  error,
  filter,
  filterChoices,
  showProject,
  onFilter,
  refreshing,
  onRefresh,
  onOpenIssue,
  onStatus,
  onProject,
  onCreate,
  onHome,
  onProjects,
  onBacklog,
  onSprints,
  onSchedules,
  onFind,
  onCalendar,
  onSettings,
  onSignOut,
}) {
  const [openMove, setOpenMove] = useState(null);
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />}
      style={styles.work}
    >

      {board ? (
        <View style={styles.toolbarActions}>
          <TextButton label="All" onPress={() => onProject(null)} disabled={busy} />
          {board.projects.map((project) => (
            <TextButton
              key={project.id}
              label={project.key}
              onPress={() => onProject(project.id)}
              disabled={busy}
            />
          ))}
        </View>
      ) : null}
      <FilterBar filter={filter} choices={filterChoices} showProject={showProject} onChange={onFilter} />
      {board === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {board && board.banner ? <Text style={styles.message}>{board.banner}</Text> : null}
      {board && board.empty ? <Text style={styles.message}>{board.empty}</Text> : null}
      {board ? (
        <ScrollView horizontal nestedScrollEnabled showsHorizontalScrollIndicator style={styles.boardRow}>
          {board.columns.map((column) => (
            <View key={column.status} style={styles.boardColumn}>
              <Text style={styles.projectName}>
                {column.label} {column.cards.length}
              </Text>
              {column.cards.map((card) => (
                <View
                  key={card.id}
                  style={[styles.issue, card.depth ? { marginLeft: card.depth * 14 } : null]}
                >
                  <Pressable accessibilityRole="button" onPress={() => onOpenIssue(card.id)}>
                    <Text style={styles.issueKey}>{card.key || "New"}</Text>
                    <Text style={styles.issueTitle}>{card.title}</Text>
                    <Text style={styles.issueStatus}>
                      {card.typeLabel} · {card.priority} · {card.assignee}
                    </Text>
                    {card.parentKey ? (
                      <Text style={styles.issueStatus}>Parent {card.parentKey}</Text>
                    ) : null}
                    {card.sprintName ? <Text style={styles.issueStatus}>{card.sprintName}</Text> : null}
                    {card.blockers ? (
                      <Text style={styles.issueStatus}>
                        {card.blockers} blocker{card.blockers === 1 ? "" : "s"}
                      </Text>
                    ) : null}
                    {card.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
                  </Pressable>
                  <TextButton
                    label="Move"
                    onPress={() => setOpenMove(openMove === card.id ? null : card.id)}
                    disabled={busy}
                  />
                  {openMove === card.id
                    ? STATUS_OPTIONS.map((option) => (
                        <Choice
                          key={option.id}
                          selected={card.status === option.id}
                          title={option.title}
                          onPress={() => {
                            setOpenMove(null);
                            if (option.id !== card.status) {
                              onStatus(card.id, option.id);
                            }
                          }}
                        />
                      ))
                    : null}
                </View>
              ))}
            </View>
          ))}
        </ScrollView>
      ) : null}
    </ScrollView>
  );
}

function ProjectHome({
  project,
  link,
  busy,
  error,
  refreshing,
  onSave,
  onBoard,
  onBacklog,
  onSprints,
  onNotes,
  onSchedules,
  onSettings,
  onRefresh,
}) {
  const incomingId = project ? project.id : null;
  const incomingReadme = project ? project.readme || "" : "";
  const [seenId, setSeenId] = useState(incomingId);
  const [seenReadme, setSeenReadme] = useState(incomingReadme);
  const [readme, setReadme] = useState(incomingReadme);
  const [editing, setEditing] = useState(false);
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  if (project && (incomingId !== seenId || incomingReadme !== seenReadme)) {
    setSeenId(incomingId);
    setSeenReadme(incomingReadme);
    setReadme(incomingReadme);
    setEditing(false);
    setFormError("");
  }

  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />
      }
      style={styles.work}
    >
      {link === "loading" || (refreshing && !project) ? <ActivityIndicator color="#0068B0" /> : null}
      {link === "offline" ? <Text style={styles.message}>{PROJECT_OFFLINE}</Text> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {project ? (
        <View>
          <Text style={styles.projectCardName}>{project.name}</Text>
          <Text style={styles.projectCardMeta}>{project.key}</Text>
          <View style={styles.homeActions}>
            <TextButton label="Board" onPress={onBoard} disabled={busy} />
            <TextButton label="Backlog" onPress={onBacklog} disabled={busy} />
            <TextButton label="Sprints" onPress={onSprints} disabled={busy} />
            <TextButton label="Schedules" onPress={onSchedules} disabled={busy} />
            <TextButton label="Notes" onPress={onNotes} disabled={busy} />
            <TextButton label="Project settings" onPress={onSettings} disabled={busy} />
          </View>
          <Text style={styles.sectionHeading}>README</Text>
          {editing ? (
            <View>
              <Field
                label="README"
                value={readme}
                onChange={setReadme}
                multiline
                placeholder="Write a README…"
              />
              <Text style={styles.message}>Markdown is supported.</Text>
              {formError ? <Text style={styles.error}>{formError}</Text> : null}
              <PrimaryButton
                label="Save"
                disabled={busy}
                onPress={async () => {
                  setNotice("");
                  const failure = await onSave(readme);
                  setFormError(failure || "");
                  if (!failure) {
                    setEditing(false);
                    setNotice("Saved.");
                  }
                }}
              />
              <TextButton
                label="Cancel"
                disabled={busy}
                onPress={() => {
                  setReadme(project.readme || "");
                  setEditing(false);
                  setFormError("");
                }}
              />
            </View>
          ) : (
            <View>
              <Markdown blocks={parseMarkdown(project.readme)} empty="No README yet." />
              {notice ? <Text style={[styles.message, styles.ok]}>{notice}</Text> : null}
              <TextButton label="Edit README" onPress={() => setEditing(true)} disabled={busy} />
            </View>
          )}
        </View>
      ) : null}
    </ScrollView>
  );
}

function ProjectNotes({
  project,
  tree,
  pageId,
  comments,
  link,
  busy,
  error,
  refreshing,
  onOpenPage,
  onAddSection,
  onAddPage,
  onSavePage,
  onDeletePage,
  onDeleteSection,
  onAddComment,
  onDeleteComment,
  onRefresh,
}) {
  const chosen = selectedPage(tree, pageId);
  const incomingId = chosen ? chosen.page.id : null;
  const incomingTitle = chosen ? chosen.page.title : "";
  const incomingBody = chosen ? chosen.page.body || "" : "";
  const [seenId, setSeenId] = useState(incomingId);
  const [seenTitle, setSeenTitle] = useState(incomingTitle);
  const [seenBody, setSeenBody] = useState(incomingBody);
  const [title, setTitle] = useState(incomingTitle);
  const [body, setBody] = useState(incomingBody);
  const [sectionTitle, setSectionTitle] = useState("");
  const [pageTitles, setPageTitles] = useState({});
  const [commentBody, setCommentBody] = useState("");
  const [foldedSections, setFoldedSections] = useState({});
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  if (
    incomingId !== seenId ||
    incomingTitle !== seenTitle ||
    incomingBody !== seenBody
  ) {
    setSeenId(incomingId);
    setSeenTitle(incomingTitle);
    setSeenBody(incomingBody);
    setTitle(incomingTitle);
    setBody(incomingBody);
    setFormError("");
    if (incomingId !== seenId) {
      setCommentBody("");
    }
  }

  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0068B0" />
      }
      style={styles.work}
    >
      {link === "loading" || (refreshing && !tree) ? <ActivityIndicator color="#0068B0" /> : null}
      {link === "offline" ? <Text style={styles.message}>{PROJECT_OFFLINE}</Text> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {project ? <Text style={styles.projectCardMeta}>{project.key}</Text> : null}
      {tree && !(tree.sections || []).length ? (
        <Text style={styles.message}>No notes yet.</Text>
      ) : null}
      {tree
        ? (tree.sections || []).map((section) => {
            const folded = Boolean(foldedSections[section.id]);
            return (
            <View key={section.id}>
              <Text style={styles.sectionHeading}>{section.title}</Text>
              <TextButton
                label={folded ? "Show section" : "Hide section"}
                accessibilityLabel={
                  folded ? `Show ${section.title}` : `Hide ${section.title}`
                }
                disabled={busy}
                onPress={() =>
                  setFoldedSections((current) => ({
                    ...current,
                    [section.id]: !current[section.id],
                  }))
                }
              />
              {folded ? null : (
                <>
              {(section.pages || []).map((page) => (
                <TextButton
                  key={page.id}
                  label={page.title}
                  disabled={busy}
                  onPress={() => onOpenPage(page.id)}
                />
              ))}
              <Field
                label={`New page in ${section.title}`}
                value={pageTitles[section.id] || ""}
                onChange={(value) =>
                  setPageTitles({ ...pageTitles, [section.id]: value })
                }
                placeholder="Page title"
              />
              <TextButton
                label="Add page"
                disabled={busy}
                onPress={async () => {
                  setNotice("");
                  const failure = await onAddPage(
                    section.id,
                    pageTitles[section.id] || "",
                  );
                  setFormError(failure || "");
                  if (!failure) {
                    setPageTitles({ ...pageTitles, [section.id]: "" });
                    setNotice("Page added.");
                  }
                }}
              />
              <TextButton
                label="Delete section"
                disabled={busy}
                onPress={async () => {
                  setNotice("");
                  const failure = await onDeleteSection(section.id);
                  setFormError(failure || "");
                  if (!failure) {
                    setNotice("Section deleted.");
                  }
                }}
              />
                </>
              )}
            </View>
            );
          })
        : null}
      <Field
        label="New section"
        value={sectionTitle}
        onChange={setSectionTitle}
        placeholder="Section title"
      />
      <TextButton
        label="Add section"
        disabled={busy}
        onPress={async () => {
          setNotice("");
          const failure = await onAddSection(sectionTitle);
          setFormError(failure || "");
          if (!failure) {
            setSectionTitle("");
            setNotice("Section added.");
          }
        }}
      />
      {chosen ? (
        <View>
          <Text style={styles.sectionHeading}>{chosen.section.title}</Text>
          <Field label="Title" value={title} onChange={setTitle} />
          <Field
            label="Page"
            value={body}
            onChange={setBody}
            multiline
            placeholder="Write a page…"
          />
          <Text style={styles.message}>Markdown is supported.</Text>
          <Markdown blocks={parseMarkdown(body)} empty="This page is empty." />
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          {notice ? <Text style={[styles.message, styles.ok]}>{notice}</Text> : null}
          <PrimaryButton
            label="Save"
            disabled={busy}
            onPress={async () => {
              setNotice("");
              const failure = await onSavePage(chosen.page.id, title, body);
              setFormError(failure || "");
              if (!failure) {
                setNotice("Saved.");
              }
            }}
          />
          <TextButton
            label="Delete page"
            disabled={busy}
            onPress={async () => {
              setNotice("");
              const failure = await onDeletePage(chosen.page.id);
              setFormError(failure || "");
              if (!failure) {
                setNotice("Page deleted.");
              }
            }}
          />
          <Text style={styles.sectionHeading}>Comments</Text>
          {(comments || []).length ? (
            (comments || []).map((comment) => (
              <View key={comment.id}>
                <Text style={styles.projectCardMeta}>
                  {comment.author_name || "Someone"}
                </Text>
                <Text style={styles.message}>{comment.body}</Text>
                <TextButton
                  label="Remove"
                  disabled={busy}
                  onPress={async () => {
                    setNotice("");
                    const failure = await onDeleteComment(chosen.page.id, comment.id);
                    setFormError(failure || "");
                    if (!failure) {
                      setNotice("Comment removed.");
                    }
                  }}
                />
              </View>
            ))
          ) : (
            <Text style={styles.message}>No comments yet.</Text>
          )}
          <Field
            label="Comment"
            value={commentBody}
            onChange={setCommentBody}
            multiline
            placeholder="Add a comment…"
          />
          <PrimaryButton
            label="Add comment"
            disabled={busy}
            onPress={async () => {
              setNotice("");
              const failure = await onAddComment(chosen.page.id, commentBody);
              setFormError(failure || "");
              if (!failure) {
                setCommentBody("");
                setNotice("Comment added.");
              }
            }}
          />
        </View>
      ) : formError ? (
        <Text style={styles.error}>{formError}</Text>
      ) : notice ? (
        <Text style={[styles.message, styles.ok]}>{notice}</Text>
      ) : null}
    </ScrollView>
  );
}

function ProjectSettings({ project, link, busy, error, refreshing, onSave, onDelete }) {
  const [name, setName] = useState(project ? project.name : "");
  const [description, setDescription] = useState(project ? project.description || "" : "");
  const [cadence, setCadence] = useState(project ? project.sprint_cadence : "off");
  const [days, setDays] = useState(
    project && project.sprint_cadence_days ? String(project.sprint_cadence_days) : "",
  );
  const [ahead, setAhead] = useState(project ? String(project.sprint_ahead ?? 0) : "0");
  const [currency, setCurrency] = useState(project ? project.currency || "USD" : "USD");
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  const signature = project
    ? `${project.id}|${project.name}|${project.description}|${project.sprint_cadence}|${project.sprint_cadence_days}|${project.sprint_ahead}|${project.currency}`
    : "";
  useEffect(() => {
    if (!project) {
      return;
    }
    setName(project.name || "");
    setDescription(project.description || "");
    setCadence(project.sprint_cadence || "off");
    setDays(project.sprint_cadence_days ? String(project.sprint_cadence_days) : "");
    setAhead(String(project.sprint_ahead ?? 0));
    setCurrency(project.currency || "USD");
    setFormError("");
  }, [signature]);

  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
      {link === "loading" || (refreshing && !project) ? <ActivityIndicator color="#0068B0" /> : null}
      {link === "offline" ? <Text style={styles.message}>{PROJECT_OFFLINE}</Text> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {project ? (
        <View>
          <Text style={styles.label}>Key</Text>
          <Text style={styles.message}>{project.key}</Text>
          <Field label="Name" value={name} onChange={setName} />
          <Field label="Description" value={description} onChange={setDescription} />
          <Text style={styles.label}>Sprint cadence</Text>
          {CADENCES.map(([id, title]) => (
            <Choice
              key={id}
              selected={cadence === id}
              title={title}
              onPress={() => setCadence(id)}
            />
          ))}
          <Field
            label="Every N days"
            value={days}
            onChange={setDays}
            placeholder="10"
            keyboardType="number-pad"
          />
          <Field
            label="Sprints in advance"
            value={ahead}
            onChange={setAhead}
            placeholder="0"
            keyboardType="number-pad"
          />
          <Dropdown
            label="Currency"
            value={currency}
            options={CURRENCIES.map((code) => ({ id: code, title: code }))}
            onChange={setCurrency}
          />
          <Text style={styles.message}>
            A cadence other than Off opens a sprint when this project has none active. Zero sprints in advance waits until the current one ends. Up to 12 can stay planned.
          </Text>
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          {notice ? <Text style={[styles.message, styles.ok]}>{notice}</Text> : null}
          <PrimaryButton
            label="Save"
            disabled={busy}
            onPress={async () => {
              setNotice("");
              const failure = await onSave({ name, description, cadence, days, ahead, currency });
              setFormError(failure || "");
              if (!failure) {
                setNotice("Saved.");
              }
            }}
          />
          <Pressable
            accessibilityRole="button"
            disabled={busy}
            onPress={onDelete}
            style={styles.deleteProject}
          >
            <Text style={styles.drawerSignOut}>Delete project</Text>
          </Pressable>
        </View>
      ) : null}
    </ScrollView>
  );
}

function Work({
  account,
  busy,
  sections,
  error,
  refreshing,
  onRefresh,
  onSettings,
  onCreate,
  onSignOut,
  onOpenIssue,
  onOpenProject,
  onProjectSettings,
  onHome,
  onBoard,
  onBacklog,
  onSprints,
  onSchedules,
  onFind,
  onCalendar,
}) {
  const [openStories, setOpenStories] = useState({});
  function toggleStories(projectId) {
    setOpenStories((current) => ({ ...current, [projectId]: !current[projectId] }));
  }
  return (
    <ScrollView
      contentContainerStyle={styles.workContent}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={onRefresh}
          tintColor="#0068B0"
        />
      }
      style={styles.work}
    >

      {sections === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {sections && sections.length === 0 && !error ? (
        <Text style={styles.message}>{NO_PROJECTS}</Text>
      ) : null}
      {sections
        ? sections.map((section) => {
            const open = section.issues.filter(
              (issue) => issue.status !== "done" && issue.status !== "cancelled",
            ).length;
            const fold = foldedStories(section.issues, Boolean(openStories[section.projectId]));
            return (
            <View key={section.projectId}>
              <Pressable
                accessibilityRole="button"
                onPress={() => onOpenProject(section.projectId)}
                style={styles.projectCard}
              >
                <View style={[styles.projectMark, { backgroundColor: projectColor(section.projectKey) }]}>
                  <Text style={styles.projectMarkText}>{(section.projectKey || "?").slice(0, 1)}</Text>
                </View>
                <View style={styles.projectCardBody}>
                  <Text style={styles.projectCardName}>{section.projectName}</Text>
                  <Text style={styles.projectCardMeta}>
                    {section.projectKey}
                    {section.saved ? ` · ${open} open` : ""}
                  </Text>
                </View>
                <Text style={styles.chevron}>›</Text>
              </Pressable>
              <TextButton
                label="Project settings"
                onPress={() => onProjectSettings(section.projectId)}
                disabled={busy}
              />
              {!section.saved ? (
                <Text style={styles.message}>
                  This project has not been saved on this phone yet.
                </Text>
              ) : section.sprintName ? (
                <Text style={styles.sprintName}>{section.sprintName}</Text>
              ) : (
                <Text style={styles.message}>{NO_ACTIVE_SPRINT}</Text>
              )}
              {section.saved && section.sprintName && section.issues.length === 0 ? (
                <Text style={styles.message}>{NO_ISSUES}</Text>
              ) : null}
              {fold.label ? (
                <View style={styles.seeMore}>
                  <TextButton
                    accessibilityLabel={fold.label}
                    label={fold.label}
                    onPress={() => toggleStories(section.projectId)}
                  />
                </View>
              ) : null}
              {fold.visible.map((issue) => (
                <Pressable
                  accessibilityLabel={`${issue.key || "New"} ${issue.title}`}
                  accessibilityRole="button"
                  key={issue.id}
                  onPress={() => onOpenIssue(issue.id)}
                  style={styles.issue}
                >
                  <Text style={styles.issueKey}>{issue.key || "New"}</Text>
                  <Text style={styles.issueTitle}>{issue.title}</Text>
                  <StatusChip label={issue.statusLabel} status={issue.status} />
                  {issue.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
                </Pressable>
              ))}
            </View>
            );
          })
        : null}
    </ScrollView>
  );
}

function IssueDetail({
  account,
  holdOffline,
  issueId,
  library,
  onRegisterBack,
  onUnauthorized,
  onRemember,
  onKeepPhone,
  onKeepServer,
  onRecreate,
  onDiscard,
  onUpdate,
  onDelete,
  onAddChild,
  onComment,
  onRemoveComment,
  onRepeat,
  onEditSeries,
  reminderNote,
  onReminder,
}) {
  const [stack, setStack] = useState([issueId]);
  const [page, setPage] = useState(null);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [remindersOpen, setRemindersOpen] = useState(false);
  const [childTitle, setChildTitle] = useState("");
  const [addingChild, setAddingChild] = useState(false);
  const addingChildLock = useRef(false);
  const childKey = useRef(newClientKey());
  const childSentTitle = useRef("");
  const leavingEdit = useRef(false);
  const [commentBody, setCommentBody] = useState("");
  const [relation, setRelation] = useState("blocks");
  const [linkIssue, setLinkIssue] = useState(null);
  const [linkQuery, setLinkQuery] = useState("");
  const [linkCommitted, setLinkCommitted] = useState("");
  const [linkCatalog, setLinkCatalog] = useState([]);
  const [linkRemote, setLinkRemote] = useState(false);
  const currentId = stack[stack.length - 1];
  const saved = findIssue(library, currentId);
  const project = Object.values(library.projects || {}).find(
    (item) => item.issues && item.issues[currentId],
  ) || null;

  useEffect(() => {
    setStack([issueId]);
    setEditing(false);
    setRemindersOpen(false);
  }, [issueId]);

  useEffect(() => {
    setEditing(false);
    setRemindersOpen(false);
    setChildTitle("");
    childSentTitle.current = "";
    childKey.current = newClientKey();
    setCommentBody("");
    setRelation("blocks");
    setLinkIssue(null);
    setLinkQuery("");
    setLinkCommitted("");
  }, [currentId]);

  useEffect(() => {
    const excludeId = Number(currentId);
    const local = savedIssueCatalog(library, null, excludeId);
    const needle = linkQuery.trim();
    if (!needle) {
      setLinkCatalog(local);
      setLinkRemote(false);
      return undefined;
    }
    let active = true;
    const timer = setTimeout(() => {
      if (holdOffline || excludeId < 0) {
        if (active) {
          setLinkCatalog(local);
          setLinkRemote(false);
        }
        return;
      }
      read(account.origin, account.token, `/api/v1/search?q=${encodeURIComponent(needle)}`)
        .then((payload) => {
          if (!active) {
            return;
          }
          const remote = linkRowsFromSearch(payload, excludeId, local);
          setLinkCatalog(remote.length ? remote : local);
          setLinkRemote(remote.length > 0);
        })
        .catch(() => {
          if (active) {
            setLinkCatalog(local);
            setLinkRemote(false);
          }
        });
    }, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [linkQuery, library, currentId, holdOffline, account.origin, account.token]);

  useEffect(() => {
    if (!childTitle.trim()) {
      childSentTitle.current = "";
    }
  }, [childTitle]);

  useEffect(() => {
    if (!saved || !saved.page) {
      return;
    }
    setPage((current) => {
      if (saved.pending || !current || !current.complete) {
        return saved.page;
      }
      const savedComments = saved.page.comments || [];
      const currentComments = current.comments || [];
      const sameComments = savedComments.length === currentComments.length
        && savedComments.every((comment, index) =>
          comment.id === currentComments[index].id && comment.pending === currentComments[index].pending);
      const extra = (saved.page.children || []).filter(
        (child) => !(current.children || []).some((item) => item.id === child.id),
      );
      if (sameComments && !extra.length) {
        return current;
      }
      return {
        ...current,
        comments: sameComments ? current.comments : savedComments,
        children: extra.length ? [...current.children, ...extra] : current.children,
      };
    });
  }, [library, currentId]);

  useEffect(() => {
    let active = true;
    setPage(saved && saved.page ? saved.page : null);
    setError("");
    if (Number(currentId) < 0 || holdOffline) {
      return undefined;
    }
    loadIssueDetail(account.origin, account.token, currentId)
      .then(async (detail) => {
        if (!active) {
          return;
        }
        if (saved && (saved.pending || saved.conflict)) {
          return;
        }
        detail.page.complete = true;
        setPage(detail.page);
        await onRemember(detail.issue, detail.page);
      })
      .catch(async (err) => {
        if (!active) {
          return;
        }
        if (err.status === 401) {
          await onUnauthorized();
          return;
        }
        if (!(saved && saved.page)) {
          setError(err.message || "Could not connect.");
        }
      });
    return () => {
      active = false;
    };
  }, [account.origin, account.token, currentId, holdOffline]);

  function goBack() {
    if (remindersOpen) {
      setRemindersOpen(false);
      setError("");
      return true;
    }
    if (editing) {
      if (leavingEdit.current) {
        return true;
      }
      leavingEdit.current = true;
      confirmLeaveIssue(
        () => {
          leavingEdit.current = false;
          setEditing(false);
          setError("");
        },
        () => {
          leavingEdit.current = false;
        },
      );
      return true;
    }
    if (stack.length <= 1) {
      return false;
    }
    setStack((current) => current.slice(0, -1));
    return true;
  }

  useEffect(() => {
    if (!onRegisterBack) {
      return undefined;
    }
    onRegisterBack(goBack);
    return () => onRegisterBack(null);
  });

  function askDelete() {
    const name = `${(page && page.key) || "New"} ${(saved && saved.raw && saved.raw.title) || ""}`.trim();
    Alert.alert(`Delete ${name}?`, "This cannot be undone.", [
      { text: "Keep it", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: () => {
          onDelete(currentId).then((failure) => {
            if (failure) {
              setError(failure);
            }
          });
        },
      },
    ]);
  }

  async function addChild() {
    const titleNow = childTitle.trim();
    if (addingChildLock.current || (titleNow && titleNow === childSentTitle.current)) {
      return;
    }
    addingChildLock.current = true;
    try {
      const raw = saved && saved.raw;
      if (!raw) {
        return;
      }
      const type = raw.type === "epic" ? "story" : raw.type === "story" ? "subtask" : null;
      if (!type) {
        setError("A subtask cannot have children.");
        return;
      }
      if (Number(raw.id) < 0) {
        setError("This issue is not on the server yet.");
        return;
      }
      const prepared = prepareCreate({
        title: childTitle,
        projectId: raw.project_id,
        type,
        parent: { id: raw.id, type: raw.type, projectId: raw.project_id },
        sprintId: raw.sprint_id,
      });
      if (prepared.error) {
        setError(prepared.error);
        return;
      }
      setAddingChild(true);
      const failure = await onAddChild({ ...prepared.draft, client_key: childKey.current });
      if (failure) {
        setError(failure);
        return;
      }
      childSentTitle.current = titleNow;
      childKey.current = newClientKey();
      setChildTitle("");
      setError("");
    } finally {
      addingChildLock.current = false;
      setAddingChild(false);
    }
  }

  async function reloadIssue() {
    const detail = await loadIssueDetail(account.origin, account.token, currentId);
    detail.page.complete = true;
    setPage(detail.page);
    await onRemember(detail.issue, detail.page);
  }

  function chooseLink(option) {
    const chosen = linkCatalog.find((item) => item.id === option.id) || {
      id: option.id,
      key: "",
      title: "",
    };
    setLinkIssue(chosen);
    setLinkQuery(option.label);
    setLinkCommitted(option.label);
  }

  async function addLink() {
    if (holdOffline) {
      setError("Offline is locked.");
      return;
    }
    if (Number(currentId) < 0) {
      setError("This issue is not on the server yet.");
      return;
    }
    if (lookupDirty(linkCommitted, linkQuery)) {
      setError(LOOKUP_ISSUE);
      return;
    }
    if (!linkIssue || !linkIssue.id) {
      setError("Choose an issue to link.");
      return;
    }
    const ends = linkEnds(Number(currentId), 0, relation);
    if (!ends) {
      setError("That is not a valid dependency kind.");
      return;
    }
    if (Number(linkIssue.id) === Number(currentId)) {
      setError("An issue cannot depend on itself.");
      return;
    }
    try {
      await send(account.origin, account.token, "POST", "/api/v1/dependencies", {
        ...linkEnds(Number(currentId), Number(linkIssue.id), relation),
      });
      await reloadIssue();
      setLinkIssue(null);
      setLinkQuery("");
      setLinkCommitted("");
      setError("");
    } catch (err) {
      if (err.status === 401) {
        await onUnauthorized();
        return;
      }
      setError(err.message || "Could not connect.");
    }
  }

  async function removeLink(item) {
    if (holdOffline) {
      setError("Offline is locked.");
      return;
    }
    if (!item.dependencyId) {
      return;
    }
    try {
      await send(account.origin, account.token, "DELETE", `/api/v1/dependencies/${item.dependencyId}`);
      await reloadIssue();
      setError("");
    } catch (err) {
      if (err.status === 401) {
        await onUnauthorized();
        return;
      }
      setError(err.message || "Could not connect.");
    }
  }

  const remindersOn = saved && saved.raw
    ? reminderIsOn(
      {
        id: Number(currentId),
        series_id: saved.raw.series_id || (page && page.seriesId) || null,
      },
      bag(library),
    )
    : false;

  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
      {remindersOpen && page ? (
        <View>
          <Text style={styles.issueKey}>{page.key || "New"}</Text>
          <Text style={styles.detailTitle}>{page.title}</Text>
          <IssueReminder
            closed={
              (saved && saved.raw && (saved.raw.status === "done" || saved.raw.status === "cancelled"))
              || (page && (page.status === "done" || page.status === "cancelled"))
            }
            issueId={Number(currentId)}
            library={library}
            missingDue={saved && saved.raw ? !saved.raw.due_at : !page.due || page.due === "None"}
            missingStart={saved && saved.raw ? !saved.raw.start_at : !page.start || page.start === "None"}
            note={reminderNote}
            onReminder={onReminder}
            seriesId={(saved && saved.raw && saved.raw.series_id) || page.seriesId || null}
          />
        </View>
      ) : null}
      {editing && !remindersOpen && saved && saved.raw ? (
        <EditIssue
          account={account}
          issue={saved.raw}
          library={library}
          page={page}
          project={project}
          onCancel={() => {
            setEditing(false);
            setError("");
          }}
          onSave={async (changes, options) => {
            const failure = await onUpdate(currentId, changes, options);
            if (failure) {
              return failure;
            }
            setEditing(false);
            return null;
          }}
        />
      ) : null}
      {saved && saved.conflict ? (
        <View style={styles.conflict}>
          <Text style={styles.pending}>{NOT_ON_SERVER}</Text>
          {saved.conflict.kind === "deleted" ? (
            <View>
              <Text style={styles.message}>The server no longer has this issue.</Text>
              <PrimaryButton label="File it again" onPress={() => onRecreate(currentId)} disabled={false} />
              <PrimaryButton label="Discard this copy" onPress={() => onDiscard(currentId)} disabled={false} />
            </View>
          ) : (
            <View>
              <ConflictDiff conflict={conflictView(library, saved)} />
              <PrimaryButton label="Keep this phone" onPress={() => onKeepPhone(currentId)} disabled={false} />
              <PrimaryButton
                label="Keep the server"
                onPress={() => onKeepServer(currentId, saved.conflict.server)}
                disabled={false}
              />
            </View>
          )}
        </View>
      ) : null}
      {saved && saved.error ? <Text style={styles.error}>{saved.error}</Text> : null}
      {!saved && page ? (
        <Text style={styles.message}>This issue is not saved on this phone.</Text>
      ) : null}
      {page === null && !error ? <ActivityIndicator color="#0068B0" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {!editing && !remindersOpen && page ? (
        <View>
          {saved && saved.pending && !(saved.conflict) ? (
            <Text style={styles.pending}>{NOT_ON_SERVER}</Text>
          ) : null}
          <Text style={styles.issueKey}>{page.key || "New"}</Text>
          <Text style={styles.detailTitle}>{page.title}</Text>
          <StatusChip label={page.statusLabel} status={page.status} />
          {saved && saved.raw && !(saved.conflict) ? (
            <View style={styles.toolbarActions}>
              <TextButton label="Edit" onPress={() => setEditing(true)} disabled={false} />
              <TextButton
                accessibilityLabel={remindersOn ? "Reminders are on" : "Reminders are off"}
                label={remindersOn ? "Reminders on" : "Reminders"}
                onPress={() => setRemindersOpen(true)}
                disabled={false}
              />
              <TextButton label="Delete" onPress={askDelete} disabled={false} />
            </View>
          ) : null}
          <DetailLine label="Type" value={page.typeLabel} />
          <DetailLine label="Status" value={page.statusLabel} />
          <DetailLine label="Priority" value={page.priorityLabel} />
          <DetailLine label="Impact" value={page.impactLabel} />
          <DetailLine label="Risk assessment" value={page.riskAssessmentLabel} />
          <DetailLine label="Assignee" value={page.assignee} />
          <DetailLine label="Approver" value={page.approver} />
          <DetailLine label="Reporter" value={page.reporter} />
          <DetailLine label="Labels" value={page.labels} />
          <DetailLine label="Story points" value={page.points} />
          <DetailLine label="Business value" value={page.businessValue} />
          <DetailLine label="Sprint" value={page.sprintName || "None"} />
          <DetailLine label="Start" value={page.start} />
          <DetailLine label="Due" value={page.due} />
          <DetailLine label="Location" value={page.location} />
          <DetailLine label="Target Release" value={page.targetRelease} />
          <DetailLine label="Estimate" value={page.estimate} />
          <DetailLine label="Remaining" value={page.remaining} />
          <DetailLine label="Time spent" value={page.spent} />
          <DetailLine label="Planned value (PV)" value={page.plannedValue} />
          <DetailLine label="Earned value (EV)" value={page.earnedValue} />
          <DetailLine label="Actual cost (AC)" value={page.actualCost} />
          <DetailLine label="Budget at completion" value={page.budgetAtCompletion} />
          <DetailLine label="Estimate at completion" value={page.estimateAtCompletion} />
          <DetailLine label="Schedule performance index" value={page.schedulePerformanceIndex} />
          <DetailLine label="Cost performance index" value={page.costPerformanceIndex} />
          {page.rollup ? (
            <View>
              <DetailLine label="Rollup estimate" value={page.rollup.estimate} />
              <DetailLine label="Rollup remaining" value={page.rollup.remaining} />
              <DetailLine label="Rollup time spent" value={page.rollup.spent} />
              <DetailLine label="Rollup planned value" value={page.rollup.plannedValue} />
              <DetailLine label="Rollup earned value" value={page.rollup.earnedValue} />
              <DetailLine label="Rollup actual cost" value={page.rollup.actualCost} />
              <DetailLine label="Progress" value={page.rollup.progress} />
              {page.rollup.cancelled ? (
                <DetailLine label="Cancelled" value={page.rollup.cancelled} />
              ) : null}
            </View>
          ) : null}
          <Text style={styles.sectionHeading}>Description</Text>
          <Markdown blocks={page.description} />
          <Text style={styles.sectionHeading}>Definition of Done</Text>
          <Markdown blocks={page.definitionOfDone} empty="No definition of done." />
          <Text style={styles.sectionHeading}>Parent</Text>
          {page.parent ? (
            <LinkedRow item={page.parent} onPress={() => setStack((current) => [...current, page.parent.id])} />
          ) : (
            <Text style={styles.message}>None</Text>
          )}
          <Text style={styles.sectionHeading}>Children</Text>
          {page.children.length ? (
            page.children.map((child) => (
              <LinkedRow
                item={child}
                key={child.id}
                onPress={() => setStack((current) => [...current, child.id])}
              />
            ))
          ) : (
            <Text style={styles.message}>No children.</Text>
          )}
          {saved && saved.raw && saved.raw.type !== "subtask" && !(saved.conflict) ? (
            <View>
              <Field
                label={saved.raw.type === "epic" ? "Story title" : "Subtask title"}
                value={childTitle}
                onChange={setChildTitle}
              />
              <PrimaryButton
                label={saved.raw.type === "epic" ? "Add story" : "Add subtask"}
                onPress={addChild}
                disabled={addingChild}
              />
            </View>
          ) : null}
          {page.seriesId ? (
            <Text style={styles.message}>
              {page.seriesItem ? `${page.seriesItem} in this schedule.` : "Root of this schedule."}
            </Text>
          ) : null}
          {page.formerSeries ? (
            <Text style={styles.message}>Was part of {page.formerSeries}.</Text>
          ) : null}
          {page.complete && (page.seriesId || (saved && saved.raw && saved.raw.series_id)) ? (
            <PrimaryButton
              label="Edit series"
              onPress={() => onEditSeries(page.seriesId || saved.raw.series_id, page)}
              disabled={false}
            />
          ) : null}
          {page.complete && !(page.seriesId || (saved && saved.raw && saved.raw.series_id)) && Number(currentId) > 0 ? (
            <PrimaryButton label="Make this repeating" onPress={() => onRepeat(page)} disabled={false} />
          ) : null}
          <LinkGroup
            title="Blocks"
            items={page.blocks}
            onOpen={(id) => setStack((current) => [...current, id])}
            onRemove={page.complete ? removeLink : null}
          />
          <LinkGroup
            title="Blocked by"
            items={page.blockedBy}
            onOpen={(id) => setStack((current) => [...current, id])}
            onRemove={page.complete ? removeLink : null}
          />
          <LinkGroup
            title="Relates to"
            items={page.relatesTo}
            onOpen={(id) => setStack((current) => [...current, id])}
            onRemove={page.complete ? removeLink : null}
          />
          {Number(currentId) < 0 ? (
            <Text style={styles.message}>This issue is not on the server yet.</Text>
          ) : page.complete ? (
            <View>
              <Text style={styles.sectionHeading}>Link an issue</Text>
              <Choice selected={relation === "blocks"} title="Blocks" onPress={() => setRelation("blocks")} />
              <Choice selected={relation === "blocked_by"} title="Blocked by" onPress={() => setRelation("blocked_by")} />
              <Choice selected={relation === "relates_to"} title="Relates to" onPress={() => setRelation("relates_to")} />
              <LookupField
                label="Issue"
                placeholder="Choose an issue"
                query={linkQuery}
                options={linkRemote
                  ? linkCatalog.slice(0, 10).map((issue) => ({
                    id: issue.id,
                    label: issueLabel(issue),
                    type: issue.type,
                    projectId: issue.projectId,
                  }))
                  : suggestIssues(linkCatalog, linkQuery)}
                onChangeText={(text) => {
                  setLinkQuery(text);
                  if (!text.trim()) {
                    setLinkIssue(null);
                    setLinkCommitted("");
                  }
                }}
                onPick={chooseLink}
              />
              <PrimaryButton label="Add link" onPress={addLink} disabled={false} />
            </View>
          ) : (
            <Text style={styles.message}>A link needs a connection.</Text>
          )}
          <Text style={styles.sectionHeading}>History</Text>
          {page.complete ? (
            page.historyAvailable ? (
              page.history.length ? (
                page.history.map((line, index) => (
                  <Text key={`${index}-${line}`} style={styles.historyLine}>
                    {line}
                  </Text>
                ))
              ) : (
                <Text style={styles.message}>No history yet.</Text>
              )
            ) : (
              <Text style={styles.message}>History is not on this server yet.</Text>
            )
          ) : (
            <Text style={styles.message}>
              History and links load the next time this phone reaches the server.
            </Text>
          )}
          <DetailLine label="Created" value={page.created} />
          <DetailLine label="Updated" value={page.updated} />
          <Text style={styles.sectionHeading}>Comments</Text>
          {(page.comments || []).length ? (
            (page.comments || []).map((comment) => (
              <View key={comment.id} style={styles.issue}>
                <Text style={styles.issueKey}>{comment.author} · {comment.created}</Text>
                <Markdown blocks={comment.blocks || []} />
                {comment.pending ? <Text style={styles.pending}>{NOT_ON_SERVER}</Text> : null}
                {saved && !(saved.conflict) ? (
                  <TextButton
                    label="Remove"
                    onPress={() => {
                      onRemoveComment(currentId, comment.id).then((failure) => {
                        if (failure) {
                          setError(failure);
                        }
                      });
                    }}
                    disabled={false}
                  />
                ) : null}
              </View>
            ))
          ) : page.complete ? (
            <Text style={styles.message}>No comments yet.</Text>
          ) : (
            <Text style={styles.message}>
              Comments load the next time this phone reaches the server.
            </Text>
          )}
          {saved && !(saved.conflict) ? (
            <View>
              <Field label="Comment" value={commentBody} onChange={setCommentBody} multiline />
              <PrimaryButton
                label="Add comment"
                onPress={async () => {
                  const failure = await onComment(currentId, commentBody);
                  if (failure) {
                    setError(failure);
                    return;
                  }
                  setCommentBody("");
                  setError("");
                }}
                disabled={false}
              />
            </View>
          ) : null}
        </View>
      ) : null}
    </ScrollView>
  );
}

function DetailLine({ label, value }) {
  return (
    <View style={styles.fieldRow}>
      <Text style={styles.detailLabel}>{label}</Text>
      <Text style={styles.fieldValue}>{value || "None"}</Text>
    </View>
  );
}

function LinkedRow({ item, onPress }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.issue}>
      <Text style={styles.issueKey}>
        {item.key}
        {item.projectKey ? ` · ${item.projectKey}` : ""}
        {item.statusLabel ? ` · ${item.statusLabel}` : ""}
      </Text>
      <Text style={styles.issueTitle}>{item.title}</Text>
    </Pressable>
  );
}

function LinkGroup({ title, items, onOpen, onRemove }) {
  return (
    <View>
      <Text style={styles.sectionHeading}>{title}</Text>
      {items.length ? (
        items.map((item) => (
          <View key={item.dependencyId || item.id}>
            <LinkedRow item={item} onPress={() => onOpen(item.id)} />
            {onRemove && item.dependencyId ? (
              <TextButton label="Remove" onPress={() => onRemove(item)} disabled={false} />
            ) : null}
          </View>
        ))
      ) : (
        <Text style={styles.message}>None</Text>
      )}
    </View>
  );
}

function Markdown({ blocks, empty = "No description." }) {
  if (!blocks.length) {
    return <Text style={styles.message}>{empty}</Text>;
  }
  return blocks.map((block, index) => {
    if (block.type === "code") {
      return (
        <Text key={index} style={styles.codeBlock}>
          {block.text}
        </Text>
      );
    }
    if (block.type === "list") {
      return (
        <View key={index}>
          {block.items.map((item, itemIndex) => (
            <Text key={itemIndex} style={styles.body}>
              {"• "}
              <Runs runs={item} />
            </Text>
          ))}
        </View>
      );
    }
    return (
      <Text key={index} style={block.type === "heading" ? styles.markdownHeading : styles.body}>
        <Runs runs={block.inlines} />
      </Text>
    );
  });
}

function Runs({ runs }) {
  return runs.map((run, index) => (
    <Text
      key={index}
      style={[
        run.bold ? styles.bold : null,
        run.italic ? styles.italic : null,
        run.code ? styles.inlineCode : null,
      ]}
    >
      {run.text}
    </Text>
  ));
}

function initials(name) {
  const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) {
    return "K";
  }
  return parts.slice(0, 2).map((part) => part.slice(0, 1).toUpperCase()).join("");
}

function projectColor(key) {
  let hash = 0;
  const text = String(key || "");
  for (let index = 0; index < text.length; index += 1) {
    hash = (hash + text.charCodeAt(index)) % MARKS.length;
  }
  return MARKS[hash];
}

function chipTone(status, label) {
  const value = status || "";
  const text = label || "";
  if (value === "done" || value === "cancelled" || text === "Done" || text === "Cancelled") {
    return "done";
  }
  if (value === "in_progress" || value === "in_review" || text === "In Progress" || text === "In Review") {
    return "active";
  }
  if (value === "blocked" || text === "Blocked") {
    return "blocked";
  }
  return "open";
}

function StatusChip({ label, status }) {
  const tone = chipTone(status, label);
  return (
    <View style={[styles.chip, styles[`chip${tone}`]]}>
      <Text style={[styles.chipText, styles[`chipText${tone}`]]}>{label}</Text>
    </View>
  );
}

function AppBar({ title, menu, onMenu, onBack, initialsText, onAvatar, online, onConnection, unread, bellLabel, onBell }) {
  const trailing = {
    connection: <ConnectionMark key="connection" mode={online} onPress={onConnection} />,
    bell: <BellMark key="bell" label={bellLabel} onPress={onBell} unread={unread} />,
    profile: (
      <Pressable key="profile" accessibilityLabel="Profile" accessibilityRole="button" hitSlop={12} onPress={onAvatar} style={styles.avatar}>
        <Text style={styles.avatarText}>{initialsText}</Text>
      </Pressable>
    ),
  };
  return (
    <View style={styles.appBar}>
      <Pressable
        accessibilityLabel={menu ? "Open menu" : "Back"}
        accessibilityRole="button"
        hitSlop={12}
        onPress={menu ? onMenu : onBack}
        style={styles.appBarSide}
      >
        <Text style={styles.appBarIcon}>{menu ? "☰" : "‹"}</Text>
      </Pressable>
      <Text numberOfLines={1} style={styles.appBarTitle}>{title}</Text>
      {appBarSlots().map((slot) => trailing[slot])}
    </View>
  );
}

function BellMark({ label, onPress, unread }) {
  return (
    <Pressable
      accessibilityLabel={label}
      accessibilityRole="button"
      hitSlop={12}
      onPress={onPress}
      style={styles.bell}
    >
      <View style={styles.bellDome} />
      <View style={styles.bellLip} />
      {unread ? <View style={styles.bellDot} /> : null}
    </Pressable>
  );
}

function NotificationsScreen({ notices, error, onOpen, onDelete, onDeleteAll }) {
  const list = noticeList(notices);
  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {list.rows.length ? <TextButton label="Delete all" onPress={onDeleteAll} /> : null}
      {list.empty ? <Text style={styles.message}>{list.empty}</Text> : null}
      {list.rows.map((row) => (
        <View key={row.id} style={[styles.issue, row.unread ? styles.noticeUnread : null]}>
          {row.linked ? (
            <Pressable accessibilityRole="button" onPress={() => onOpen(row)}>
              <Text style={styles.issueKey}>{row.heading}</Text>
            </Pressable>
          ) : (
            <Text style={styles.issueKey}>{row.heading}</Text>
          )}
          <Text style={styles.message}>{row.actorName}</Text>
          {row.body ? <Text style={styles.body}>{row.body}</Text> : null}
          <TextButton label="Delete" onPress={() => onDelete(row)} />
        </View>
      ))}
    </ScrollView>
  );
}

function ConnectionMark({ mode, onPress }) {
  const label = mode === "locked" ? "Offline, locked" : mode === "online" ? "Online" : "Offline";
  const tone = mode === "locked" ? styles.connectionLocked : mode === "online" ? styles.connectionOnline : styles.connectionOffline;
  return (
    <Pressable
      accessibilityHint={mode === "locked" ? "Try to go online" : "Stay offline"}
      accessibilityLabel={label}
      accessibilityRole="button"
      hitSlop={12}
      onPress={onPress}
      style={[styles.connection, tone]}
    >
      <View style={styles.wifiGlyph}>
        <View style={[styles.wifiArc, styles.wifiArcOuter]} />
        <View style={[styles.wifiArc, styles.wifiArcMiddle]} />
        <View style={[styles.wifiArc, styles.wifiArcInner]} />
        <View style={styles.wifiDot} />
      </View>
      {mode === "online" ? null : <View style={styles.wifiSlash} />}
      {mode === "locked" ? <View style={styles.connectionShackle} /> : null}
      {mode === "locked" ? <View style={styles.connectionLock} /> : null}
    </Pressable>
  );
}

function TabBar({ phase, onHome, onProjects, onBoard, onFind }) {
  const tabs = [
    { id: "home", label: "Home", onPress: onHome },
    { id: "projects", label: "Projects", onPress: onProjects },
    { id: "board", label: "Board", onPress: onBoard },
    { id: "find", label: "Find", onPress: onFind },
  ];
  return (
    <View style={styles.tabBar}>
      {tabs.map((tab) => {
        const active = phase === tab.id;
        return (
          <Pressable key={tab.id} accessibilityRole="button" onPress={tab.onPress} style={styles.tab}>
            <Text style={[styles.tabLabel, active ? styles.tabLabelActive : null]}>{tab.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

function Drawer({ name, label, phase, waiting, onClose, onSelect, onSignOut }) {
  const { height, width } = useWindowDimensions();
  const [helpOpen, setHelpOpen] = useState(true);
  const [chartsOpen, setChartsOpen] = useState(true);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  const swipeLeft = useRef(
    PanResponder.create({
      onMoveShouldSetPanResponderCapture: (_event, gesture) => claimsMenuDismiss(gesture),
      onPanResponderRelease: (_event, gesture) => {
        if (releasesMenuDismiss(gesture)) {
          closeRef.current();
        }
      },
      onPanResponderTerminationRequest: () => false,
    }),
  ).current;
  const items = [
    { id: "home", label: "Home" },
    { id: "projects", label: "Projects" },
    { id: "board", label: "Board" },
    { id: "backlog", label: "Backlog" },
    { id: "sprints", label: "Sprints" },
    { id: "schedules", label: "Schedules" },
    { id: "calendar", label: "Calendar" },
    { id: "find", label: "Find" },
    { id: "create", label: "Create issue" },
    { id: "account", label: "Profile" },
  ];
  return (
    <Modal animationType="fade" onRequestClose={onClose} statusBarTranslucent transparent visible>
      <View style={styles.drawerLayer} {...swipeLeft.panHandlers}>
        <Pressable
          accessibilityLabel="Close menu"
          onPress={onClose}
          style={[styles.drawerScrim, { height, width }]}
        >
          <View style={styles.drawerScrimFill} />
        </Pressable>
        <View style={[styles.drawer, { width: Math.round(width * 0.82) }]}>
        <View style={styles.drawerHead}>
          <View style={styles.avatarLarge}>
            <Text style={[styles.avatarText, styles.avatarTextOnBrand]}>{initials(name)}</Text>
          </View>
          <Text style={styles.drawerName}>{name}</Text>
          {label ? <Text style={styles.drawerLabel}>{label}</Text> : null}
        </View>
        <ScrollView style={styles.drawerList}>
          {items.flatMap((item) => {
            const row = (
              <Pressable
                key={item.id}
                accessibilityRole="button"
                onPress={() => onSelect(item.id)}
                style={[styles.drawerRow, phase === item.id ? styles.drawerRowActive : null]}
              >
                <Text style={[styles.drawerItem, phase === item.id ? styles.drawerItemActive : null]}>{item.label}</Text>
              </Pressable>
            );
            if (item.id !== "calendar") {
              return [row];
            }
            const charts = [
              { id: "gantt", label: "Gantt" },
              { id: "wbs", label: "WBS" },
              { id: "links", label: "Dependencies" },
            ];
            const chartOpen = charts.some((chart) => chart.id === phase);
            return [
              row,
              <Pressable
                key="charts"
                accessibilityLabel="Charts"
                accessibilityRole="button"
                onPress={() => setChartsOpen((open) => !open)}
                style={[styles.drawerRow, chartOpen ? styles.drawerRowActive : null]}
              >
                <Text style={[styles.drawerItem, chartOpen ? styles.drawerItemActive : null]}>Charts</Text>
              </Pressable>,
              ...(chartsOpen ? charts.map((chart) => (
                <Pressable
                  key={chart.id}
                  accessibilityRole="button"
                  onPress={() => onSelect(chart.id)}
                  style={[
                    styles.drawerRow,
                    styles.drawerLicense,
                    phase === chart.id ? styles.drawerRowActive : null,
                  ]}
                >
                  <Text style={[styles.drawerItem, phase === chart.id ? styles.drawerItemActive : null]}>{chart.label}</Text>
                </Pressable>
              )) : []),
            ];
          })}
        </ScrollView>
        <Pressable
          accessibilityRole="button"
          onPress={() => onSelect("queue")}
          style={[styles.drawerRow, styles.drawerSettings, phase === "queue" ? styles.drawerRowActive : null]}
        >
          <Text style={[styles.drawerItem, phase === "queue" ? styles.drawerItemActive : null]}>
            {waiting ? `Offline Queue · ${waiting}` : "Offline Queue"}
          </Text>
        </Pressable>
        <Pressable
          accessibilityRole="button"
          onPress={() => onSelect("settings")}
          style={[styles.drawerRow, phase === "settings" ? styles.drawerRowActive : null]}
        >
          <Text style={[styles.drawerItem, phase === "settings" ? styles.drawerItemActive : null]}>Settings</Text>
        </Pressable>
        <Pressable
          accessibilityRole="button"
          onPress={() => setHelpOpen((open) => !open)}
          style={styles.drawerRow}
        >
          <Text style={styles.drawerItem}>Help</Text>
        </Pressable>
        {helpOpen ? (
          <Pressable
            accessibilityLabel="License"
            accessibilityRole="button"
            onPress={() => onSelect("license")}
            style={[styles.drawerRow, styles.drawerLicense, phase === "license" ? styles.drawerRowActive : null]}
          >
            <Text style={[styles.drawerItem, phase === "license" ? styles.drawerItemActive : null]}>License</Text>
          </Pressable>
        ) : null}
        <Pressable accessibilityLabel="Log Out" accessibilityRole="button" onPress={onSignOut} style={styles.drawerRow}>
          <Text style={styles.drawerSignOut}>Log Out</Text>
        </Pressable>
        </View>
      </View>
    </Modal>
  );
}

function ConflictDiff({ conflict }) {
  if (!conflict) {
    return null;
  }
  if (conflict.kind === "deleted") {
    return <Text style={styles.pending}>The server no longer has this issue.</Text>;
  }
  if (!conflict.changes.length) {
    return (
      <Text style={styles.conflictLine}>
        Waiting on a conflict. The saved fields match. The server was updated after this phone last read the issue.
      </Text>
    );
  }
  return (
    <View>
      <Text style={styles.pending}>This phone and the server differ.</Text>
      {conflict.changes.map((change) => (
        <View key={change.field}>
          <Text style={styles.conflictField}>{change.field}</Text>
          <Text style={styles.conflictLine}>This phone: {change.phone}</Text>
          <Text style={styles.conflictLine}>Server: {change.server}</Text>
        </View>
      ))}
    </View>
  );
}

function OfflineQueue({ rows, onOpen, onRemove }) {
  if (!rows.length) {
    return (
      <View style={styles.work}>
        <Text style={styles.message}>Nothing is waiting to reach the server.</Text>
      </View>
    );
  }
  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
      <Text style={styles.message}>These changes are still on this phone.</Text>
      {rows.map((row) => (
        <View key={row.id} style={styles.issue}>
          <Pressable accessibilityRole="button" onPress={() => onOpen(row.issueId)}>
            <Text style={styles.issueKey}>{row.action}</Text>
            <Text style={styles.issueTitle}>{row.issue}</Text>
            {row.project ? <Text style={styles.issueStatus}>{row.project}</Text> : null}
            {row.detail ? <Text style={styles.queueDetail}>{row.detail}</Text> : null}
            {row.conflict ? <ConflictDiff conflict={row.conflict} /> : null}
            {row.error ? <Text style={styles.pending}>{row.error}</Text> : null}
          </Pressable>
          <View style={styles.toolbarActions}>
            <TextButton
              accessibilityLabel={`Remove ${row.action} for ${row.issue}`}
              label="Remove"
              onPress={() => onRemove(row)}
            />
          </View>
        </View>
      ))}
    </ScrollView>
  );
}

function TextButton({ label, onPress, disabled, accessibilityLabel }) {
  return (
    <Pressable
      accessibilityLabel={accessibilityLabel}
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
    >
      <Text style={styles.textButton}>{label}</Text>
    </Pressable>
  );
}

const REMINDER_SOURCE = {
  issue: "Using this issue's reminder.",
  series: "Using the series reminder.",
  default: "Using your default reminder.",
  none: "No reminder is set.",
};

function ReminderOffset({ row, onChange, disabled }) {
  return (
    <View>
      <Field
        label="Amount"
        keyboardType="number-pad"
        value={row.amount === 0 ? "0" : String(row.amount || "")}
        onChange={(amount) => onChange({ amount })}
        disabled={disabled}
      />
      <View style={styles.toolbarActions}>
        {["minute", "hour", "day"].map((unit) => (
          <TextButton
            key={unit}
            label={row.unit === unit ? `● ${unit}` : unit}
            onPress={() => onChange({ unit })}
            disabled={disabled}
          />
        ))}
      </View>
    </View>
  );
}

function ReminderEditor({
  title,
  source,
  rule,
  note,
  hint,
  missingStart,
  missingDue,
  closed,
  conflict,
  busy,
  canReset,
  showResume,
  onSave,
  onReset,
  onChoosePhone,
  onChooseServer,
  onResume,
}) {
  const [form, setForm] = useState(() => formFromRule(rule));
  const [error, setError] = useState("");
  const ruleKey = JSON.stringify(rule || null);
  useEffect(() => {
    setForm(formFromRule(rule));
  }, [ruleKey]);

  function setRows(which, index, patch) {
    setForm((current) => ({
      ...current,
      [which]: current[which].map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)),
    }));
  }

  return (
    <View>
      <Text style={styles.sectionHeading}>{title}</Text>
      <Text style={styles.message}>{REMINDER_SOURCE[source] || REMINDER_SOURCE.none}</Text>
      {hint ? <Text style={styles.message}>{hint}</Text> : null}
      {missingStart ? <Text style={styles.message}>No start time, so start reminders stay off.</Text> : null}
      {missingDue ? <Text style={styles.message}>No due time, so due and overdue reminders stay off.</Text> : null}
      {closed ? <Text style={styles.message}>This issue is closed, so reminders stay quiet until it is reopened.</Text> : null}
      {note ? <Text style={styles.message}>{note}</Text> : null}
      {conflict ? (
        <View>
          <Text style={styles.error}>This reminder changed on the server. Keep the phone copy or the server copy.</Text>
          <View style={styles.toolbarActions}>
            <TextButton label="Keep phone" onPress={onChoosePhone} disabled={busy} />
            <TextButton label="Keep server" onPress={onChooseServer} disabled={busy} />
          </View>
        </View>
      ) : null}
      <Text style={styles.label}>Before start</Text>
      {form.startRows.map((row, index) => (
        <ReminderOffset
          key={`start-${index}`}
          disabled={busy}
          row={row}
          onChange={(patch) => setRows("startRows", index, patch)}
        />
      ))}
      <TextButton
        label="Add start offset"
        disabled={busy}
        onPress={() => setForm((current) => ({
          ...current,
          startRows: current.startRows.concat({ amount: "", unit: "hour" }),
        }))}
      />
      <View style={styles.projectSwitch}>
        <Text style={styles.choiceText}>At start</Text>
        <Switch
          accessibilityLabel="At start"
          disabled={busy}
          onValueChange={(atStart) => setForm((current) => ({ ...current, atStart }))}
          thumbColor={form.atStart ? "#FFFFFF" : "#8AA0B2"}
          trackColor={{ false: "#D5E2EC", true: "#0068B0" }}
          value={form.atStart}
        />
      </View>
      <Text style={styles.label}>Before due</Text>
      {form.dueRows.map((row, index) => (
        <ReminderOffset
          key={`due-${index}`}
          disabled={busy}
          row={row}
          onChange={(patch) => setRows("dueRows", index, patch)}
        />
      ))}
      <TextButton
        label="Add due offset"
        disabled={busy}
        onPress={() => setForm((current) => ({
          ...current,
          dueRows: current.dueRows.concat({ amount: "", unit: "hour" }),
        }))}
      />
      <View style={styles.projectSwitch}>
        <Text style={styles.choiceText}>At due</Text>
        <Switch
          accessibilityLabel="At due"
          disabled={busy}
          onValueChange={(atDue) => setForm((current) => ({ ...current, atDue }))}
          thumbColor={form.atDue ? "#FFFFFF" : "#8AA0B2"}
          trackColor={{ false: "#D5E2EC", true: "#0068B0" }}
          value={form.atDue}
        />
      </View>
      <Text style={styles.label}>Overdue</Text>
      <View style={styles.toolbarActions}>
        {[
          ["off", "Off"],
          ["every_n", "Every"],
          ["daily_at", "Daily at"],
        ].map(([kind, label]) => (
          <TextButton
            key={kind}
            label={form.overdueKind === kind ? `● ${label}` : label}
            disabled={busy}
            onPress={() => setForm((current) => ({ ...current, overdueKind: kind }))}
          />
        ))}
      </View>
      {form.overdueKind === "every_n" ? (
        <View>
          <Field
            label="Repeat amount"
            keyboardType="number-pad"
            value={form.overdueAmount}
            onChange={(overdueAmount) => setForm((current) => ({ ...current, overdueAmount }))}
            disabled={busy}
          />
          <View style={styles.toolbarActions}>
            {["minute", "hour", "day"].map((unit) => (
              <TextButton
                key={unit}
                label={form.overdueUnit === unit ? `● ${unit}` : unit}
                disabled={busy}
                onPress={() => setForm((current) => ({ ...current, overdueUnit: unit }))}
              />
            ))}
          </View>
        </View>
      ) : null}
      {form.overdueKind === "daily_at" ? (
        <Field
          label="Time"
          value={form.overdueClock}
          onChange={(overdueClock) => setForm((current) => ({ ...current, overdueClock }))}
          disabled={busy}
          placeholder="09:00"
        />
      ) : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <PrimaryButton
        label="Save reminder"
        disabled={busy}
        onPress={async () => {
          const failure = await onSave(form);
          setError(failure || "");
        }}
      />
      {canReset ? <TextButton label="Reset reminder" onPress={onReset} disabled={busy} /> : null}
      {showResume ? <TextButton label="Turn overdue back on" onPress={onResume} disabled={busy} /> : null}
    </View>
  );
}

function IssueReminder({
  issueId,
  seriesId,
  library,
  note,
  missingStart,
  missingDue,
  closed,
  onReminder,
}) {
  if (!Number.isInteger(issueId)) {
    return null;
  }
  const reminders = bag(library);
  const resolved = resolveRule({ id: issueId, series_id: seriesId || null }, reminders);
  const conflict = reminderConflict(reminders, "issue", { issueId });
  const state = (reminders.states || []).find((row) => row.issue_id === issueId);
  return (
    <ReminderEditor
      busy={false}
      canReset={resolved.source === "issue"}
      closed={closed}
      conflict={conflict}
      missingDue={missingDue}
      missingStart={missingStart}
      note={note}
      onChoosePhone={() => {
        if (conflict) {
          onReminder({ type: "choose-phone", queueId: conflict.id });
        }
      }}
      onChooseServer={() => {
        if (conflict) {
          onReminder({ type: "choose-server", queueId: conflict.id });
        }
      }}
      onReset={() => onReminder({ type: "reset", scope: "issue", ids: { issueId } })}
      onResume={() => onReminder({ type: "resume", issueId })}
      onSave={async (form) => {
        const built = bodyFromForm(form);
        if (built.error) {
          return built.error;
        }
        return onReminder({ type: "save", scope: "issue", ids: { issueId }, body: built.body });
      }}
      rule={resolved.rule}
      showResume={Boolean(state && state.overdue_dismissed)}
      source={resolved.source}
      title="Reminders"
    />
  );
}

function AccountScreen({
  view,
  link,
  busy,
  error,
  refreshing,
  tokenId,
  onSaveProfile,
  onSavePassword,
  onSavePreferences,
  onRevoke,
  onSignOut,
  phoneAlert,
  reminders,
  reminderNote,
  onReminder,
}) {
  const profile = view && view.profile;
  const [displayName, setDisplayName] = useState(profile ? profile.display_name : "");
  const [login, setLogin] = useState(profile ? profile.username : "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [nextPassword, setNextPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [profileError, setProfileError] = useState("");
  const [profileNotice, setProfileNotice] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [passwordNotice, setPasswordNotice] = useState("");
  const [preferences, setPreferences] = useState(view && view.preferences ? view.preferences : preferenceRows([]));
  const [preferenceError, setPreferenceError] = useState("");
  const [preferenceNotice, setPreferenceNotice] = useState("");
  const preferenceKey = JSON.stringify(view && view.preferences ? view.preferences : []);
  const profileKey = profile ? `${profile.id}|${profile.display_name}|${profile.username}` : "";
  useEffect(() => {
    if (!profile) {
      return;
    }
    setDisplayName(profile.display_name || "");
    setLogin(profile.username || "");
  }, [profileKey]);
  useEffect(() => {
    setPreferences(view && view.preferences ? view.preferences : preferenceRows([]));
  }, [preferenceKey]);
  const tokens = (view && view.tokens ? view.tokens : []).slice().sort((left, right) => {
    const leftMine = isThisPhone(left, tokenId) ? 0 : 1;
    const rightMine = isThisPhone(right, tokenId) ? 0 : 1;
    return leftMine - rightMine || String(left.label).localeCompare(String(right.label));
  });
  return (
    <ScrollView contentContainerStyle={styles.workContent} style={styles.work}>
      {link === "loading" || (refreshing && !profile) ? <ActivityIndicator color="#0068B0" /> : null}
      {link === "offline" ? <Text style={styles.message}>{ACCOUNT_OFFLINE}</Text> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <ReminderEditor
        busy={busy}
        canReset={Boolean(reminders && reminders.defaultRule)}
        conflict={reminderConflict(bag({ reminders }), "default", {})}
        note={reminderNote}
        onChoosePhone={() => {
          const conflict = reminderConflict(bag({ reminders }), "default", {});
          if (conflict) {
            onReminder({ type: "choose-phone", queueId: conflict.id });
          }
        }}
        onChooseServer={() => {
          const conflict = reminderConflict(bag({ reminders }), "default", {});
          if (conflict) {
            onReminder({ type: "choose-server", queueId: conflict.id });
          }
        }}
        onReset={() => onReminder({ type: "reset", scope: "default", ids: {} })}
        onSave={async (form) => {
          const built = bodyFromForm(form);
          if (built.error) {
            return built.error;
          }
          return onReminder({ type: "save", scope: "default", ids: {}, body: built.body });
        }}
        rule={reminders && reminders.defaultRule}
        source={reminders && reminders.defaultRule ? "default" : "none"}
        title="Reminders"
      />
      {profile ? (
        <View>
          <Text style={styles.sectionHeading}>Profile</Text>
          <Field label="Display name" value={displayName} onChange={setDisplayName} />
          <Field label="Username" value={login} onChange={setLogin} />
          {profileError ? <Text style={styles.error}>{profileError}</Text> : null}
          {profileNotice ? <Text style={[styles.message, styles.ok]}>{profileNotice}</Text> : null}
          <PrimaryButton
            label="Save account"
            disabled={busy}
            onPress={async () => {
              setProfileNotice("");
              const failure = await onSaveProfile({ displayName, username: login });
              setProfileError(failure || "");
              if (!failure) {
                setProfileNotice("Saved.");
              }
            }}
          />
          <Text style={styles.sectionHeading}>Notifications</Text>
          <Text style={styles.message}>{PHONE_NOTE} {phoneDelivery(phoneAlert)}</Text>
          {phoneAlert && phoneAlert.subscribeUrl ? (
            <TextButton label="Open in ntfy" onPress={() => Linking.openURL(phoneAlert.subscribeUrl)} />
          ) : null}
          {preferences.map((row) => (
            <View key={row.type} style={styles.issue}>
              <Text style={styles.choiceText}>{row.label}</Text>
              {["email", "phone", "bell"].map((channel) => (
                <View key={channel} style={styles.projectSwitch}>
                  <Text style={styles.choiceText}>
                    {channel === "phone" ? "Phone alert" : channel === "email" ? "Email" : "Bell"}
                  </Text>
                  <Switch
                    accessibilityLabel={`${channel === "phone" ? "Phone alert" : channel === "email" ? "Email" : "Bell"} for ${row.label}`}
                    disabled={busy}
                    onValueChange={() => setPreferences(togglePreference(preferences, row.type, channel))}
                    thumbColor={row[channel] ? "#FFFFFF" : "#8AA0B2"}
                    trackColor={{ false: "#D5E2EC", true: "#0068B0" }}
                    value={row[channel]}
                  />
                </View>
              ))}
            </View>
          ))}
          {preferenceError ? <Text style={styles.error}>{preferenceError}</Text> : null}
          {preferenceNotice ? <Text style={[styles.message, styles.ok]}>{preferenceNotice}</Text> : null}
          <PrimaryButton
            label="Save notifications"
            disabled={busy}
            onPress={async () => {
              setPreferenceNotice("");
              const failure = await onSavePreferences(preferences);
              setPreferenceError(failure || "");
              if (!failure) {
                setPreferenceNotice("Notification preferences saved.");
              }
            }}
          />
          <Text style={styles.sectionHeading}>Password</Text>
          <PasswordField label="Current password" value={currentPassword} onChange={setCurrentPassword} disabled={busy} />
          <PasswordField label="New password" value={nextPassword} onChange={setNextPassword} disabled={busy} />
          <PasswordField label="Confirm password" value={confirmPassword} onChange={setConfirmPassword} disabled={busy} />
          {passwordError ? <Text style={styles.error}>{passwordError}</Text> : null}
          {passwordNotice ? <Text style={[styles.message, styles.ok]}>{passwordNotice}</Text> : null}
          <PrimaryButton
            label="Save password"
            disabled={busy}
            onPress={async () => {
              setPasswordNotice("");
              const failure = await onSavePassword({
                current: currentPassword,
                next: nextPassword,
                confirm: confirmPassword,
              });
              setPasswordError(failure || "");
              if (!failure) {
                setCurrentPassword("");
                setNextPassword("");
                setConfirmPassword("");
                setPasswordNotice("Password saved.");
              }
            }}
          />
          <Text style={styles.sectionHeading}>Devices</Text>
          {tokens.map((token) => {
            const mine = isThisPhone(token, tokenId);
            return (
              <View key={token.id} style={styles.issue}>
                <Text style={styles.issueKey}>{mine ? `This phone · ${token.label}` : token.label}</Text>
                <Text style={styles.issueTitle}>{token.token_prefix}</Text>
                <Text style={styles.issueStatus}>
                  {token.last_used_at ? `Last used ${deviceWhen(token.last_used_at)}` : "Not used yet"}
                </Text>
                <TextButton label="Revoke" onPress={() => onRevoke(token)} disabled={busy} />
              </View>
            );
          })}
          <Pressable
            accessibilityLabel="Log Out"
            accessibilityRole="button"
            disabled={busy}
            onPress={onSignOut}
            style={styles.logOutButton}
          >
            <Text style={styles.logOutButtonText}>Log Out</Text>
          </Pressable>
        </View>
      ) : null}
    </ScrollView>
  );
}

function SignedOut({
  address,
  username,
  password,
  busy,
  message,
  tone,
  onAddressChange,
  onUsername,
  onPassword,
  onCheck,
  onSignIn,
  onForgotPassword,
  onForgotUsername,
}) {
  const [lookup, setLookup] = useState(false);
  const [lookupEmail, setLookupEmail] = useState("");
  return (
    <View>
      <Field
        label="Server address"
        value={address}
        onChange={onAddressChange}
        placeholder="http://192.168.1.122:8000"
        keyboardType="url"
        secure={false}
        disabled={busy}
      />
      <PrimaryButton label="Check" onPress={onCheck} disabled={busy} />
      <Field
        label="Username"
        value={username}
        onChange={onUsername}
        placeholder=""
        keyboardType="default"
        secure={false}
        disabled={busy}
      />
      <PasswordField value={password} onChange={onPassword} disabled={busy} />
      <PrimaryButton label="Sign in" onPress={onSignIn} disabled={busy} />
      <Pressable
        accessibilityRole="button"
        disabled={busy}
        onPress={onForgotPassword}
        style={styles.choice}
      >
        <Text style={styles.choiceText}>Forgot password?</Text>
      </Pressable>
      {lookup ? (
        <View>
          <Field
            label="Email address"
            value={lookupEmail}
            onChange={setLookupEmail}
            placeholder=""
            keyboardType="email-address"
            secure={false}
            disabled={busy}
          />
          <PrimaryButton
            label="Send username"
            onPress={() => onForgotUsername(lookupEmail)}
            disabled={busy}
          />
          <Pressable
            accessibilityRole="button"
            disabled={busy}
            onPress={() => setLookup(false)}
            style={styles.choice}
          >
            <Text style={styles.choiceText}>Back</Text>
          </Pressable>
        </View>
      ) : (
        <Pressable
          accessibilityRole="button"
          disabled={busy}
          onPress={() => setLookup(true)}
          style={styles.choice}
        >
          <Text style={styles.choiceText}>Forgot username?</Text>
        </Pressable>
      )}
      {message ? (
        <Text style={[styles.message, tone === "ok" ? styles.ok : null, tone === "error" ? styles.error : null]}>
          {message}
        </Text>
      ) : null}
    </View>
  );
}

function PasswordField({ label, value, onChange, disabled }) {
  const [revealed, setRevealed] = useState(false);
  const title = label || "Password";
  return (
    <View>
      <Text style={styles.label}>{title}</Text>
      <View style={styles.passwordRow}>
        <TextInput
          accessibilityLabel={title}
          autoCapitalize="none"
          autoCorrect={false}
          editable={!disabled}
          onChangeText={(next) =>
            onChange(revealed ? next : applyPasswordEdit(value, next))
          }
          placeholderTextColor="#8AA0B2"
          secureTextEntry={false}
          style={[styles.input, styles.passwordInput]}
          value={revealed ? value : maskPassword(value)}
        />
        <Pressable
          accessibilityLabel={revealed ? "Hide password" : "Show password"}
          accessibilityRole="button"
          onPress={() => setRevealed((current) => !current)}
          style={styles.reveal}
        >
          <Text style={styles.revealText}>{revealed ? "Hide" : "Show"}</Text>
        </Pressable>
      </View>
    </View>
  );
}

function Field({ label, value, onChange, placeholder, keyboardType, secure, disabled, multiline, onFocus, onBlur }) {
  return (
    <View>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        autoCapitalize={multiline ? "sentences" : "none"}
        autoCorrect={false}
        editable={!disabled}
        keyboardType={keyboardType}
        multiline={Boolean(multiline)}
        onBlur={onBlur}
        onChangeText={onChange}
        onFocus={onFocus}
        placeholder={placeholder}
        placeholderTextColor="#8AA0B2"
        secureTextEntry={secure}
        style={[styles.input, multiline ? styles.multiline : null]}
        value={value}
      />
    </View>
  );
}

function MoneyField({ label, value, onChange, currency }) {
  return (
    <Field
      label={label}
      value={value}
      keyboardType="decimal-pad"
      onBlur={() => onChange(amountForIdle(value, currency))}
      onChange={onChange}
      onFocus={() => onChange(amountForEditing(value, currency))}
    />
  );
}

function PrimaryButton({ label, onPress, disabled }) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [styles.button, pressed && !disabled ? styles.buttonPressed : null]}
    >
      {disabled ? (
        <ActivityIndicator color="#FFFFFF" />
      ) : (
        <Text style={styles.buttonText}>{label}</Text>
      )}
    </Pressable>
  );
}

function Dropdown({ label, value, options, onChange }) {
  const [open, setOpen] = useState(false);
  const selected = options.find((option) => option.id === value);
  return (
    <View>
      <Text style={styles.label}>{label}</Text>
      <Pressable
        accessibilityLabel={label}
        accessibilityRole="button"
        onPress={() => setOpen(true)}
        style={styles.dropdown}
      >
        <Text style={styles.dropdownText}>{selected ? selected.title : ""}</Text>
        <Text style={styles.dropdownChevron}>▾</Text>
      </Pressable>
      <Modal animationType="fade" onRequestClose={() => setOpen(false)} transparent visible={open}>
        <View style={styles.dropdownLayer}>
          <Pressable accessibilityLabel="Close" onPress={() => setOpen(false)} style={styles.dropdownScrim} />
          <View style={styles.dropdownSheet}>
            <Text style={styles.dropdownHeading}>{label}</Text>
            <ScrollView>
              {options.map((option) => {
                const active = option.id === value;
                return (
                  <Pressable
                    key={option.id || "none"}
                    accessibilityRole="button"
                    onPress={() => {
                      onChange(option.id);
                      setOpen(false);
                    }}
                    style={[styles.dropdownOption, active ? styles.dropdownOptionActive : null]}
                  >
                    <Text style={[styles.dropdownOptionText, active ? styles.dropdownOptionTextActive : null]}>
                      {option.title}
                    </Text>
                  </Pressable>
                );
              })}
            </ScrollView>
          </View>
        </View>
      </Modal>
    </View>
  );
}

function LookupField({ label, placeholder, query, options, onChangeText, onPick }) {
  const [focused, setFocused] = useState(false);
  const typed = String(query || "").trim();
  const show = focused && (options.length > 0 || typed.length > 0);
  return (
    <View>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        autoCapitalize="none"
        autoCorrect={false}
        onBlur={() => setFocused(false)}
        onChangeText={onChangeText}
        onFocus={() => setFocused(true)}
        placeholder={placeholder}
        placeholderTextColor="#8AA0B2"
        style={styles.input}
        value={query}
      />
      {show ? (
        <View style={styles.lookupList}>
          {options.length ? options.map((option) => (
            <Pressable
              key={`${option.id}-${option.label}`}
              accessibilityRole="button"
              onPressIn={() => {
                onPick(option);
                setFocused(false);
              }}
              style={styles.lookupOption}
            >
              <Text style={styles.lookupOptionText}>{option.label}</Text>
            </Pressable>
          )) : (
            <Text style={styles.lookupEmpty}>No matches</Text>
          )}
        </View>
      ) : null}
    </View>
  );
}

function DateTimeField({ label, value, onChange }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(() => readWhen(value));

  function openPicker() {
    setDraft(readWhen(value));
    setOpen(true);
  }

  function moveMonth(delta) {
    const next = shiftMonth(draft.year, draft.month, delta);
    const count = new Date(next.year, next.month + 1, 0).getDate();
    setDraft((current) => ({
      ...current,
      year: next.year,
      month: next.month,
      day: Math.min(current.day, count),
    }));
  }

  return (
    <View>
      <Text style={styles.label}>{label}</Text>
      <Pressable accessibilityLabel={label} accessibilityRole="button" onPress={openPicker} style={styles.dropdown}>
        <Text style={value ? styles.dropdownText : styles.dropdownPlaceholder}>
          {value || "Choose a date and time"}
        </Text>
      </Pressable>
      <Modal animationType="fade" onRequestClose={() => setOpen(false)} transparent visible={open}>
        <View style={styles.dropdownLayer}>
          <Pressable accessibilityLabel="Close" onPress={() => setOpen(false)} style={styles.dropdownScrim} />
          <View style={styles.calendarSheet}>
            <View style={styles.calendarHead}>
              <Pressable accessibilityLabel="Previous month" onPress={() => moveMonth(-1)} style={styles.calendarNav}>
                <Text style={styles.calendarNavText}>‹</Text>
              </Pressable>
              <Text style={styles.calendarTitle}>{monthTitle(draft.year, draft.month)}</Text>
              <Pressable accessibilityLabel="Next month" onPress={() => moveMonth(1)} style={styles.calendarNav}>
                <Text style={styles.calendarNavText}>›</Text>
              </Pressable>
            </View>
            <View style={styles.calendarGrid}>
              {CALENDAR_DAYS.map((day) => (
                <Text key={day} style={styles.calendarDow}>{day}</Text>
              ))}
              {monthCells(draft.year, draft.month).map((day, index) => {
                const selected = day === draft.day;
                return (
                  <Pressable
                    key={`${draft.year}-${draft.month}-${index}`}
                    accessibilityLabel={day ? `${monthTitle(draft.year, draft.month)} ${day}` : undefined}
                    disabled={!day}
                    onPress={() => setDraft((current) => ({ ...current, day }))}
                    style={styles.calendarCell}
                  >
                    <Text style={[styles.calendarDay, selected ? styles.calendarDaySelected : null]}>
                      {day || ""}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
            <View style={styles.timeRow}>
              <TimeStep
                label="Hour"
                value={draft.hour}
                onChange={(hour) => setDraft((current) => ({ ...current, hour }))}
                max={23}
              />
              <TimeStep
                label="Minute"
                value={draft.minute}
                onChange={(minute) => setDraft((current) => ({ ...current, minute }))}
                max={59}
              />
            </View>
            <View style={styles.calendarActions}>
              <TextButton label="Clear" onPress={() => { onChange(""); setOpen(false); }} disabled={false} />
              <TextButton label="Cancel" onPress={() => setOpen(false)} disabled={false} />
              <TextButton
                label="Use"
                onPress={() => {
                  onChange(formatWhen(draft));
                  setOpen(false);
                }}
                disabled={false}
              />
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}

function TimeStep({ label, value, onChange, max }) {
  return (
    <View style={styles.timeStep}>
      <Text style={styles.timeLabel}>{label}</Text>
      <View style={styles.timeControls}>
        <Pressable accessibilityLabel={`Decrease ${label}`} onPress={() => onChange(wrapUnit(value - 1, max))} style={styles.timeButton}>
          <Text style={styles.timeButtonText}>−</Text>
        </Pressable>
        <Text style={styles.timeValue}>{String(value).padStart(2, "0")}</Text>
        <Pressable accessibilityLabel={`Increase ${label}`} onPress={() => onChange(wrapUnit(value + 1, max))} style={styles.timeButton}>
          <Text style={styles.timeButtonText}>+</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: "#F4F7FB",
    paddingHorizontal: 24,
    paddingTop: 72,
  },
  shell: {
    backgroundColor: "#F4F7FB",
    flex: 1,
  },
  shellBody: {
    flex: 1,
    paddingHorizontal: 16,
  },
  appBar: {
    alignItems: "center",
    backgroundColor: "#0068B0",
    flexDirection: "row",
    minHeight: TOP_INSET + 56,
    paddingBottom: 10,
    paddingHorizontal: 8,
    paddingTop: TOP_INSET,
  },
  appBarSide: {
    alignItems: "center",
    height: 48,
    justifyContent: "center",
    width: 48,
  },
  appBarIcon: {
    color: "#FFFFFF",
    fontSize: 26,
    fontWeight: "700",
  },
  appBarTitle: {
    color: "#FFFFFF",
    flex: 1,
    fontSize: 18,
    fontWeight: "700",
    marginHorizontal: 8,
  },
  connection: {
    alignItems: "center",
    borderRadius: 16,
    height: 32,
    justifyContent: "center",
    marginRight: 8,
    overflow: "hidden",
    width: 32,
  },
  connectionOnline: {
    backgroundColor: "#2EAE4F",
  },
  connectionOffline: {
    backgroundColor: "#8E949B",
  },
  connectionLocked: {
    backgroundColor: "#C47B00",
  },
  connectionLock: {
    backgroundColor: "#FFFFFF",
    borderRadius: 1,
    bottom: 5,
    height: 6,
    position: "absolute",
    right: 5,
    width: 8,
  },
  connectionShackle: {
    borderColor: "#FFFFFF",
    borderTopLeftRadius: 4,
    borderTopRightRadius: 4,
    borderTopWidth: 2,
    borderLeftWidth: 2,
    borderRightWidth: 2,
    bottom: 10,
    height: 5,
    position: "absolute",
    right: 6,
    width: 6,
  },
  wifiGlyph: {
    alignItems: "center",
    height: 16,
    justifyContent: "flex-end",
    width: 18,
  },
  wifiArc: {
    borderColor: "transparent",
    borderBottomColor: "#FFFFFF",
    borderLeftColor: "#FFFFFF",
    position: "absolute",
    transform: [{ rotate: "-45deg" }],
  },
  wifiArcOuter: {
    borderRadius: 9,
    borderWidth: 2,
    bottom: -3,
    height: 18,
    width: 18,
  },
  wifiArcMiddle: {
    borderRadius: 6,
    borderWidth: 2,
    bottom: -2,
    height: 12,
    width: 12,
  },
  wifiArcInner: {
    borderRadius: 4,
    borderWidth: 2,
    bottom: -1,
    height: 7,
    width: 7,
  },
  wifiDot: {
    backgroundColor: "#FFFFFF",
    borderRadius: 2,
    height: 3,
    width: 3,
  },
  wifiSlash: {
    backgroundColor: "#FFFFFF",
    borderRadius: 1,
    height: 26,
    left: 15,
    position: "absolute",
    top: 3,
    transform: [{ rotate: "45deg" }],
    width: 2,
  },
  bell: {
    alignItems: "center",
    backgroundColor: "#FFFFFF",
    borderRadius: 8,
    height: 32,
    justifyContent: "center",
    marginRight: 8,
    width: 32,
  },
  bellDome: {
    backgroundColor: "#0068B0",
    borderTopLeftRadius: 7,
    borderTopRightRadius: 7,
    height: 9,
    width: 12,
  },
  bellLip: {
    backgroundColor: "#0068B0",
    borderRadius: 1,
    height: 2,
    marginTop: 1,
    width: 16,
  },
  bellDot: {
    backgroundColor: "#0068B0",
    borderColor: "#FFFFFF",
    borderRadius: 5,
    borderWidth: 1.5,
    height: 8,
    position: "absolute",
    right: 1,
    top: 1,
    width: 8,
  },
  noticeUnread: {
    backgroundColor: "#E8F3FB",
    borderColor: "#0068B0",
  },
  avatar: {
    alignItems: "center",
    backgroundColor: "#FFFFFF",
    borderRadius: 16,
    height: 32,
    justifyContent: "center",
    width: 32,
  },
  avatarLarge: {
    alignItems: "center",
    backgroundColor: "#0068B0",
    borderRadius: 28,
    height: 56,
    justifyContent: "center",
    width: 56,
  },
  avatarText: {
    color: "#0068B0",
    fontSize: 13,
    fontWeight: "700",
  },
  avatarTextOnBrand: {
    color: "#FFFFFF",
    fontSize: 18,
  },
  tabBar: {
    backgroundColor: "#FFFFFF",
    borderTopColor: "#E6EEF5",
    borderTopWidth: 1,
    flexDirection: "row",
    paddingBottom: 6,
    paddingTop: 4,
  },
  tab: {
    alignItems: "center",
    flex: 1,
    justifyContent: "center",
    minHeight: 56,
    paddingVertical: 12,
  },
  tabLabel: {
    color: "#8AA0B2",
    fontSize: 16,
    fontWeight: "700",
  },
  tabLabelActive: {
    color: "#0068B0",
  },
  fab: {
    alignItems: "center",
    backgroundColor: "#0068B0",
    borderRadius: 28,
    bottom: 88,
    elevation: 6,
    height: 56,
    justifyContent: "center",
    position: "absolute",
    right: 20,
    width: 56,
  },
  fabText: {
    color: "#FFFFFF",
    fontSize: 32,
    lineHeight: 34,
    fontWeight: "400",
  },
  fabLow: {
    bottom: 24,
  },
  drawerLayer: {
    flex: 1,
  },
  drawerScrim: {
    backgroundColor: "rgba(15, 35, 52, 0.45)",
    left: 0,
    position: "absolute",
    top: 0,
  },
  drawerScrimFill: {
    flex: 1,
  },
  drawer: {
    backgroundColor: "#FFFFFF",
    bottom: 0,
    elevation: 16,
    left: 0,
    paddingTop: TOP_INSET,
    position: "absolute",
    top: 0,
  },
  drawerHead: {
    borderBottomColor: "#E6EEF5",
    borderBottomWidth: 1,
    padding: 20,
  },
  drawerList: {
    flex: 1,
  },
  drawerSettings: {
    borderTopColor: "#E6EEF5",
    borderTopWidth: 1,
  },
  drawerLicense: {
    paddingLeft: 36,
  },
  drawerName: {
    color: "#0062AB",
    fontSize: 18,
    fontWeight: "700",
    marginTop: 12,
  },
  drawerLabel: {
    color: "#5C7A90",
    fontSize: 14,
    marginTop: 2,
  },
  drawerRow: {
    paddingHorizontal: 20,
    paddingVertical: 14,
  },
  drawerRowActive: {
    backgroundColor: "#E8F3FB",
  },
  drawerItem: {
    color: "#0062AB",
    fontSize: 16,
  },
  licenseText: {
    color: "#123044",
    fontSize: 16,
    lineHeight: 24,
  },
  queueDetail: {
    color: "#123044",
    fontSize: 15,
    lineHeight: 22,
    marginTop: 6,
  },
  drawerItemActive: {
    color: "#0068B0",
    fontWeight: "700",
  },
  deleteProject: {
    marginTop: 28,
    paddingVertical: 8,
  },
  drawerSignOut: {
    color: "#9A3412",
    fontSize: 16,
    fontWeight: "700",
  },
  logOutButton: {
    alignItems: "center",
    borderColor: "#9A3412",
    borderRadius: 12,
    borderWidth: 1,
    marginTop: 28,
    minHeight: 48,
    justifyContent: "center",
  },
  logOutButtonText: {
    color: "#9A3412",
    fontSize: 16,
    fontWeight: "700",
  },
  homeActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 12,
    marginTop: 12,
  },
  projectCard: {
    alignItems: "center",
    backgroundColor: "#FFFFFF",
    borderColor: "#E6EEF5",
    borderRadius: 12,
    borderWidth: 1,
    flexDirection: "row",
    marginTop: 12,
    padding: 12,
  },
  projectMark: {
    alignItems: "center",
    borderRadius: 10,
    height: 40,
    justifyContent: "center",
    width: 40,
  },
  projectMarkText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
  projectCardBody: {
    flex: 1,
    marginLeft: 12,
  },
  projectCardName: {
    color: "#123044",
    fontSize: 16,
    fontWeight: "700",
  },
  projectCardMeta: {
    color: "#5C7A90",
    fontSize: 13,
    marginTop: 2,
  },
  chevron: {
    color: "#8AA0B2",
    fontSize: 22,
    fontWeight: "700",
  },
  chip: {
    alignSelf: "flex-start",
    borderRadius: 8,
    marginTop: 6,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  chipopen: {
    backgroundColor: "#E8F3FB",
  },
  chipactive: {
    backgroundColor: "#E5F4F2",
  },
  chipdone: {
    backgroundColor: "#E7F6EE",
  },
  chipblocked: {
    backgroundColor: "#FDECEC",
  },
  chipText: {
    fontSize: 11,
    fontWeight: "700",
  },
  chipTextopen: {
    color: "#0068B0",
  },
  chipTextactive: {
    color: "#0F7A73",
  },
  chipTextdone: {
    color: "#0F7A73",
  },
  chipTextblocked: {
    color: "#9A3412",
  },
  fieldRow: {
    borderBottomColor: "#E6EEF5",
    borderBottomWidth: 1,
    flexDirection: "row",
    justifyContent: "space-between",
    paddingVertical: 12,
  },
  fieldValue: {
    color: "#123044",
    flex: 1,
    fontSize: 15,
    textAlign: "right",
  },
  work: {
    flex: 1,
  },
  workContent: {
    paddingBottom: 112,
    paddingTop: 8,
  },
  toolbar: {
    marginBottom: 8,
  },
  toolbarActions: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 16,
    marginTop: 8,
  },
  chartBlock: {
    marginTop: 8,
    marginBottom: 8,
  },
  pieRow: {
    width: 140,
    height: 140,
    alignSelf: "center",
    marginBottom: 8,
  },
  pieDot: {
    position: "absolute",
    width: 16,
    height: 16,
    borderRadius: 8,
    left: 62,
    top: 62,
  },
  barRow: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 8,
    minHeight: 120,
  },
  barGroup: {
    flex: 1,
    alignItems: "center",
  },
  barStack: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 2,
    height: 96,
  },
  bar: {
    width: 10,
    borderRadius: 2,
  },
  lineBlock: {
    marginBottom: 8,
  },
  lineRow: {
    flexDirection: "row",
    alignItems: "flex-end",
    minHeight: 96,
  },
  linePoint: {
    flex: 1,
    alignItems: "center",
  },
  lineDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  chartLegend: {
    color: "#0062AB",
    marginTop: 2,
  },
  chartTick: {
    color: "#0062AB",
    fontSize: 11,
    marginTop: 4,
  },
  signedIn: {
    color: "#0062AB",
    fontSize: 16,
  },
  textButton: {
    color: "#0068B0",
    fontSize: 16,
    fontWeight: "700",
  },
  seeMore: {
    marginTop: 8,
  },
  project: {
    backgroundColor: "#FFFFFF",
    borderColor: "#E6EEF5",
    borderRadius: 12,
    borderWidth: 1,
    marginTop: 12,
    padding: 12,
  },
  projectName: {
    color: "#0068B0",
    fontSize: 18,
    fontWeight: "700",
  },
  sprintName: {
    color: "#0062AB",
    fontSize: 15,
    marginTop: 4,
  },
  boardRow: {
    marginTop: 12,
  },
  boardColumn: {
    backgroundColor: "#E8EEF4",
    borderRadius: 12,
    marginRight: 12,
    padding: 8,
    width: 260,
  },
  issue: {
    backgroundColor: "#FFFFFF",
    borderColor: "#E6EEF5",
    borderRadius: 12,
    borderWidth: 1,
    marginTop: 8,
    paddingHorizontal: 12,
    paddingVertical: 12,
  },
  issueKey: {
    color: "#0068B0",
    fontSize: 14,
    fontWeight: "700",
  },
  issueTitle: {
    color: "#0062AB",
    fontSize: 16,
    marginTop: 2,
  },
  issueStatus: {
    color: "#0F7A73",
    fontSize: 14,
    marginTop: 4,
  },
  calendarWeek: {
    flexDirection: "row",
    alignItems: "stretch",
  },
  calendarWeekday: {
    color: "#0062AB",
    flex: 1,
    fontSize: 12,
    fontWeight: "700",
    textAlign: "center",
  },
  calendarDay: {
    borderColor: "#D6E6F2",
    borderWidth: 1,
    flex: 1,
    minHeight: 72,
    padding: 2,
  },
  calendarMuted: {
    opacity: 0.45,
  },
  calendarToday: {
    backgroundColor: "#E8F3FB",
  },
  calendarDate: {
    color: "#0062AB",
    fontSize: 12,
    fontWeight: "700",
  },
  calendarChip: {
    fontSize: 10,
    fontWeight: "700",
  },
  calendarStatus: {
    color: "#0F7A73",
    fontSize: 9,
  },
  pending: {
    color: "#9A3412",
    fontSize: 14,
    fontWeight: "700",
    marginTop: 4,
  },
  projectSwitch: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
    paddingVertical: 8,
  },
  conflict: {
    borderColor: "#9A3412",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 12,
    padding: 12,
  },
  conflictField: {
    color: "#9A3412",
    fontSize: 15,
    fontWeight: "700",
    marginTop: 10,
  },
  conflictLine: {
    color: "#123044",
    fontSize: 15,
    lineHeight: 22,
    marginTop: 2,
  },
  detailTitle: {
    color: "#0062AB",
    fontSize: 22,
    fontWeight: "700",
    marginBottom: 8,
    marginTop: 4,
  },
  detailLine: {
    color: "#0062AB",
    fontSize: 16,
    marginTop: 6,
  },
  detailLabel: {
    color: "#5C7A90",
    fontSize: 15,
    fontWeight: "700",
    marginRight: 12,
  },
  sectionHeading: {
    color: "#0068B0",
    fontSize: 18,
    fontWeight: "700",
    marginTop: 20,
  },
  body: {
    color: "#0062AB",
    fontSize: 16,
    marginTop: 8,
  },
  markdownHeading: {
    color: "#0068B0",
    fontSize: 18,
    fontWeight: "700",
    marginTop: 12,
  },
  bold: {
    fontWeight: "700",
  },
  italic: {
    fontStyle: "italic",
  },
  inlineCode: {
    fontFamily: "monospace",
  },
  codeBlock: {
    backgroundColor: "#F3F7FB",
    color: "#0062AB",
    fontFamily: "monospace",
    fontSize: 14,
    marginTop: 8,
    padding: 12,
  },
  historyLine: {
    color: "#0062AB",
    fontSize: 15,
    marginTop: 8,
  },
  title: {
    color: "#0068B0",
    fontSize: 40,
    fontWeight: "700",
    marginBottom: 32,
  },
  label: {
    color: "#0062AB",
    fontSize: 16,
    marginBottom: 8,
    marginTop: 16,
  },
  input: {
    backgroundColor: "#FFFFFF",
    borderColor: "#D6E4EF",
    borderRadius: 12,
    borderWidth: 1,
    color: "#123044",
    fontSize: 16,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  dropdown: {
    alignItems: "center",
    backgroundColor: "#FFFFFF",
    borderColor: "#D6E4EF",
    borderRadius: 12,
    borderWidth: 1,
    flexDirection: "row",
    justifyContent: "space-between",
    minHeight: 48,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  dropdownText: {
    color: "#123044",
    flex: 1,
    fontSize: 16,
  },
  dropdownPlaceholder: {
    color: "#8AA0B2",
    flex: 1,
    fontSize: 16,
  },
  dropdownChevron: {
    color: "#0068B0",
    fontSize: 16,
    marginLeft: 8,
  },
  dropdownLayer: {
    flex: 1,
    justifyContent: "center",
  },
  dropdownScrim: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: "rgba(15, 35, 52, 0.45)",
  },
  dropdownSheet: {
    backgroundColor: "#FFFFFF",
    borderRadius: 16,
    elevation: 8,
    marginHorizontal: 24,
    maxHeight: 420,
    paddingVertical: 8,
  },
  dropdownHeading: {
    color: "#0062AB",
    fontSize: 16,
    fontWeight: "700",
    paddingHorizontal: 16,
    paddingVertical: 10,
  },
  dropdownOption: {
    paddingHorizontal: 16,
    paddingVertical: 14,
  },
  dropdownOptionActive: {
    backgroundColor: "#E8F3FB",
  },
  dropdownOptionText: {
    color: "#123044",
    fontSize: 16,
  },
  dropdownOptionTextActive: {
    color: "#0068B0",
    fontWeight: "700",
  },
  lookupList: {
    backgroundColor: "#FFFFFF",
    borderColor: "#D6E4EF",
    borderRadius: 12,
    borderWidth: 1,
    marginTop: 4,
  },
  lookupOption: {
    paddingHorizontal: 12,
    paddingVertical: 12,
  },
  lookupOptionText: {
    color: "#123044",
    fontSize: 16,
  },
  lookupEmpty: {
    color: "#8AA0B2",
    fontSize: 16,
    paddingHorizontal: 12,
    paddingVertical: 12,
  },
  calendarSheet: {
    backgroundColor: "#FFFFFF",
    borderRadius: 16,
    elevation: 8,
    marginHorizontal: 16,
    padding: 16,
  },
  calendarHead: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
  },
  calendarTitle: {
    color: "#123044",
    fontSize: 18,
    fontWeight: "700",
  },
  calendarNav: {
    alignItems: "center",
    height: 40,
    justifyContent: "center",
    width: 40,
  },
  calendarNavText: {
    color: "#0068B0",
    fontSize: 28,
    fontWeight: "700",
  },
  calendarGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    marginTop: 8,
  },
  calendarDow: {
    color: "#0062AB",
    fontSize: 12,
    fontWeight: "700",
    textAlign: "center",
    width: "14.28%",
  },
  calendarCell: {
    alignItems: "center",
    height: 40,
    justifyContent: "center",
    width: "14.28%",
  },
  calendarDay: {
    color: "#123044",
    fontSize: 16,
  },
  calendarDaySelected: {
    backgroundColor: "#0068B0",
    borderRadius: 16,
    color: "#FFFFFF",
    overflow: "hidden",
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  timeRow: {
    flexDirection: "row",
    justifyContent: "space-around",
    marginTop: 8,
  },
  timeStep: {
    alignItems: "center",
  },
  timeLabel: {
    color: "#0062AB",
    fontSize: 14,
  },
  timeControls: {
    alignItems: "center",
    flexDirection: "row",
    marginTop: 4,
  },
  timeButton: {
    alignItems: "center",
    height: 40,
    justifyContent: "center",
    width: 40,
  },
  timeButtonText: {
    color: "#0068B0",
    fontSize: 24,
    fontWeight: "700",
  },
  timeValue: {
    color: "#123044",
    fontSize: 20,
    fontVariant: ["tabular-nums"],
    minWidth: 36,
    textAlign: "center",
  },
  calendarActions: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginTop: 12,
  },
  multiline: {
    minHeight: 96,
    textAlignVertical: "top",
  },
  passwordRow: {
    alignItems: "center",
    flexDirection: "row",
  },
  passwordInput: {
    flex: 1,
  },
  reveal: {
    marginLeft: 12,
    paddingVertical: 10,
  },
  revealText: {
    color: "#0068B0",
    fontSize: 16,
    fontWeight: "700",
  },
  button: {
    alignItems: "center",
    backgroundColor: "#0068B0",
    borderRadius: 12,
    marginTop: 16,
    minHeight: 48,
    justifyContent: "center",
  },
  buttonPressed: {
    backgroundColor: "#0062AB",
  },
  buttonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
  message: {
    color: "#0062AB",
    fontSize: 16,
    marginTop: 20,
  },
  ok: {
    color: "#0F7A73",
  },
  error: {
    color: "#9A3412",
  },
  choice: {
    paddingVertical: 8,
  },
  choiceText: {
    color: "#0062AB",
    fontSize: 16,
  },
  ganttChart: {
    flexDirection: "row",
    marginTop: 12,
  },
  ganttLabels: {
    width: 132,
  },
  ganttLabelHead: {
    height: 36,
  },
  ganttLabel: {
    height: 48,
    justifyContent: "center",
    paddingRight: 8,
  },
  ganttKey: {
    fontSize: 12,
    fontWeight: "700",
  },
  ganttTitle: {
    color: "#16324F",
    fontSize: 12,
  },
  ganttStatus: {
    color: "#0F7A73",
    fontSize: 11,
  },
  ganttHead: {
    flexDirection: "row",
    height: 36,
  },
  ganttHeadCell: {
    alignItems: "center",
    justifyContent: "center",
  },
  ganttHeadMark: {
    color: "#0062AB",
    fontSize: 11,
    fontWeight: "700",
  },
  ganttHeadDow: {
    color: "#0062AB",
    fontSize: 10,
  },
  ganttTrack: {
    position: "relative",
  },
  ganttToday: {
    backgroundColor: "#E8F3FB",
    position: "absolute",
    top: 0,
  },
  ganttBar: {
    height: 16,
    position: "absolute",
    top: 16,
  },
  ganttLinks: {
    bottom: 0,
    left: 0,
    position: "absolute",
    right: 0,
    top: 0,
  },
  ganttSegmentX: {
    backgroundColor: "#0062AB",
    height: 2,
    position: "absolute",
  },
  ganttSegmentY: {
    backgroundColor: "#0062AB",
    position: "absolute",
    width: 2,
  },
  ganttSegmentDashed: {
    backgroundColor: "transparent",
    borderStyle: "dashed",
    borderTopColor: "#5B8FB8",
    borderTopWidth: 2,
    height: 0,
  },
  ganttSegmentDashedY: {
    backgroundColor: "transparent",
    borderLeftColor: "#5B8FB8",
    borderLeftWidth: 2,
    borderStyle: "dashed",
    width: 0,
  },
  ganttLegend: {
    color: "#0062AB",
    fontSize: 14,
    marginTop: 8,
  },
  ganttLinkText: {
    color: "#16324F",
    fontSize: 14,
    marginTop: 4,
  },
  wbsLine: {
    marginTop: 8,
    padding: 8,
    backgroundColor: "#F4F7FB",
    borderLeftWidth: 4,
    borderLeftColor: "#0068B0",
  },
  wbsRow: {
    flexDirection: "row",
    alignItems: "flex-start",
  },
  wbsBranch: {
    alignItems: "center",
    paddingTop: 12,
    paddingHorizontal: 6,
  },
  wbsNode: {
    width: 160,
    padding: 8,
    backgroundColor: "#F4F7FB",
    borderWidth: 1,
    borderColor: "#D5DEE8",
    borderLeftWidth: 4,
    borderLeftColor: "#0068B0",
  },
  wbsCode: {
    color: "#0062AB",
    fontSize: 12,
  },
  wbsKey: {
    color: "#16324F",
    fontSize: 14,
    fontWeight: "600",
  },
  wbsTitle: {
    color: "#16324F",
    fontSize: 14,
  },
  wbsFact: {
    color: "#0062AB",
    fontSize: 12,
    marginTop: 2,
  },
});
