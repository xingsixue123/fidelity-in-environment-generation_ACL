`timescale 1ps/1ps
module tb;
logic clk=0,rst=1,signed_div_i=0,start_i=0,annul_i=0;
logic [31:0] opdata1_i=0,opdata2_i=0;
logic [63:0] ref_result_o,dut_result_o; logic ref_ready_o,dut_ready_o;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_result_o,ref_ready_o}) && {ref_result_o,ref_ready_o} !== {dut_result_o,dut_ready_o}) begin if(!errors) $display("First mismatch start=%b annul=%b signed=%b",start_i,annul_i,signed_div_i); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 repeat(3) @(posedge clk); rst<=0;
 repeat(2000) @(posedge clk) begin
  opdata1_i<=$urandom; opdata2_i<=$urandom; signed_div_i<=$urandom;
  if (ref_ready_o) start_i<=0;
  else if (!start_i) start_i<=($urandom&1);
  annul_i<=(start_i && !ref_ready_o && $urandom_range(0,39)==0);
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst,.signed_div_i,.opdata1_i,.opdata2_i,.start_i,.annul_i,.result_o(ref_result_o),.ready_o(ref_ready_o));
TopModule dut_i(.clk,.rst,.signed_div_i,.opdata1_i,.opdata2_i,.start_i,.annul_i,.result_o(dut_result_o),.ready_o(dut_ready_o));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
