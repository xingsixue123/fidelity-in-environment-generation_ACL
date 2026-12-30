`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,data=0,data_valid=0; logic ref_match,dut_match; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_match)&&ref_match!==dut_match) begin if(!errors) $display("First mismatch data=%b valid=%b",data,data_valid); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin data<=$urandom; data_valid<=($urandom&3)!=0; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.data,.data_valid,.match(ref_match));
TopModule dut_i(.clk,.rst_n,.data,.data_valid,.match(dut_match));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
