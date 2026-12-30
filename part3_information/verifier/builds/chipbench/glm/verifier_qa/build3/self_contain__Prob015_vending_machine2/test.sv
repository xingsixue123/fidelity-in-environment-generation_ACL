`timescale 1ps/1ps
module tb;
logic clk=0,rst=0,d1=0,d2=0,sel=0; logic ref_out1,ref_out2,ref_out3,dut_out1,dut_out2,dut_out3;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_out1,ref_out2,ref_out3}) && {ref_out1,ref_out2,ref_out3}!=={dut_out1,dut_out2,dut_out3}) begin if(!errors) $display("First mismatch d1=%b d2=%b sel=%b",d1,d2,sel); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst<=1;
 repeat(3000) @(posedge clk) begin
  d1<=($urandom&3)==0; d2<=($urandom&3)==1; sel<=$urandom;
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst,.d1,.d2,.sel,.out1(ref_out1),.out2(ref_out2),.out3(ref_out3));
TopModule dut_i(.clk,.rst,.d1,.d2,.sel,.out1(dut_out1),.out2(dut_out2),.out3(dut_out3));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
