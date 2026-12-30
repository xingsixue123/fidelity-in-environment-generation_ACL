`timescale 1ns/1ps
module tb;
logic rst = 0;
logic [31:0] excepttype_i = 0;
logic [31:0] cp0_epc_i = 0;
logic stallreq_from_if = 0;
logic stallreq_from_id = 0;
logic stallreq_from_ex = 0;
logic stallreq_from_mem = 0;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;

logic clk = 0;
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
    if ((1) && !outputs_match(new_pc_ref, new_pc_dut, 32)) bad = 1;
    if ((1) && !outputs_match(flush_ref, flush_dut, 1)) bad = 1;
    if ((1) && !outputs_match(stall_ref, stall_dut, 6)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule candidate(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));


initial begin


for(k=0;k<2;k=k+1) for(j=0;j<7;j=j+1) for(i=0;i<16;i=i+1) begin
 rst=k; case(j) 0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;endcase
 cp0_epc_i=rnd(); {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=i; #2; check;
end
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
