`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst,we_i;logic [4:0] waddr_i,raddr_i;logic [31:0] data_i,excepttype_i;logic [5:0] int_i;logic [31:0] current_inst_addr_i;logic is_in_delayslot_i;
    wire [31:0] data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;wire timer_int_o;
    wire [31:0] rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o;wire rtimer_int_o;integer errors=0,samples=0,i;
    RefModule refm(.*,.data_o(rdata_o),.count_o(rcount_o),.compare_o(rcompare_o),.status_o(rstatus_o),.cause_o(rcause_o),.epc_o(repc_o),.config_o(rconfig_o),.prid_o(rprid_o),.timer_int_o(rtimer_int_o));TopModule dut(.*);
    initial begin rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;repeat(2)@(negedge clk);rst=0;
        for(i=0;i<17;i=i+1)begin @(negedge clk);raddr_i=i;end
        @(negedge clk);we_i=1;waddr_i=11;data_i=5;@(negedge clk);we_i=0;repeat(8)@(negedge clk);
        @(negedge clk);we_i=1;waddr_i=11;data_i=0;@(negedge clk);we_i=0;
        for(i=0;i<16;i=i+1)begin @(negedge clk);excepttype_i=i;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;end @(negedge clk);excepttype_i=0;
        repeat(800)begin @(negedge clk);we_i=$urandom;waddr_i=$urandom_range(8,17);raddr_i=$urandom_range(8,17);data_i=$urandom;excepttype_i=($urandom_range(0,3)==0)?$urandom_range(0,15):0;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;rst=$urandom_range(0,99)==0;end
        @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o}!=={rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
