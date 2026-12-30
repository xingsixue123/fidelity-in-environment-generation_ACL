`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,a=0; logic ref_match,dut_match; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_match)&&ref_match!==dut_match) begin if(!errors) $display("First mismatch a=%b",a); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) a<=($urandom&3)!=0;
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.a,.match(ref_match));
TopModule dut_i(.clk,.rst_n,.a,.match(dut_match));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
