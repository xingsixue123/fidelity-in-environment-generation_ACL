`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst;
reg [5:0] stall;
reg  flush;
reg [31:0] new_pc;
reg  branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire  ce_ref, ce_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule dut_i(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (pc_dut !== pc_ref) begin errors=errors+1; if (errors<8) $display("Mismatch pc at %0t: ref=%h dut=%h",$time,pc_ref,pc_dut); end
if (ce_dut !== ce_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ce at %0t: ref=%h dut=%h",$time,ce_ref,ce_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
stall=0;
flush=0;
new_pc=0;
branch_flag_i=0;
branch_target_address_i=0;
rst=0;
#1;
rst=1;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst=0;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
stall=(k%7==0)?6'b000001:0;
flush=(k%13==1);
new_pc=$urandom;
branch_flag_i=(k%13==3);
branch_target_address_i=$urandom;
#1; check();
if (k==300) begin rst=1; #1; check(); end
if (k==301) begin rst=0; end
@(posedge clk); #1; check();
end $finish; end
endmodule
