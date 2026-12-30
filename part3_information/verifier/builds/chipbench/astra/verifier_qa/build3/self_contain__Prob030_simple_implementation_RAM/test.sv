`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic read_en = 0;
logic write_en = 0;
logic [7:0] read_addr = 0;
logic [7:0] write_addr = 0;
logic [3:0] write_data = 0;
wire [3:0] read_data_ref, read_data_dut;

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
    if ((1) && !outputs_match(read_data_ref, read_data_dut, 4)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or read_en or write_en or read_addr or write_addr or write_data) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

read_en=1;
for(i=0;i<8;i=i+1) begin @(negedge clk);#2;read_addr=i;end
@(negedge clk);#2;read_en=0;write_en=1;
for(i=0;i<8;i=i+1) begin write_addr=i;write_data=15-i;@(negedge clk);#2;end
write_en=0;read_en=1;
for(i=0;i<8;i=i+1) begin read_addr=i;@(negedge clk);#2;end
repeat(1000) begin @(negedge clk);#2;read_en=rnd();write_en=rnd();read_addr=rnd()%8;write_addr=rnd()%8;write_data=rnd();end
@(negedge clk);#2;read_en=0;write_en=0;
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
write_en=1;
for(i=0;i<8;i=i+1) begin write_addr=i;write_data=i+1;@(negedge clk);#2;end
write_en=0;read_en=1;
for(i=0;i<8;i=i+1) begin read_addr=i;@(negedge clk);#2;end
repeat(300) begin @(negedge clk);#2;read_en=rnd();write_en=rnd();read_addr=rnd()%8;write_addr=read_addr;write_data=rnd();end

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
