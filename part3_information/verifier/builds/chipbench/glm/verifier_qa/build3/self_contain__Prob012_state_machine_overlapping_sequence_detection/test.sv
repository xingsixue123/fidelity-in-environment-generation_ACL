`timescale 1ps/1ps
module tb;
logic clk=0,rst=0,data=0; logic ref_flag,dut_flag; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_flag)&&ref_flag!==dut_flag) begin if(!errors) $display("First mismatch data=%b",data); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst<=1;
 repeat(3000) @(posedge clk) data<=($urandom&3)!=0;
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst,.data,.flag(ref_flag));
TopModule dut_i(.clk,.rst,.data,.flag(dut_flag));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
