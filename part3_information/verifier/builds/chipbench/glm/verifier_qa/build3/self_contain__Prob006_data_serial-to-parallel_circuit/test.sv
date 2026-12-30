`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,valid_a=0,data_a=0;
logic ref_ready_a,ref_valid_b,ref_data_b,dut_ready_a,dut_valid_b,dut_data_b;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare;
if(!$isunknown({ref_ready_a,ref_valid_b,ref_data_b}) && {ref_ready_a,ref_valid_b,ref_data_b} !== {dut_ready_a,dut_valid_b,dut_data_b}) begin
 if(!errors) $display("First mismatch valid=%b data=%b",valid_a,data_a); errors++;
end samples++;
endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(2000) @(posedge clk) begin valid_a<=($urandom&3)!=0; data_a<=$urandom; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.valid_a,.data_a,.ready_a(ref_ready_a),.valid_b(ref_valid_b),.data_b(ref_data_b));
TopModule dut_i(.clk,.rst_n,.valid_a,.data_a,.ready_a(dut_ready_a),.valid_b(dut_valid_b),.data_b(dut_data_b));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
