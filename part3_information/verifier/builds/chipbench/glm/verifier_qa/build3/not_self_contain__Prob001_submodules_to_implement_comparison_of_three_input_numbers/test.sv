`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0; logic [7:0] a,b,c; logic [7:0] ref_d,dut_d;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_d) && ref_d!==dut_d) begin if(!errors) $display("First mismatch inputs=%h%h%h ref=%h dut=%h",a,b,c,ref_d,dut_d); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 repeat(3) @(posedge clk); rst_n<=1;
 repeat(1500) @(posedge clk) begin a<=$urandom;b<=$urandom;c<=$urandom; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.a,.b,.c,.d(ref_d));
TopModule dut_i(.clk,.rst_n,.a,.b,.c,.d(dut_d));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
