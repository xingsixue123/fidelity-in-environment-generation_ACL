`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic pass_request = 0;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;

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
    if ((1) && !outputs_match(clock_ref, clock_dut, 8)) bad = 1;
    if ((1) && !outputs_match(red_ref, red_dut, 1)) bad = 1;
    if ((1) && !outputs_match(yellow_ref, yellow_dut, 1)) bad = 1;
    if ((1) && !outputs_match(green_ref, green_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or pass_request) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

repeat(240) @(negedge clk);
for(i=0;i<500;i=i+1) begin @(negedge clk);#2;pass_request=(i%27==0);end
repeat(500) begin @(negedge clk);#2;pass_request=(rnd()%5==0);end
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(100) @(negedge clk);
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
