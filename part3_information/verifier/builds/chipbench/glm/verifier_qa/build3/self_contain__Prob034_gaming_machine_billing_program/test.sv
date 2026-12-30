`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,set=0,boost=0; logic [9:0] money=0;
logic [9:0] ref_remain,dut_remain; logic ref_yellow,ref_red,dut_yellow,dut_red;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_remain,ref_yellow,ref_red}) && {ref_remain,ref_yellow,ref_red}!=={dut_remain,dut_yellow,dut_red}) begin if(!errors) $display("First mismatch set=%b boost=%b money=%h",set,boost,money); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin set<=($urandom&3)==0; boost<=$urandom; money<=$urandom_range(0,1200); end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.money,.set,.boost,.remain(ref_remain),.yellow(ref_yellow),.red(ref_red));
TopModule dut_i(.clk,.rst_n,.money,.set,.boost,.remain(dut_remain),.yellow(dut_yellow),.red(dut_red));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
