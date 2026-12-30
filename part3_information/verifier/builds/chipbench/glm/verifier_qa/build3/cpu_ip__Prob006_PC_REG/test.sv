`timescale 1ps/1ps
module tb;
logic clk=0,rst=1,flush=0,branch_flag_i=0; logic [5:0] stall=0;
logic [31:0] new_pc=0,branch_target_address_i=0;
logic [31:0] ref_pc,dut_pc; logic ref_ce,dut_ce; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare;
if(!$isunknown({ref_pc,ref_ce}) && {ref_pc,ref_ce} !== {dut_pc,dut_ce}) begin if(!errors) $display("First mismatch at pc=%h",ref_pc); errors++; end samples++;
endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst<=0;
 repeat(3000) @(posedge clk) begin
  stall<=$urandom; flush<=($urandom&7)==0; new_pc<=$urandom; branch_flag_i<=($urandom&3)==0; branch_target_address_i<=$urandom;
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst,.stall,.flush,.new_pc,.branch_flag_i,.branch_target_address_i,.pc(ref_pc),.ce(ref_ce));
TopModule dut_i(.clk,.rst,.stall,.flush,.new_pc,.branch_flag_i,.branch_target_address_i,.pc(dut_pc),.ce(dut_ce));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
