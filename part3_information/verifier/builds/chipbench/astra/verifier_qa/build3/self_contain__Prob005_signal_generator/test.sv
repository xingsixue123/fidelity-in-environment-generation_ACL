`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [1:0] wave_choice = 0;
wire [4:0] wave_ref, wave_dut;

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
    if ((1) && !outputs_match(wave_ref, wave_dut, 5)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or wave_choice) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

repeat(65) @(negedge clk);
#2;wave_choice=1;repeat(70) @(negedge clk);
#2;wave_choice=2;repeat(100) @(negedge clk);
for(i=0;i<60;i=i+1) begin @(negedge clk);#2;wave_choice=rnd()%3;repeat(1+rnd()%45) @(negedge clk);end
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(60) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
