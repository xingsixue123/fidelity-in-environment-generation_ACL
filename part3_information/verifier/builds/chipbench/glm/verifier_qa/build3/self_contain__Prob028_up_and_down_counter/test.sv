`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,mode=0; logic [3:0] ref_number,dut_number; logic ref_zero,dut_zero;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_zero,ref_number}) && {ref_zero,ref_number}!=={dut_zero,dut_number}) begin if(!errors) $display("First mismatch mode=%b",mode); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) mode<=$urandom;
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.mode,.number(ref_number),.zero(ref_zero));
TopModule dut_i(.clk,.rst_n,.mode,.number(dut_number),.zero(dut_zero));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
