`timescale 1ns/1ps
module tb;
logic clk_fast = 0;
logic clk_slow = 0;
logic rst_n = 0;
logic data_in = 0;
wire data_out_ref;
wire data_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));


always #5 clk_fast=~clk_fast; initial begin #3; forever #50 clk_slow=~clk_slow; end
task check;
    begin
        samples=samples+1;
        if ((!same(1, data_out_ref, data_out_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin #1; check; end
task step; begin @(negedge clk_fast); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk_fast); #2; rst_n=1;
    
for(i=0;i<60;i=i+1) begin
 repeat(35+random_word()%35) step; data_in=1; step; data_in=0;
end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; repeat(80) step;

    @(posedge clk_fast); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

