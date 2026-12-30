`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic [5:0] stall = 0;
logic flush = 0;
logic [31:0] new_pc = 0;
logic branch_flag_i = 0;
logic [31:0] branch_target_address_i = 0;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;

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
    if ((1) && !outputs_match(pc_ref, pc_dut, 32)) bad = 1;
    if ((1) && !outputs_match(ce_ref, ce_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule candidate(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

always @(posedge clk or negedge clk) begin #1;check;end
// Also observe settled combinational responses between clock edges.
always @(rst or stall or flush or new_pc or branch_flag_i or branch_target_address_i) begin #0.2; check; end
initial begin

rst = 0; #2; rst = 1;
repeat (3) @(negedge clk); #2; rst = 0;

repeat(10) @(negedge clk);
repeat(1200) begin @(negedge clk);#2;stall=rnd();flush=(rnd()%5==0);branch_flag_i=rnd();new_pc=rnd();branch_target_address_i=rnd();end
@(negedge clk);#2;stall=0;flush=1;new_pc=32'hfffffff8;
@(negedge clk);#2;flush=0;branch_flag_i=0;repeat(10) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
