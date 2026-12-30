`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst;
reg [5:0] stall;
reg flush;
reg [31:0] new_pc;
reg branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule u_dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
task check; begin
samples=samples+1;
if ((pc_dut !== pc_ref) || (ce_dut !== ce_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst = 1'b0;
stall=0;
flush=0;
new_pc=0;
branch_flag_i=0;
branch_target_address_i=0;
#2;
rst = 1'b1;
repeat (4) @(negedge clk);
#1; check();
rst = 1'b0;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
stall=(i%7==0)?6'b000001:0;
flush=(i%17==0);
new_pc=$urandom;
branch_flag_i=(i%13==0 || i%17==0 || ($urandom%4==0));
branch_target_address_i=$urandom;
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
rst = 1'b1;
#1; check();
@(posedge clk); #2; check();
rst = 1'b0;
end
end
#10; $finish;
end
endmodule
