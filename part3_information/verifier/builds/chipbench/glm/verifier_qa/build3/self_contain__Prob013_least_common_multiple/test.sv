`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,vld_in=0; logic [7:0] A_in=0,B_in=0;
logic [15:0] ref_lcm_out,dut_lcm_out; logic [7:0] ref_mcd_out,dut_mcd_out;
logic ref_vld_out,dut_vld_out; int errors,samples; bit finish_flag=0,strobe=0;
initial begin clk=0; forever #5 clk=~clk; end
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare;
if(ref_vld_out!==dut_vld_out) begin if(!errors) $display("First vld mismatch"); errors++; end
if(ref_vld_out===1'b1 && (!$isunknown({ref_lcm_out,ref_mcd_out})) && ({ref_lcm_out,ref_mcd_out} !== {dut_lcm_out,dut_mcd_out})) begin
 if(!errors) $display("First result mismatch ref=%h/%h dut=%h/%h",ref_lcm_out,ref_mcd_out,dut_lcm_out,dut_mcd_out); errors++;
end samples++;
endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 @(posedge clk); vld_in<=1; A_in<=8'd4; B_in<=8'd6;
 @(posedge clk); vld_in<=0;
 repeat(20) @(posedge clk);
 vld_in<=1; A_in<=8'd255; B_in<=8'd1;
 @(posedge clk); vld_in<=0;
 repeat(50) @(posedge clk);
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.vld_in,.A_in,.B_in,.lcm_out(ref_lcm_out),.mcd_out(ref_mcd_out),.vld_out(ref_vld_out));
TopModule dut_i(.clk,.rst_n,.vld_in,.A_in,.B_in,.lcm_out(dut_lcm_out),.mcd_out(dut_mcd_out),.vld_out(dut_vld_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
