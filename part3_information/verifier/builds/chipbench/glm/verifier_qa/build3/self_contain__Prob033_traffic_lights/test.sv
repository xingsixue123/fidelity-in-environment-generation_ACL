`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,pass_request=0; logic [7:0] ref_clock,dut_clock;
logic ref_red,ref_yellow,ref_green,dut_red,dut_yellow,dut_green;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_clock,ref_red,ref_yellow,ref_green}) && {ref_clock,ref_red,ref_yellow,ref_green} !== {dut_clock,dut_red,dut_yellow,dut_green}) begin if(!errors) $display("First mismatch pass=%b",pass_request); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(4000) @(posedge clk) pass_request<=($urandom&7)==0;
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.pass_request,.clock(ref_clock),.red(ref_red),.yellow(ref_yellow),.green(ref_green));
TopModule dut_i(.clk,.rst_n,.pass_request,.clock(dut_clock),.red(dut_red),.yellow(dut_yellow),.green(dut_green));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
