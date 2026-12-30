`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,valid_in=0; logic [23:0] data_in=0;
logic ref_valid_out,dut_valid_out; logic [127:0] ref_data_out,dut_data_out;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_valid_out,ref_data_out}) && {ref_valid_out,ref_data_out}!=={dut_valid_out,dut_data_out}) begin if(!errors) $display("First mismatch"); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin valid_in<=($urandom&3)!=0; data_in<=$urandom; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.valid_in,.data_in,.valid_out(ref_valid_out),.data_out(ref_data_out));
TopModule dut_i(.clk,.rst_n,.valid_in,.data_in,.valid_out(dut_valid_out),.data_out(dut_data_out));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
