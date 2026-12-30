`timescale 1ns/1ps
module tb;
logic [31:0] SrcA = 0;
logic [31:0] SrcB = 0;
logic [3:0] Operation = 0;
wire [31:0] ALUResult_ref, ALUResult_dut;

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
    if ((1) && !outputs_match(ALUResult_ref, ALUResult_dut, 32)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule candidate(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
function automatic [31:0] edge_value(input integer x);
case(x) 0:edge_value=0;1:edge_value=1;2:edge_value=-1;3:edge_value=32'h80000000;4:edge_value=32'h7fffffff;5:edge_value=31;6:edge_value=32;7:edge_value=33;8:edge_value=32'haaaaaaaa;9:edge_value=32'h55555555;10:edge_value=32'hffff0000;default:edge_value=32'h0000ffff;endcase endfunction

initial begin


for(k=0;k<16;k=k+1) if(k!=11) begin
 Operation=k;
 for(i=0;i<12;i=i+1) for(j=0;j<12;j=j+1) begin SrcA=edge_value(i); SrcB=edge_value(j); #2; check; end
 for(i=0;i<256;i=i+1) begin SrcA=rnd(); SrcB=(i%4==0)?SrcA:rnd(); #2; check; end
 for(i=0;i<64;i=i+1) begin SrcA=32'h87654321; SrcB=i; #2; check; end
end
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
