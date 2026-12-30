`timescale 1ns/1ps
module tb;
logic clk_fast = 0;
logic clk_slow = 0;
logic rst_n = 0;
logic data_in = 0;
wire data_out_ref, data_out_dut;

integer errors = 0, samples = 0;
integer i, j, k;
reg [31:0] random_state = 32'h19ac70e5;
function automatic [31:0] rnd;
    begin
        random_state = random_state ^ (random_state << 13);
        random_state = random_state ^ (random_state >> 17);
        random_state = random_state ^ (random_state << 5);
        rnd = random_state;
    end
endfunction
// Only X bits in the reference are don't-care; Z is compared exactly.
function automatic outputs_match(input [255:0] expected, actual, input integer bits);
    integer b;
    begin
        outputs_match = 1;
        for (b=0; b<bits; b=b+1)
            if (expected[b] !== 1'bx && expected[b] !== actual[b]) outputs_match = 0;
    end
endfunction
task check;
    reg bad;
    begin
        bad = 0;
    if ((1) && !outputs_match(data_out_ref, data_out_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk_fast=~clk_fast;
initial begin #3;forever #50 clk_slow=~clk_slow;end
RefModule reference_model(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule candidate(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow or negedge rst_n) begin #1;check;end
// Also observe settled combinational responses between clock edges.
always @(rst_n or data_in) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk_fast); #2; rst_n = 1;

for(i=0;i<40;i=i+1) begin
 repeat(45+rnd()%30) @(negedge clk_fast);
 #2;data_in=1;@(negedge clk_fast);#2;data_in=0;
end
repeat(50) @(negedge clk_fast);
#2;rst_n=0;#2;check;repeat(30) @(negedge clk_fast);#2;rst_n=1;
for(i=0;i<10;i=i+1) begin
 repeat(45+rnd()%30) @(negedge clk_fast);#2;data_in=1;
 repeat(3) @(negedge clk_fast);#2;data_in=0;
end
repeat(50) @(negedge clk_fast);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
