`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst;
reg we_i;
reg [4:0] waddr_i;
reg [4:0] raddr_i;
reg [31:0] data_i;
reg [31:0] excepttype_i;
reg [5:0] int_i;
reg [31:0] current_inst_addr_i;
reg is_in_delayslot_i;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
RefModule u_ref(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule u_dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<32;j=j+1) if(data_o_ref[j] !== 1'bx && data_o_ref[j] !== data_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(count_o_ref[j] !== 1'bx && count_o_ref[j] !== count_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(compare_o_ref[j] !== 1'bx && compare_o_ref[j] !== compare_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(status_o_ref[j] !== 1'bx && status_o_ref[j] !== status_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(cause_o_ref[j] !== 1'bx && cause_o_ref[j] !== cause_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(epc_o_ref[j] !== 1'bx && epc_o_ref[j] !== epc_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(config_o_ref[j] !== 1'bx && config_o_ref[j] !== config_o_dut[j]) bad=1;
if(1) for(j=0;j<32;j=j+1) if(prid_o_ref[j] !== 1'bx && prid_o_ref[j] !== prid_o_dut[j]) bad=1;
if(1) if(timer_int_o_ref !== 1'bx && timer_int_o_ref !== timer_int_o_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst=1;
we_i=0;
waddr_i=0;
raddr_i=0;
data_i=0;
excepttype_i=0;
int_i=0;
current_inst_addr_i=0;
is_in_delayslot_i=0;
step;step;
rst=0;
#1;check;
raddr_i=9;repeat(8) step;we_i=1;waddr_i=11;data_i=5;step;we_i=0;repeat(9) step;we_i=1;waddr_i=12;data_i=32'h10000001;step;we_i=0;excepttype_i=8;current_inst_addr_i=32'h124;is_in_delayslot_i=1;step;excepttype_i=0;for(integer k=9;k<=16;k=k+1) begin raddr_i=k;step;end excepttype_i=14;step;excepttype_i=0;repeat(50) begin we_i=$urandom_range(0,5)==0;waddr_i=$urandom_range(9,14);data_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;step;end
repeat(400) begin
we_i=$urandom;
case($urandom_range(0,3)) 0:waddr_i=9;1:waddr_i=11;2:waddr_i=12;3:waddr_i=14;endcase
raddr_i=$urandom;
data_i=$urandom;
excepttype_i=0;
int_i=0;
current_inst_addr_i=$urandom;
is_in_delayslot_i=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
