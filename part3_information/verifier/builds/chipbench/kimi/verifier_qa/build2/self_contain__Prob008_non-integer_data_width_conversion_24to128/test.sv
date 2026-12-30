`timescale 1ps/1ps
module tb;

integer tb_errors=0,tb_samples=0;task check;begin tb_samples=tb_samples+1;if(^valid_out_ref===1'bx);else if(valid_out_ref!==valid_out_dut)tb_errors=tb_errors+1;tb_samples=tb_samples+1;if(^data_out_ref===1'bx);else if(data_out_ref!==data_out_dut)tb_errors=tb_errors+1;end endtask

reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg rst_n,valid_in;reg[23:0]data_in;wire valid_out_ref,valid_out_dut;wire[127:0]data_out_ref,data_out_dut;
RefModule r(.*,.valid_out(valid_out_ref),.data_out(data_out_ref));TopModule d(.*,.valid_out(valid_out_dut),.data_out(data_out_dut));integer i;
initial begin rst_n=0;valid_in=0;data_in=0;#1;check;repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<500;i=i+1)begin @(negedge clk);valid_in=($urandom%4)!=0;data_in=$urandom;if(i==300)rst_n=0;else if(i==301)rst_n=1;@(posedge clk);#1;check;end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
