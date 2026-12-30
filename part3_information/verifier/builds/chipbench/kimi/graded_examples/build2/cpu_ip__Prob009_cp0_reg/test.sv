`timescale 1ns/1ps
module tb;
reg clk=0,rst,we_i;reg[4:0]waddr_i,raddr_i;reg[31:0]data_i,excepttype_i,current_inst_addr_i;reg[5:0]int_i;reg is_in_delayslot_i;
wire[31:0]data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;
wire[31:0]rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o;wire timer_int_o,rtimer;
integer errors=0,samples=0,i;reg[4:0]addrs[0:6];
always #5 clk=~clk;
TopModule dut(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o);
RefModule refm(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer);
task check;begin #1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o}!==
 {rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer})errors=errors+1;end endtask
initial begin addrs[0]=9;addrs[1]=11;addrs[2]=12;addrs[3]=13;addrs[4]=14;addrs[5]=15;addrs[6]=16;
 rst=1;we_i=0;waddr_i=0;raddr_i=9;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;
 repeat(2)begin @(posedge clk);check;end @(negedge clk);rst=0;
 for(i=0;i<600;i=i+1)begin
  we_i=($urandom%3==0);case($urandom%6)0:waddr_i=9;1:waddr_i=11;2:waddr_i=12;3:waddr_i=13;4:waddr_i=14;default:waddr_i=$urandom;endcase
  raddr_i=addrs[$urandom%7];data_i=$urandom;int_i=$urandom;current_inst_addr_i=$urandom;
  case($urandom%15)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=13;4:excepttype_i=14;5:excepttype_i=12;default:excepttype_i=0;endcase
  is_in_delayslot_i=$urandom;if(excepttype_i==12)excepttype_i=0;
  rst=($urandom%101==0);@(posedge clk);check;@(negedge clk);
 end $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
