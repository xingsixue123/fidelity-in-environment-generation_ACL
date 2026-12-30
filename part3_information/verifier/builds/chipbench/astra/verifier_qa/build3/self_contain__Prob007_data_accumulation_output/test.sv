`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [7:0] data_in = 0;
logic valid_a = 0;
logic ready_b = 0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;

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
    if ((1) && !outputs_match(ready_a_ref, ready_a_dut, 1)) bad = 1;
    if ((1) && !outputs_match(valid_b_ref, valid_b_dut, 1)) bad = 1;
    if ((1) && !outputs_match(data_out_ref, data_out_dut, 10)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or data_in or valid_a or ready_b) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

valid_a=1;ready_b=1;data_in=255;
repeat(32) @(negedge clk);
#2;ready_b=0;repeat(20) @(negedge clk);
#2;ready_b=1;repeat(20) @(negedge clk);
repeat(1400) begin @(negedge clk);#2;valid_a=(rnd()%4!=0);ready_b=(rnd()%3!=0);data_in=rnd();end
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(80) begin @(negedge clk);#2;valid_a=1;ready_b=1;data_in=rnd();end

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
