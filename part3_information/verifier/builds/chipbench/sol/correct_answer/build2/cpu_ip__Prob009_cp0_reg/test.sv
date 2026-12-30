`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst;
reg  we_i;
reg [4:0] waddr_i;
reg [4:0] raddr_i;
reg [31:0] data_i;
reg [31:0] excepttype_i;
reg [5:0] int_i;
reg [31:0] current_inst_addr_i;
reg  is_in_delayslot_i;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire  timer_int_o_ref, timer_int_o_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut_i(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (data_o_dut !== data_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch data_o at %0t: ref=%h dut=%h",$time,data_o_ref,data_o_dut); end
if (count_o_dut !== count_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch count_o at %0t: ref=%h dut=%h",$time,count_o_ref,count_o_dut); end
if (compare_o_dut !== compare_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch compare_o at %0t: ref=%h dut=%h",$time,compare_o_ref,compare_o_dut); end
if (status_o_dut !== status_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch status_o at %0t: ref=%h dut=%h",$time,status_o_ref,status_o_dut); end
if (cause_o_dut !== cause_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch cause_o at %0t: ref=%h dut=%h",$time,cause_o_ref,cause_o_dut); end
if (epc_o_dut !== epc_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch epc_o at %0t: ref=%h dut=%h",$time,epc_o_ref,epc_o_dut); end
if (config_o_dut !== config_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch config_o at %0t: ref=%h dut=%h",$time,config_o_ref,config_o_dut); end
if (prid_o_dut !== prid_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch prid_o at %0t: ref=%h dut=%h",$time,prid_o_ref,prid_o_dut); end
if (timer_int_o_dut !== timer_int_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch timer_int_o at %0t: ref=%h dut=%h",$time,timer_int_o_ref,timer_int_o_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
we_i=0;
waddr_i=0;
raddr_i=0;
data_i=0;
excepttype_i=0;
int_i=0;
current_inst_addr_i=0;
is_in_delayslot_i=0;
rst=0;
#1;
rst=1;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst=0;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
we_i=$urandom;
waddr_i=(k%6)+9;
raddr_i=(k%9)+8;
data_i=$urandom;
excepttype_i=(k%29<6)?((k%29==0)?1:((k%29==1)?8:((k%29==2)?10:((k%29==3)?12:((k%29==4)?13:14))))):0;
int_i=$urandom;
current_inst_addr_i=$urandom;
is_in_delayslot_i=$urandom;
#1; check();
if (k==300) begin rst=1; #1; check(); end
if (k==301) begin rst=0; end
@(posedge clk); #1; check();
end $finish; end
endmodule
