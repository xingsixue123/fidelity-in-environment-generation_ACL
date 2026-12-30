`timescale 1ps/1ps
module tb;
reg clk_fast=0, clk_slow=0;
always #2 clk_fast=~clk_fast;
always #20 clk_slow=~clk_slow;
integer stats_errors=0, stats_samples=0;
reg rst_n=0, data_in=0;
wire data_ref, data_dut;
RefModule ref_i(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_ref));
TopModule dut_i(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_dut));
task sample; begin
    stats_samples=stats_samples+1;
    if (!(data_ref === 1'bx) && data_ref !== data_dut) stats_errors=stats_errors+1;
end endtask
always @(posedge clk_fast) begin #2 sample; end
always @(posedge clk_slow) begin #2 sample; end
initial begin
    rst_n=0; data_in=0;
    #100 rst_n=1;
    repeat (100) begin #100 data_in=1; #100 data_in=0; end
    #50 rst_n=0; #100 rst_n=1;
    repeat (50) begin #100 data_in=1; #100 data_in=0; end
    $finish;
end
initial begin #2000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
endmodule
