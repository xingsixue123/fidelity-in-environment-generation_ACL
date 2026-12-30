`timescale 1ns/1ps
module tb;
logic clk;
logic rst;
logic [5:0] stall;
logic flush;
logic [31:0] new_pc;
logic branch_flag_i;
logic [31:0] branch_target_address_i;
logic [31:0] pc_ref;
logic ce_ref;
logic [31:0] pc_dut;
logic ce_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<32;k=k+1) if(pc_ref[k] !== 1'bx && pc_ref[k] !== pc_dut[k]) bad=1;
if(ce_ref !== 1'bx && ce_ref !== ce_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst=1;
stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
for(integer i=0;i<350;i=i+1) begin
  @(negedge clk);
  stall=$urandom;
flush=$urandom;
new_pc=$urandom;
branch_flag_i=$urandom;
branch_target_address_i=$urandom;
  rst=(i<2) ? 1 : 0;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
