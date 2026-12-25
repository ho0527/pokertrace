from django.contrib import admin
from django.urls import path,include,re_path

from . import batch
from . import club
from . import contact
from . import follow
from . import gto
from . import hand
from . import notification
from . import preflopsolver
from . import seating
from . import series
from . import session
from . import sessionplayer
from . import staff
from . import staffwork
from . import structureparse
from . import swagger
from . import table
from . import timer
from . import type
from . import user
from . import usernote
from . import venue
# from . import connect

urlpatterns=[
    re_path(r"^swagger/$",swagger.swaggerui,name="swaggerui"),
    re_path(r"^swagger.json$",swagger.openapijson,name="openapijson"),

    re_path(r"^signincheck$",user.signincheck,name="signincheck"),

    re_path(r"^signin$",user.signin,name="signin"),
    re_path(r"^signup$",user.signup,name="signup"),
    re_path(r"^signout$",user.signout,name="signout"),

    re_path(r"^newcontactmessage$",contact.newcontactmessage,name="newcontactmessage"),
    re_path(r"^getcontactmessages$",contact.getcontactmessages,name="getcontactmessages"),
    re_path(r"^editcontactmessage/(?P<messageid>[^/]+)$",contact.editcontactmessage,name="editcontactmessage"),
    re_path(r"^replycontactmessage/(?P<messageid>[^/]+)$",contact.replycontactmessage,name="replycontactmessage"),

    re_path(r"^getuser$",user.getuser,name="getuser"),
    re_path(r"^checkmyplayerid$",user.checkmyplayerid,name="checkmyplayerid"),
    re_path(r"^editmyplayerid$",user.editmyplayerid,name="editmyplayerid"),
    re_path(r"^getusernotelist$",usernote.getusernotelist,name="getusernotelist"),
    re_path(r"^getmyusernotelist$",usernote.getmyusernotelist,name="getmyusernotelist"),
    re_path(r"^editusernote/(?P<targetuserid>[^/]+)$",usernote.editusernote,name="editusernote"),
    re_path(r"^searchusers$",user.searchusers,name="searchusers"),
    re_path(r"^getuserreport$",user.getuserreport,name="getuserreport"),
    re_path(r"^edituserlanguage$",user.edituserlanguage,name="edituserlang"),
    re_path(r"^edituserchipcolors$",user.edituserchipcolors,name="edituserchipcolors"),
    re_path(r"^editusercarddeck$",user.editusercarddeck,name="editusercarddeck"),
    re_path(r"^edituserpotmainside$",user.edituserpotmainside,name="edituserpotmainside"),
    re_path(r"^editusercardfacemode$",user.editusercardfacemode,name="editusercardfacemode"),
    re_path(r"^edituserdisplaydefault$",user.edituserdisplaydefault,name="edituserdisplaydefault"),
    re_path(r"^edituserchipset$",user.edituserchipset,name="edituserchipset"),
    re_path(r"^gettoolfavorite$",user.gettoolfavorite,name="gettoolfavorite"),
    re_path(r"^edittoolfavorite$",user.edittoolfavorite,name="edittoolfavorite"),

    re_path(r"^getuserlist$",user.getuserlist,name="getuserlist"),
    re_path(r"^blockuser/(?P<userid>[^/]+)$",user.blockuser,name="blockuser"),
    re_path(r"^banuser/(?P<userid>[^/]+)$",user.banuser,name="banuser"),
    re_path(r"^unbanuser/(?P<userid>[^/]+)$",user.unbanuser,name="unbanuser"),
    re_path(r"^edituser$",user.edituser,name="edituser"),
    re_path(r"^edituserpermission/(?P<userid>[^/]+)$",user.edituserpermission,name="edituserpermission"),
    re_path(r"^deleteuser/(?P<userid>[^/]+)$",user.deleteuser,name="deleteuser"),
    re_path(r"^deleteuseraccount$",user.deleteuseraccount,name="deleteuseraccount"),
    re_path(r"^getauditlog$",user.getauditlog,name="getauditlog"),
    re_path(r"^getapilog$",user.getapilog,name="getapilog"),

    # gettype / newtype / edittype / deletetype 已於 2026-08-06 移除（TASK-104）：
    # 它們操作的 "type" 表不存在也從來沒存在過，是 session 的前身殘骸。理由見 type.py 檔頭。
    re_path(r"^gettypelist$",type.gettypelist,name="gettypelist"),
    re_path(r"^getgametypesettinglist$",type.getgametypesettinglist,name="getgametypesettinglist"),
    re_path(r"^savegametypesetting$",type.savegametypesetting,name="savegametypesetting"),
    re_path(r"^deletegametypesetting/(?P<gametypeid>[^/]+)$",type.deletegametypesetting,name="deletegametypesetting"),

    re_path(r"^getsessionlist$",session.getsessionlist,name="getsessionlist"),
    re_path(r"^getsession/(?P<sessionid>[^/]+)$",session.getsession,name="getsession"),
    re_path(r"^newsession$",session.newsession,name="newsession"),
    re_path(r"^copysession/(?P<sessionid>[^/]+)$",session.copysession,name="copysession"),
    re_path(r"^editsession/(?P<sessionid>[^/]+)$",session.editsession,name="editsession"),
    re_path(r"^editsessionsettings/(?P<sessionid>[^/]+)$",session.editsessionsettings,name="editsessionsettings"),
    re_path(r"^editsessionresult/(?P<sessionid>[^/]+)$",session.editsessionresult,name="editsessionresult"),
    re_path(r"^searchsessionrelations/(?P<sessionid>[^/]+)$",session.searchsessionrelations,name="searchsessionrelations"),
    re_path(r"^editsessionrelations/(?P<sessionid>[^/]+)$",session.editsessionrelations,name="editsessionrelations"),
    re_path(r"^deletesession/(?P<sessionid>[^/]+)$",session.deletesession,name="deletesession"),

    re_path(r"^getserieslist$",series.getserieslist,name="getserieslist"),
    re_path(r"^getseries/(?P<seriesid>[^/]+)$",series.getseries,name="getseries"),
    re_path(r"^newseries$",series.newseries,name="newseries"),
    re_path(r"^editseries/(?P<seriesid>[^/]+)$",series.editseries,name="editseries"),
    re_path(r"^deleteseries/(?P<seriesid>[^/]+)$",series.deleteseries,name="deleteseries"),
    re_path(r"^editseriessessions/(?P<seriesid>[^/]+)$",series.editseriessessions,name="editseriessessions"),
    re_path(r"^getseriesleaderboard/(?P<seriesid>[^/]+)$",series.getseriesleaderboard,name="getseriesleaderboard"),

    re_path(r"^batchcreatesessions$",batch.batchcreatesessions,name="batchcreatesessions"),

    re_path(r"^getclublist$",club.getclublist,name="getclublist"),
    re_path(r"^editcluborder$",club.editcluborder,name="editcluborder"),
    re_path(r"^newclub$",club.newclub,name="newclub"),
    re_path(r"^editclub/(?P<clubid>[^/]+)$",club.editclub,name="editclub"),
    re_path(r"^editclubnote/(?P<clubid>[^/]+)$",club.editclubnote,name="editclubnote"),
    re_path(r"^deleteclub/(?P<clubid>[^/]+)$",club.deleteclub,name="deleteclub"),

    re_path(r"^getfollowtargetlist$",follow.getfollowtargetlist,name="getfollowtargetlist"),
    re_path(r"^getfollowlist$",follow.getfollowlist,name="getfollowlist"),
    re_path(r"^newfollow$",follow.newfollow,name="newfollow"),
    re_path(r"^editfollow/(?P<followuserid>[^/]+)$",follow.editfollow,name="editfollow"),
    re_path(r"^deletefollow/(?P<followuserid>[^/]+)$",follow.deletefollow,name="deletefollow"),

    re_path(r"^gettablelist/(?P<sessionid>[^/]+)$",table.gettablelist,name="gettablelist"),
    re_path(r"^getsessiontableboard/(?P<sessionid>[^/]+)$",table.getsessiontableboard,name="getsessiontableboard"),
    re_path(r"^getnotificationlist$",notification.getnotificationlist,name="getnotificationlist"),
    re_path(r"^getnotificationunreadcount$",notification.getnotificationunreadcount,name="getnotificationunreadcount"),
    re_path(r"^readnotification/(?P<notificationid>[^/]+)$",notification.readnotification,name="readnotification"),
    re_path(r"^readallnotification$",notification.readallnotification,name="readallnotification"),
    re_path(r"^deletenotification/(?P<notificationid>[^/]+)$",notification.deletenotification,name="deletenotification"),
    re_path(r"^getpushstatus$",notification.getpushstatus,name="getpushstatus"),
    re_path(r"^savepushsubscription$",notification.savepushsubscription,name="savepushsubscription"),
    re_path(r"^deletepushsubscription$",notification.deletepushsubscription,name="deletepushsubscription"),
    re_path(r"^testpushnotification$",notification.testpushnotification,name="testpushnotification"),
    re_path(r"^gettable/(?P<tableid>[^/]+)$",table.gettable,name="gettable"),
    re_path(r"^newtable/(?P<sessionid>[^/]+)$",table.newtable,name="newtable"),
    re_path(r"^edittable/(?P<tableid>[^/]+)$",table.edittable,name="edittable"),
    re_path(r"^edittablesetting/(?P<tableid>[^/]+)$",table.edittablesetting,name="edittablesetting"),
    re_path(r"^savetableplayers/(?P<tableid>[^/]+)$",table.savetableplayers,name="savetableplayers"),
    re_path(r"^eliminatetableplayer/(?P<tableid>[^/]+)$",table.eliminatetableplayer,name="eliminatetableplayer"),
    re_path(r"^movetableplayer/(?P<tableid>[^/]+)$",table.movetableplayer,name="movetableplayer"),
    re_path(r"^mergetableplayers/(?P<tableid>[^/]+)$",table.mergetableplayers,name="mergetableplayers"),
    re_path(r"^closetable/(?P<tableid>[^/]+)$",table.closetable,name="closetable"),
    re_path(r"^deletetable/(?P<tableid>[^/]+)$",table.deletetable,name="deletetable"),

    re_path(r"^newseating/(?P<tableid>[^/]+)/(?P<seatno>[^/]+)$",seating.newseating,name="newseating"),
    re_path(r"^deleteseating/(?P<seatingid>[^/]+)$",seating.deleteseating,name="deleteseating"),

    re_path(r"^gethandcontext/(?P<tableid>[^/]+)$",hand.gethandcontext,name="gethandcontext"),
    re_path(r"^gettimebank/(?P<tableid>[^/]+)$",hand.gettimebank,name="gettimebank"),
    re_path(r"^gethandlist/(?P<tableid>[^/]+)$",hand.gethandlist,name="gethandlist"),
    re_path(r"^getsessionhandlist/(?P<sessionid>[^/]+)$",hand.getsessionhandlist,name="getsessionhandlist"),
    re_path(r"^getbroadcasthandlist/(?P<sessionid>[^/]+)$",hand.getbroadcasthandlist,name="getbroadcasthandlist"),
    re_path(r"^getbroadcastcontrol/(?P<sessionid>[^/]+)$",hand.getbroadcastcontrol,name="getbroadcastcontrol"),
    re_path(r"^broadcastrelease/(?P<sessionid>[^/]+)$",hand.broadcastrelease,name="broadcastrelease"),
    re_path(r"^getsessionchips/(?P<sessionid>[^/]+)$",hand.getsessionchips,name="getsessionchips"),
    re_path(r"^gethand/(?P<handid>[^/]+)$",hand.gethand,name="gethand"),
    re_path(r"^solvehandwinner$",hand.solvehandwinner,name="solvehandwinner"),
    re_path(r"^equity$",hand.equity,name="equity"),
    re_path(r"^solveflop$",gto.solveflop,name="solveflop"),
    re_path(r"^solvepreflopspot$",gto.solvepreflopspot,name="solvepreflopspot"),
    re_path(r"^solvenextstreet$",gto.solvenextstreet,name="solvenextstreet"),
    re_path(r"^solvemultiway$",gto.solvemultiway,name="solvemultiway"),
    re_path(r"^queuepreflopsolve$",preflopsolver.queuepreflopsolve,name="queuepreflopsolve"),
    re_path(r"^cancelpreflopsolve/(?P<jobid>[a-f0-9]{32})$",preflopsolver.cancelpreflopsolve,name="cancelpreflopsolve"),
    re_path(r"^resumepreflopsolve/(?P<jobid>[a-f0-9]{32})$",preflopsolver.resumepreflopsolve,name="resumepreflopsolve"),
    re_path(r"^getpreflopsolve/(?P<jobid>[a-f0-9]{32})$",preflopsolver.getpreflopsolve,name="getpreflopsolve"),
    re_path(r"^newhand/(?P<tableid>[^/]+)$",hand.newhand,name="newhand"),
    re_path(r"^editmyhandcard/(?P<handid>[^/]+)$",hand.editmyhandcard,name="editmyhandcard"),
    re_path(r"^edithand/(?P<handid>[^/]+)$",hand.edithand,name="edithand"),
    re_path(r"^savetimebank/(?P<tableid>[^/]+)$",hand.savetimebank,name="savetimebank"),
    re_path(r"^deletehand/(?P<handid>[^/]+)$",hand.deletehand,name="deletehand"),

    re_path(r"^getstafflist$",staff.getstafflist,name="getstafflist"),
    re_path(r"^newstaff$",staff.newstaff,name="newstaff"),
    re_path(r"^deletestaff/(?P<staffid>[^/]+)$",staff.deletestaff,name="deletestaff"),
    re_path(r"^verifystaff/(?P<verifytoken>[^/]+)$",staff.verifystaff,name="verifystaff"),
    re_path(r"^getsessionstafflist/(?P<sessionid>[^/]+)$",staff.getsessionstafflist,name="getsessionstafflist"),
    re_path(r"^newstaff/(?P<sessionid>[^/]+)$",staff.newsessionstaff,name="newsessionstaff"),
    re_path(r"^deletesessionstaff/(?P<sessionstaffid>[^/]+)$",staff.deletesessionstaff,name="deletesessionstaff"),

    re_path(r"^startstaffshift$",staffwork.startstaffshift,name="startstaffshift"),
    re_path(r"^breakstaffshift$",staffwork.breakstaffshift,name="breakstaffshift"),
    re_path(r"^resumestaffshift$",staffwork.resumestaffshift,name="resumestaffshift"),
    re_path(r"^endstaffshift$",staffwork.endstaffshift,name="endstaffshift"),
    re_path(r"^getstaffshiftstatus$",staffwork.getstaffshiftstatus,name="getstaffshiftstatus"),
    re_path(r"^getstaffworkstatus/(?P<sessionid>[^/]+)$",staffwork.getstaffworkstatus,name="getstaffworkstatus"),
    re_path(r"^assignstafftable/(?P<tableid>[^/]+)$",staffwork.assignstafftable,name="assignstafftable"),
    re_path(r"^releasestafftable/(?P<tablestaffid>[^/]+)$",staffwork.releasestafftable,name="releasestafftable"),
    re_path(r"^getsessionstaffwork/(?P<sessionid>[^/]+)$",staffwork.getsessionstaffwork,name="getsessionstaffwork"),
    re_path(r"^getstaffworkreport$",staffwork.getstaffworkreport,name="getstaffworkreport"),
    re_path(r"^editstaffworklog/(?P<worklogid>[^/]+)$",staffwork.editstaffworklog,name="editstaffworklog"),
    re_path(r"^deletestaffworklog/(?P<worklogid>[^/]+)$",staffwork.deletestaffworklog,name="deletestaffworklog"),
    re_path(r"^editstaffrate/(?P<staffid>[^/]+)$",staffwork.editstaffrate,name="editstaffrate"),
    re_path(r"^editsessionstaffrate/(?P<sessionstaffid>[^/]+)$",staffwork.editsessionstaffrate,name="editsessionstaffrate"),

    re_path(r"^getvenuelist$",venue.getvenuelist,name="getvenuelist"),
    re_path(r"^getvenueboard/(?P<clubid>[^/]+)$",venue.getvenueboard,name="getvenueboard"),
    re_path(r"^getclubtablelist/(?P<clubid>[^/]+)$",venue.getclubtablelist,name="getclubtablelist"),
    re_path(r"^newclubtable/(?P<clubid>[^/]+)$",venue.newclubtable,name="newclubtable"),
    re_path(r"^editclubtable/(?P<clubtableid>[^/]+)$",venue.editclubtable,name="editclubtable"),
    re_path(r"^deleteclubtable/(?P<clubtableid>[^/]+)$",venue.deleteclubtable,name="deleteclubtable"),
    re_path(r"^addclubtable/(?P<sessionid>[^/]+)$",venue.addclubtable,name="addclubtable"),
    re_path(r"^lockseat/(?P<tableid>[^/]+)$",venue.lockseat,name="lockseat"),
    re_path(r"^returntableplayer/(?P<tableid>[^/]+)$",venue.returntableplayer,name="returntableplayer"),
    re_path(r"^editclubsetting/(?P<clubid>[^/]+)$",venue.editclubsetting,name="editclubsetting"),
    re_path(r"^getdealercontrol$",venue.getdealercontrol,name="getdealercontrol"),
    re_path(r"^checkpunchrange$",venue.checkpunchrange,name="checkpunchrange"),
    re_path(r"^requeststaff$",venue.requeststaff,name="requeststaff"),

    re_path(r"^parsestructure$",structureparse.parsestructure,name="parsestructure"),

    re_path(r"^gettimer/(?P<sessionid>[^/]+)$",timer.gettimer,name="gettimer"),
    re_path(r"^savetimer/(?P<sessionid>[^/]+)$",timer.savetimer,name="savetimer"),
    re_path(r"^gettimerplayers/(?P<sessionid>[^/]+)$",timer.gettimerplayers,name="gettimerplayers"),
    re_path(r"^updatetimerplaces/(?P<sessionid>[^/]+)$",timer.updatetimerplaces,name="updatetimerplaces"),
    re_path(r"^edittimerplayer/(?P<sessionid>[^/]+)/(?P<timerplayerid>[^/]+)$",timer.edittimerplayer,name="edittimerplayer"),

    re_path(r"^registersession/(?P<sessionid>[^/]+)$",sessionplayer.registersession,name="registersession"),
    re_path(r"^unregistersession/(?P<sessionid>[^/]+)$",sessionplayer.unregistersession,name="unregistersession"),
    re_path(r"^getsessionregistrationlist/(?P<sessionid>[^/]+)$",sessionplayer.getsessionregistrationlist,name="getsessionregistrationlist"),
    re_path(r"^getcheckininfo/(?P<sessionplayerid>[^/]+)$",sessionplayer.getcheckininfo,name="getcheckininfo"),
    re_path(r"^getcheckininfobyentry/(?P<sessionid>[^/]+)/(?P<entryno>[^/]+)$",sessionplayer.getcheckininfobyentry,name="getcheckininfobyentry"),
    # re_path(r"^getsessionregistrations/(?P<sessionid>[^/]+)$",sessionplayer.getsessionregistrations,name="getsessionregistrations"),
    re_path(r"^registersessionplayer/(?P<sessionid>[^/]+)$",sessionplayer.registersessionplayer,name="registersessionplayer"),
    re_path(r"^advancesessionplayer/(?P<sessionplayerid>[^/]+)$",sessionplayer.advancesessionplayer,name="advancesessionplayer"),
    re_path(r"^confirmsessionplayer/(?P<sessionplayerid>[^/]+)$",sessionplayer.confirmsessionplayer,name="confirmsessionplayer"),
    re_path(r"^rebuysessionplayer/(?P<sessionplayerid>[^/]+)$",sessionplayer.rebuysessionplayer,name="rebuysessionplayer"),
    re_path(r"^cancelsessionplayer/(?P<sessionplayerid>[^/]+)$",sessionplayer.cancelsessionplayer,name="cancelsessionplayer"),
    re_path(r"^editsessionplayernote/(?P<sessionplayerid>[^/]+)$",sessionplayer.editsessionplayernote,name="editsessionplayernote"),
    re_path(r"^editsessionplayerfinance/(?P<sessionplayerid>[^/]+)$",sessionplayer.editsessionplayerfinance,name="editsessionplayerfinance"),
    re_path(r"^applysessionplayericm/(?P<sessionid>[^/]+)$",sessionplayer.applysessionplayericm,name="applysessionplayericm"),
    re_path(r"^editsessionplayerseat/(?P<sessionplayerid>[^/]+)$",sessionplayer.editsessionplayerseat,name="editsessionplayerseat"),
    re_path(r"^randomizesessionplayerseats/(?P<sessionid>[^/]+)$",sessionplayer.randomizesessionplayerseats,name="randomizesessionplayerseats"),
]
