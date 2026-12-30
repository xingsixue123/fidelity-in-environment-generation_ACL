`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0; logic [3:0] mul_a=0,mul_b=0; logic [7:0] ref_mul_out,dut_mul_out;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_mul_out)&&ref_mul_out!==dut_mul_out) begin if(!errors) $display("First mismatch a=%h b=%h",mul_a,mul_b); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(2000) @(posedge clk) begin mul_a<=$urandom_range(0,15); mul_b<=$urandom_range(0,15); end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.mul_a,.mul_b,.mul_out(ref_mul_out));
TopModule dut_i(.clk,.rst_n,.mul_a,.mul_b,.mul_out(dut_mul_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
