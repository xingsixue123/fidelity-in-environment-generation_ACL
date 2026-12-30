`timescale 1ns/1ps
module tb;
 reg clk=0,rst,we_i;reg [4:0] waddr_i,raddr_i;reg [31:0] data_i,excepttype_i,current_inst_addr_i;reg [5:0] int_i;reg is_in_delayslot_i;
 wire [31:0] data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;
 wire [31:0] rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o;wire timer_int_o,rtimer_int_o;
 integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o);
 TopModule dut(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o);
 task check;begin #1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o}!=={rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end endtask
 task cycle;begin @(posedge clk);check;end endtask
 initial begin rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;cycle;
  @(negedge clk)rst=0;cycle;
  for(i=0;i<32;i=i+1)begin @(negedge clk)raddr_i=9+(i%8);if(raddr_i==10)raddr_i=16;cycle;end
  for(i=0;i<6;i=i+1)begin @(negedge clk)we_i=1;waddr_i=(i==0)?9:(i==1)?11:(i==2)?12:(i==3)?13:14;data_i=$urandom;excepttype_i=0;cycle;end
  @(negedge clk)we_i=0;for(i=0;i<6;i=i+1)begin excepttype_i=(i==0)?1:(i==1)?8:(i==2)?10:(i==3)?12:(i==4)?13:14;is_in_delayslot_i=i[0];current_inst_addr_i=$urandom;cycle;@(negedge clk);end
  for(i=0;i<300;i=i+1)begin @(negedge clk);we_i=$urandom;waddr_i=$urandom;raddr_i=9+($urandom%8);if(raddr_i==10)raddr_i=16;data_i=$urandom;excepttype_i=($urandom%5==0)?$urandom:0;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;cycle;end
  @(negedge clk)rst=1;check;cycle;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
