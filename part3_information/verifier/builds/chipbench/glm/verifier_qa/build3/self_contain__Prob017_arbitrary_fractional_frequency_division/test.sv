`timescale 1ps/1ps
module tb;
logic clk_in=0,rst_n=0; logic ref_clk_out,dut_clk_out; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk_in=~clk_in;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_clk_out)&&ref_clk_out!==dut_clk_out) begin if(!errors) $display("First mismatch"); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin @(posedge clk_in); rst_n<=1; repeat(3000) @(posedge clk_in); #3 finish_flag=1; end
RefModule ref_i(.clk_in,.rst_n,.clk_out(ref_clk_out));
TopModule dut_i(.clk_in,.rst_n,.clk_out(dut_clk_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
