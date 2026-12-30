`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst;
reg [5:0] stall;
reg flush;
reg [31:0] new_pc;
reg branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
task check; begin samples=samples+1;
for(j=0;j<32;j=j+1) if(pc_ref[j]!==1'bx && pc_ref[j]!==pc_dut[j]) errors=errors+1;
if (ce_ref!==1'bx && ce_ref !== ce_dut) errors=errors+1;
end endtask
initial begin
rst=1;
stall=0;
flush=0;
new_pc=0;
branch_flag_i=0;
branch_target_address_i=0;
#1; check; repeat(3) @(negedge clk);
rst=0;
for(i=0;i<1000;i=i+1) begin
@(negedge clk);
stall=$urandom;
flush=($urandom % 2);
new_pc=$urandom;
branch_flag_i=($urandom % 2);
branch_target_address_i=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==500) begin
rst=1;
#1;check;
rst=0;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
