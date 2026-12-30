`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,set=0; logic [3:0] set_num=0;
logic ref_zero,dut_zero; logic [3:0] ref_number,dut_number;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_zero,ref_number}) && {ref_zero,ref_number}!=={dut_zero,dut_number}) begin if(!errors) $display("First mismatch set=%b set_num=%h",set,set_num); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin set<=($urandom&3)==0; set_num<=$urandom_range(0,15); end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.set,.set_num,.zero(ref_zero),.number(ref_number));
TopModule dut_i(.clk,.rst_n,.set,.set_num,.zero(dut_zero),.number(dut_number));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
