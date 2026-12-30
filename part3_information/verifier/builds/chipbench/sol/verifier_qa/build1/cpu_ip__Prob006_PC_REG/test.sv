`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst;
reg [5:0] stall;
reg flush;
reg [31:0] new_pc;
reg branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
RefModule u_ref(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule u_dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<32;j=j+1) if(pc_ref[j] !== 1'bx && pc_ref[j] !== pc_dut[j]) bad=1;
if(1) if(ce_ref !== 1'bx && ce_ref !== ce_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst=1;
stall=0;
flush=0;
new_pc=0;
branch_flag_i=0;
branch_target_address_i=0;
step;step;
rst=0;
#1;check;
repeat(3) step;for(integer k=0;k<300;k=k+1) begin stall=$urandom;flush=$urandom_range(0,3)==0;new_pc=$urandom;branch_flag_i=$urandom;branch_target_address_i=$urandom;step;end
repeat(400) begin
stall=$urandom;
flush=$urandom;
new_pc=$urandom;
branch_flag_i=$urandom;
branch_target_address_i=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
