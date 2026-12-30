`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic data = 0;
logic data_valid = 0;
wire match_ref, match_dut;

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
    if ((1) && !outputs_match(match_ref, match_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or data or data_valid) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

for(i=0;i<256;i=i+1) for(j=7;j>=0;j=j-1) begin @(negedge clk); #2;data_valid=1;data=(i>>j)&1;end
repeat(2000) begin @(negedge clk); #2;data_valid=(rnd()%4!=0);data=rnd();end
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(200) begin @(negedge clk); #2;data_valid=rnd();data=rnd();end
// A reset pulse wholly between clock edges must discard a partial 011.
@(negedge clk);#2;rst_n=0;data_valid=0;repeat(2) @(negedge clk);
#2;rst_n=1;data_valid=1;data=0;
@(negedge clk);#2;data=1;
@(negedge clk);#2;data=1;
@(negedge clk);#1;rst_n=0;#2;rst_n=1;data=0;
repeat(5) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
