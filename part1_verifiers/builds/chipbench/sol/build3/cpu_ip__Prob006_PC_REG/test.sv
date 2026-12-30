`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst=0;
reg [5:0] stall=0;
reg flush=0;
reg [31:0] new_pc=0;
reg branch_flag_i=0;
reg [31:0] branch_target_address_i=0;
wire [31:0] pc_r,pc_d;
wire ce_r,ce_d;
RefModule ref_inst(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_r),.ce(ce_r));
TopModule dut_inst(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_d),.ce(ce_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((pc_r !== pc_d) || (ce_r !== ce_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob006_PC_REG",$time);end end endtask
initial rst=1;
integer k; initial begin
#2; check; #18;
rst=0;
stall=0;
flush=0;
new_pc=0;
branch_flag_i=0;
branch_target_address_i=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
stall=$random;
flush=$random;
new_pc=$random;
branch_flag_i=$random;
branch_target_address_i=$random;
if(k%137==136) rst=1; else rst=0;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
