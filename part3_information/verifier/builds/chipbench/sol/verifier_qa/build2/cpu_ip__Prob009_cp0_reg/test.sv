`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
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
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
task check; begin samples=samples+1;
for(j=0;j<32;j=j+1) if(data_o_ref[j]!==1'bx && data_o_ref[j]!==data_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(count_o_ref[j]!==1'bx && count_o_ref[j]!==count_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(compare_o_ref[j]!==1'bx && compare_o_ref[j]!==compare_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(status_o_ref[j]!==1'bx && status_o_ref[j]!==status_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(cause_o_ref[j]!==1'bx && cause_o_ref[j]!==cause_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(epc_o_ref[j]!==1'bx && epc_o_ref[j]!==epc_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(config_o_ref[j]!==1'bx && config_o_ref[j]!==config_o_dut[j]) errors=errors+1;
for(j=0;j<32;j=j+1) if(prid_o_ref[j]!==1'bx && prid_o_ref[j]!==prid_o_dut[j]) errors=errors+1;
if (timer_int_o_ref!==1'bx && timer_int_o_ref !== timer_int_o_dut) errors=errors+1;
end endtask
initial begin
rst=1;
we_i=0;
waddr_i=0;
raddr_i=0;
data_i=0;
excepttype_i=0;
int_i=0;
current_inst_addr_i=0;
is_in_delayslot_i=0;
#1; check; repeat(3) @(negedge clk);
rst=0;
for(i=0;i<1200;i=i+1) begin
@(negedge clk);
we_i=(i%60!=0 && i%60!=10 && i%60!=20 && ($urandom%3==0));
waddr_i=(i%4==0?9:i%4==1?11:i%4==2?12:14);
raddr_i=(i==0?0:i%7==0?9:i%7==1?11:i%7==2?12:i%7==3?13:i%7==4?14:i%7==5?15:16);
data_i=$urandom;
excepttype_i=(i%60==0?32'd1:i%60==10?32'd8:i%60==20?32'd14:0);
int_i=0;
current_inst_addr_i=$urandom;
is_in_delayslot_i=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==600) begin
rst=1;
#1;check;
rst=0;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
