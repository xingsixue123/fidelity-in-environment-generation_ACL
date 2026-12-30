`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,we_i,is_in_delayslot_i; reg [4:0] waddr_i,raddr_i; reg [31:0] data_i,excepttype_i,current_inst_addr_i; reg [5:0] int_i;
  wire [31:0] data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;
  wire [31:0] rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o; wire timer_int_o,rtimer_int_o;
  integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(rdata_o),.count_o(rcount_o),.compare_o(rcompare_o),.status_o(rstatus_o),.cause_o(rcause_o),.epc_o(repc_o),.config_o(rconfig_o),.prid_o(rprid_o),.timer_int_o(rtimer_int_o)); TopModule dut(.*);
  task check;begin #1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o} !== {rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end endtask
  task tick;begin @(posedge clk);#1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o} !== {rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end endtask
  initial begin
    rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;tick;tick;rst=0;
    for(i=0;i<32;i=i+1)begin raddr_i=i;check;end
    we_i=1;waddr_i=11;data_i=3;tick;we_i=0;tick;tick;tick;tick;
    waddr_i=13;data_i=32'hffffffff;we_i=1;tick;we_i=0;int_i=6'h2a;tick;
    for(i=0;i<16;i=i+1)begin excepttype_i=i;current_inst_addr_i=32'h1000+i*4;is_in_delayslot_i=i[0];tick;end
    excepttype_i=14;tick;
    for(i=0;i<500;i=i+1)begin rst=($urandom_range(0,99)==0);we_i=$urandom;waddr_i=$urandom;raddr_i=$urandom;data_i=$urandom;excepttype_i=($urandom_range(0,3)==0)?$urandom_range(0,15):0;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;tick;end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
