`timescale 1ps/1ps
module tb;
  logic clk=0,rst,we_i;logic[4:0]waddr_i,raddr_i;logic[31:0]data_i,excepttype_i,current_inst_addr_i;logic[5:0]int_i;logic is_in_delayslot_i;
  wire[31:0]data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;
  wire[31:0]rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o;wire timer_int_o,rtimer_int_o;
  integer errors=0,samples=0,k;logic[31:0]exceptions[0:6];
  always #5 clk=~clk;
  RefModule refm(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o);
  TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(rdata_o),.count_o(rcount_o),.compare_o(rcompare_o),.status_o(rstatus_o),.cause_o(rcause_o),.epc_o(repc_o),.config_o(rconfig_o),.prid_o(rprid_o),.timer_int_o(rtimer_int_o));
  task check;begin#1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o}!=={rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end endtask
  always@(posedge clk)check;
  initial begin
    exceptions[0]=0;exceptions[1]=1;exceptions[2]=8;exceptions[3]=10;exceptions[4]=12;exceptions[5]=13;exceptions[6]=14;
    rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;
    repeat(2)@(negedge clk);rst=0;
    for(k=0;k<7;k=k+1)begin excepttype_i=exceptions[k];current_inst_addr_i=32'h1000+k*16;is_in_delayslot_i=k[0];raddr_i=14;@(negedge clk);end
    excepttype_i=0;we_i=1;waddr_i=11;data_i=3;@(negedge clk);we_i=0;repeat(6)@(negedge clk);
    for(k=0;k<1000;k=k+1)begin
      rst=(k%251==0);we_i=$urandom_range(0,2)==0;waddr_i=$urandom_range(8,17);raddr_i=$urandom_range(8,17);data_i=$urandom;
      excepttype_i=(k%4==0)?exceptions[$urandom_range(0,6)]:0;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;@(negedge clk);
    end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
