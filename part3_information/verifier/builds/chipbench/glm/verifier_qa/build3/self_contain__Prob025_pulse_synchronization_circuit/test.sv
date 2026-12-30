`timescale 1ps/1ps
module tb;
logic clk_fast=0,clk_slow=0,rst_n=0,data_in=0;
logic ref_data_out,dut_data_out; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #2 clk_fast=~clk_fast;
initial forever #20 clk_slow=~clk_slow;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_data_out)&&ref_data_out!==dut_data_out) begin if(!errors) $display("First mismatch data_in=%b",data_in); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 repeat(5) @(posedge clk_fast); rst_n<=1;
 repeat(500) begin @(posedge clk_fast); data_in<=($urandom&31)==0; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(ref_data_out));
TopModule dut_i(.clk_fast,.clk_slow,.rst_n,.data_in,.data_out(dut_data_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
