`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,valid_a=0,ready_b=1; logic [7:0] data_in=0;
logic ref_ready_a,ref_valid_b,ref_data_out,dut_ready_a,dut_valid_b,dut_data_out;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare;
if(!$isunknown({ref_ready_a,ref_valid_b,ref_data_out}) && {ref_ready_a,ref_valid_b,ref_data_out} !== {dut_ready_a,dut_valid_b,dut_data_out}) begin
 if(!errors) $display("First mismatch valid=%b ready=%b",valid_a,ready_b); errors++;
end samples++;
endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin
  if (!ref_ready_a && valid_a) begin data_in<=data_in; valid_a<=valid_a; end
  else begin data_in<=$urandom; valid_a<=($urandom&3)!=0; end
  ready_b<=($urandom&3)!=0;
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.data_in,.valid_a,.ready_b,.ready_a(ref_ready_a),.valid_b(ref_valid_b),.data_out(ref_data_out));
TopModule dut_i(.clk,.rst_n,.data_in,.valid_a,.ready_b,.ready_a(dut_ready_a),.valid_b(dut_valid_b),.data_out(dut_data_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
